# -*- coding: utf-8 -*-
import copy
import os
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QMutex, QMutexLocker, QObject, Qt, QThread, QThreadPool, QTimer
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QSpinBox,
    QTableWidgetItem,
    QWidget,
)

from core.app_settings import app_settings
from core.base_worker import BaseWorker
from core.network import vpn_manager
from core.project_registry import (
    discover_projects,
    get_merged_save_rules,
    instantiate_project_config,
    instantiate_yanghao_config,
    load_batch_task_class,
    resolve_project,
)
from core.run_controller import RunController
from core.yanghao_loop_thread import YanghaoLoopThread
from core.yanghao_runnable import YanghaoRunnable
from core.yanghao_signals import yanghao_signals
from gui.settings_dialogs import (
    ProjectAndSystemDialog,
    ProxyConfigDialog,
    VPNConfigDialog,
)
from gui.ui_effects import set_theme_status, show_theme_toast
from utils.tools import (
    get_app_root_dir,
    locked_append_text,
    sanitize_filename,
    save_google_config,
    spawn_new_instance,
)


class MainController:
    def __init__(
        self,
        ui,
        folder_path,
        main_window,
        project_spec=None,
        settings_manager=None,
        on_switch_project=None,
    ):
        self.ui = ui
        self.main_window = main_window
        self.folder_path = folder_path
        self.settings = settings_manager or app_settings
        self.project_spec = project_spec or resolve_project(
            self.settings.get("active_project", default="DemoEval")
        )
        self.on_switch_project = on_switch_project

        self.yanghao_task_version = 0
        self.remaining_count = 0
        self.flag_count = 0
        self.file_lock = QMutex()
        self._count_lock = QMutex()

        # ===== UI 状态 =====
        self.row_map = {}
        self.next_row = 0

        # ===== 运行状态 =====
        self.pool = QThreadPool()
        self.workers = {}
        self._active_batch_workers: set[int] = set()
        self.yanghao_loop_thread: YanghaoLoopThread | None = None
        self._stopping_loop_threads: list[YanghaoLoopThread] = []
        self.config = instantiate_project_config(self.project_spec)
        self.yanghao_config = instantiate_yanghao_config(self.project_spec)
        self.batch_task_cls = load_batch_task_class(self.project_spec)
        self.controller = RunController()

        self.actionProxyConfig: QAction | None = None
        self.actionProjectSystem: QAction | None = None
        self.actionNewInstance: QAction | None = None
        self._connected_signals: list[tuple] = []
        self._extra_field_specs: list[dict] = []
        self._extra_field_widgets: dict[str, QWidget] = {}
        self._suppress_table_item_changed = False

        # ===== 初始化逻辑 =====
        self._init_table()
        self._init_yanghao_table()
        self._init_dynamic_menu_actions()
        self._init_context_menu()
        self._bind_events()
        self._init_log_limit()
        self._init_project_ui()
        self._restore_ui_state()
        self._sync_network_to_configs()

        self.ui_update_cache = {}
        self.ui_refresh_timer: QTimer = QTimer(self.main_window)
        self.ui_refresh_timer.timeout.connect(self._batch_refresh_yanghao_ui)
        self.ui_refresh_timer.start(500)

        self._connect_global_signal(yanghao_signals.progress, self.on_yanghao_progress)
        self._connect_global_signal(yanghao_signals.finished, self.on_yanghao_finished)
        self._connect_global_signal(yanghao_signals.error, self.on_yanghao_error)
        self._connect_global_signal(yanghao_signals.log, self.on_yanghao_log)
        self._connect_global_signal(yanghao_signals.save_data, self.yanghao_save_success_info)
        self._connect_global_signal(yanghao_signals.crash_report, self.on_handle_crash_report)
        self._connect_global_signal(yanghao_signals.invite_code, self.on_yanghao_invite_code)

        mode_hint = (
            " | 调度模式: 循环挂机"
            if getattr(self.project_spec, "execution_mode", "batch") == "loop"
            else ""
        )
        self._append_log(
            f">>> 当前项目: [{self.project_spec.name}]{mode_hint} | 输出目录: {self.folder_path}"
        )

    def _w(self, name: str):
        """Safely lookup a widget or QAction by objectName across differing .ui layouts."""
        obj = getattr(self.ui, name, None)
        if obj is not None:
            return obj
        if hasattr(self.ui, "findChild"):
            return self.ui.findChild(QObject, name)
        return None

    def _connect_global_signal(self, signal, slot):
        signal.connect(slot, Qt.ConnectionType.QueuedConnection)
        self._connected_signals.append((signal, slot))

    def _init_log_limit(self):
        log_edit = self._w("logtextEdit")
        if log_edit is None:
            return
        try:
            max_blocks = max(100, int(self.settings.get("runtime", "log_max_blocks", 1000) or 1000))
        except (ValueError, TypeError):
            max_blocks = 1000
        log_edit.document().setMaximumBlockCount(max_blocks)

    def _append_log(self, text: str):
        log_edit = self._w("logtextEdit")
        if log_edit is not None:
            log_edit.append(text)

    def _init_dynamic_menu_actions(self):
        act_vpn = self._w("actionVPN")
        if act_vpn is not None:
            act_vpn.setText("VPN / 本地代理配置")

        self.actionProxyConfig = QAction("动态代理 / IP 池配置", self.main_window)
        self.actionProxyConfig.triggered.connect(self.on_menu_proxy_config_triggered)

        self.actionProjectSystem = QAction("项目与系统设置", self.main_window)
        self.actionProjectSystem.triggered.connect(self.on_menu_project_system_triggered)

        self.actionNewInstance = QAction("多开新窗口...", self.main_window)
        self.actionNewInstance.triggered.connect(self.on_menu_new_instance_triggered)

        menu = self._w("menu")
        if menu is not None:
            act_email = self._w("actionEmail")
            if act_email is not None and act_email in menu.actions():
                menu.insertAction(act_email, self.actionProxyConfig)
                menu.insertAction(act_email, self.actionProjectSystem)
                menu.insertAction(act_email, self.actionNewInstance)
            else:
                menu.addAction(self.actionProxyConfig)
                menu.addAction(self.actionProjectSystem)
                menu.addAction(self.actionNewInstance)

    def _init_context_menu(self):
        table = self._w("tableWidget_yanghao")
        if table is not None:
            table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            table.customContextMenuRequested.connect(self._show_menu)
            if not getattr(table, "_ctrl_item_changed_hooked", False):
                table.itemChanged.connect(self._on_yanghao_item_changed)
                table._ctrl_item_changed_hooked = True

        mappings = [
            ("pushButton_login", "clicked", self.handle_login),
            ("pushButton_logout", "clicked", self.handle_logout),
            ("yanghao_start", "triggered", self.yanghao_start),
            ("yanghao_stop", "triggered", self.yanghao_stop),
            ("yanghao_wait", "triggered", self.yanghao_wait),
            ("yanghao_recover", "triggered", self.yanghao_recover),
            ("import_file", "triggered", self.import_file),
            ("daochuwenben", "triggered", self.daochuwenben),
            ("actionVPN", "triggered", self.on_menu_vpn_config_triggered),
            ("actionEmail", "triggered", self.handle_config_action),
        ]
        for widget_name, sig_name, handler in mappings:
            w = self._w(widget_name)
            if w is not None:
                getattr(w, sig_name).connect(handler)

        shortcut_mappings = [
            ("btn_open_vpn", self.on_menu_vpn_config_triggered),
            ("btn_open_proxy", self.on_menu_proxy_config_triggered),
            ("btn_proxy_dialog_inline", self.on_menu_proxy_config_triggered),
            ("btn_open_system", self.on_menu_project_system_triggered),
            ("btn_system_dialog_inline", self.on_menu_project_system_triggered),
            ("btn_open_new_instance", self.on_menu_new_instance_triggered),
        ]
        for btn_name, handler in shortcut_mappings:
            btn = self._w(btn_name)
            if btn is not None:
                btn.clicked.connect(handler)

        if hasattr(self.ui, "themeChanged") and not getattr(self.ui, "_ctrl_theme_hooked", False):
            self.ui.themeChanged.connect(self._on_studio_theme_changed)
            self.ui._ctrl_theme_hooked = True

        if hasattr(self.ui, "fileDropped") and not getattr(self.ui, "_ctrl_drop_hooked", False):
            self.ui.fileDropped.connect(self._on_file_dropped)
            self.ui._ctrl_drop_hooked = True

        if hasattr(self.ui, "meteorShowerToggled") and not getattr(self.ui, "_ctrl_meteor_hooked", False):
            self.ui.meteorShowerToggled.connect(self._on_meteor_shower_toggled)
            self.ui._ctrl_meteor_hooked = True

    def _sync_network_to_configs(self):
        """Sync active VPN state and proxy settings onto config objects and UI hints."""
        vpn_cfg = vpn_manager.get_active_config()
        active_port = str(vpn_manager.get_active_port(vpn_cfg))
        proxy_cfg = self.settings.get_section("proxy")

        for cfg in (self.config, self.yanghao_config):
            if cfg is None:
                continue
            cfg.vpn_port = active_port
            cfg.vpn_config = copy.deepcopy(vpn_cfg)
            cfg.proxy_settings = copy.deepcopy(proxy_cfg)

        le_proxy = self._w("lineEdit_proxy")
        if le_proxy is not None:
            provider = str(proxy_cfg.get("dynamic_provider") or "tunnel").lower()
            hints = {
                "tunnel": "当前为动态隧道模式（留空即使用全局隧道配置，也可填覆盖代理）",
                "api": "动态代理提取 API URL（留空即使用全局配置）",
                "pool": "本地代理池文件路径 .txt（留空即使用全局配置）",
                "direct_proxy": "固定代理地址 http://user:pass@ip:port（留空即使用全局配置）",
            }
            le_proxy.setPlaceholderText(hints.get(provider, hints["tunnel"]))

    def _is_dark_ui(self) -> bool:
        return bool(getattr(self.ui, "_is_studio_dark", False))

    def _on_meteor_shower_toggled(self, enabled: bool):
        self.settings.set_value("ui_state", "meteor_shower", bool(enabled), persist=True)

    def _on_yanghao_item_changed(self, item):
        if self._suppress_table_item_changed or item is None or item.column() != 0:
            return
        if hasattr(self.ui, "reapply_table_filter"):
            self.ui.reapply_table_filter()
        self._refresh_studio_stats()

    def _on_file_dropped(self, file_path: str):
        if self.is_running():
            show_theme_toast(self.ui, "任务运行中，请停止后再导入新文件", "warning")
            return
        if self.load_file_to_table(file_path):
            show_theme_toast(self.ui, f"已导入账号文件: {os.path.basename(file_path)}", "success")

    def _on_studio_theme_changed(self, theme_id: str):
        self.settings.set_value("ui_state", "studio_theme", str(theme_id), persist=True)
        table = self._w("tableWidget_yanghao")
        if table is not None:
            for r in range(table.rowCount()):
                item = table.item(r, 4)
                if not item:
                    continue
                txt = item.text().strip()
                if txt == "完成":
                    item.setForeground(self._status_color("success"))
                elif any(k in txt for k in ("错误", "失败", "崩溃")):
                    item.setForeground(self._status_color("fail"))
                elif txt:
                    item.setForeground(self._status_color("running"))

    def _status_color(self, kind: str) -> QColor:
        if self._is_dark_ui():
            dark_map = {
                "running": QColor("#38BDF8"),
                "success": QColor("#34D399"),
                "fail": QColor("#FB7185"),
                "warning": QColor("#FBBF24"),
                "default": QColor("#E2E8F0"),
            }
            return dark_map.get(kind, dark_map["default"])
        light_map = {
            "running": QColor(Qt.GlobalColor.blue),
            "success": QColor(Qt.GlobalColor.darkGreen),
            "fail": QColor(Qt.GlobalColor.red),
            "warning": QColor("#FF8C00"),
            "default": QColor(Qt.GlobalColor.black),
        }
        return light_map.get(kind, light_map["default"])

    def _refresh_studio_stats(self):
        if not hasattr(self.ui, "update_stats"):
            return
        table = self._w("tableWidget_yanghao")
        if table is None:
            return
        total = table.rowCount()
        done = 0
        fail = 0
        for row in range(total):
            chk = table.item(row, 0)
            st = table.item(row, 4)
            st_txt = st.text().strip() if st else ""
            if chk is not None and chk.checkState() == Qt.CheckState.Checked:
                done += 1
            elif "错误" in st_txt or "失败" in st_txt or "崩溃" in st_txt:
                fail += 1
        remain = max(0, total - done - fail)
        self.ui.update_stats(total, done, fail, remain)

    def _on_quick_switch_project(self, idx: int):
        cb_proj = self._w("combo_project_switcher")
        if cb_proj is None or idx < 0:
            return
        target = cb_proj.itemData(idx)
        if not target or target == self.project_spec.name:
            return
        if self.is_running():
            QMessageBox.warning(
                self.main_window,
                "无法切换",
                "当前仍有任务正在运行，请先停止任务后再切换项目。",
            )
            cur_idx = cb_proj.findData(self.project_spec.name)
            if cur_idx >= 0:
                cb_proj.blockSignals(True)
                cb_proj.setCurrentIndex(cur_idx)
                cb_proj.blockSignals(False)
            return
        if callable(self.on_switch_project):
            self.save_ui_state()
            self.settings.set_value("active_project", None, target, persist=True)
            self.on_switch_project(target)

    def _init_project_ui(self):
        """Populate project switcher, mode selector, and project-specific extra fields."""
        self._extra_field_specs = []
        self._extra_field_widgets = {}

        cb_proj = self._w("combo_project_switcher")
        if cb_proj is not None:
            cb_proj.blockSignals(True)
            cb_proj.clear()
            projects_map = discover_projects()
            for name in sorted(projects_map.keys(), key=str.lower):
                cb_proj.addItem(name, name)
            cur_idx = cb_proj.findData(self.project_spec.name)
            if cur_idx >= 0:
                cb_proj.setCurrentIndex(cur_idx)
            cb_proj.blockSignals(False)
            if not getattr(cb_proj, "_studio_switcher_connected", False):
                cb_proj.currentIndexChanged.connect(self._on_quick_switch_project)
                cb_proj._studio_switcher_connected = True

        cb_wt = self._w("comboBox_workerType")
        task_modes = getattr(self.project_spec, "task_modes", None) or {}
        if cb_wt is not None and task_modes:
            cb_wt.clear()
            for idx in sorted(task_modes.keys()):
                cb_wt.addItem(str(task_modes[idx]), idx)

        show_invite = bool(getattr(self.project_spec, "show_invite_code", True))
        w_invite = self._w("widget_invite_row")
        if w_invite is not None:
            w_invite.setVisible(show_invite)

        if not getattr(self.ui, "_is_studio_window", False):
            show_batch = bool(getattr(self.project_spec, "show_batch_fields", True))
            w_batch = self._w("widget_batch_settings")
            if w_batch is not None:
                w_batch.setVisible(show_batch)

        form = self._w("projectFieldsLayout")
        if not isinstance(form, QFormLayout):
            return

        lbl_empty = self._w("label_no_extra_fields")
        for row_idx in range(form.rowCount() - 1, -1, -1):
            row_items = []
            for role in (
                QFormLayout.ItemRole.LabelRole,
                QFormLayout.ItemRole.FieldRole,
                QFormLayout.ItemRole.SpanningRole,
            ):
                it = form.itemAt(row_idx, role)
                if it is not None and it.widget() is not None:
                    row_items.append(it.widget())
            if lbl_empty is not None and lbl_empty in row_items:
                continue
            form.removeRow(row_idx)

        extra_fields = getattr(self.project_spec, "extra_fields", None) or []
        if lbl_empty is not None:
            lbl_empty.setVisible(len(extra_fields) == 0)

        for field_spec in extra_fields:
            if not isinstance(field_spec, dict):
                continue
            key = str(field_spec.get("key") or "").strip()
            if not key:
                continue
            label_text = str(field_spec.get("label") or key)
            ftype = str(field_spec.get("type") or "text").strip().lower()
            widget: QWidget

            if ftype == "password":
                le = QLineEdit()
                le.setEchoMode(QLineEdit.EchoMode.Password)
                if field_spec.get("placeholder"):
                    le.setPlaceholderText(str(field_spec["placeholder"]))
                if field_spec.get("default") not in (None, ""):
                    le.setText(str(field_spec["default"]))
                widget = le
            elif ftype == "int":
                sb = QSpinBox()
                sb.setRange(
                    int(field_spec.get("min", 0)),
                    int(field_spec.get("max", 999999)),
                )
                sb.setValue(int(field_spec.get("default", 0) or 0))
                widget = sb
            elif ftype == "checkbox":
                chk = QCheckBox(str(field_spec.get("text") or ""))
                chk.setChecked(bool(field_spec.get("default", False)))
                widget = chk
            elif ftype == "select":
                cb = QComboBox()
                for opt in field_spec.get("options") or []:
                    if isinstance(opt, (list, tuple)) and len(opt) >= 2:
                        cb.addItem(str(opt[0]), opt[1])
                    else:
                        cb.addItem(str(opt), opt)
                if "default" in field_spec and field_spec["default"] is not None:
                    idx = cb.findData(field_spec["default"])
                    if idx >= 0:
                        cb.setCurrentIndex(idx)
                widget = cb
            else:
                le = QLineEdit()
                if field_spec.get("placeholder"):
                    le.setPlaceholderText(str(field_spec["placeholder"]))
                if field_spec.get("default") not in (None, ""):
                    le.setText(str(field_spec["default"]))
                widget = le

            if field_spec.get("object_name"):
                widget.setObjectName(str(field_spec["object_name"]))

            form.addRow(QLabel(label_text), widget)
            self._extra_field_specs.append(field_spec)
            self._extra_field_widgets[key] = widget

    @staticmethod
    def _read_extra_field_value(spec: dict, widget: QWidget):
        ftype = str(spec.get("type") or "text").strip().lower()
        if ftype == "int" and isinstance(widget, QSpinBox):
            return int(widget.value())
        if ftype == "checkbox" and isinstance(widget, QCheckBox):
            return bool(widget.isChecked())
        if ftype == "select" and isinstance(widget, QComboBox):
            return widget.currentData()
        if isinstance(widget, QLineEdit):
            return widget.text().strip()
        return None

    @staticmethod
    def _write_extra_field_value(spec: dict, widget: QWidget, val):
        ftype = str(spec.get("type") or "text").strip().lower()
        if ftype == "int" and isinstance(widget, QSpinBox):
            try:
                widget.setValue(int(val))
            except (TypeError, ValueError):
                pass
        elif ftype == "checkbox" and isinstance(widget, QCheckBox):
            if isinstance(val, bool):
                widget.setChecked(val)
        elif ftype == "select" and isinstance(widget, QComboBox):
            idx = widget.findData(val)
            if idx >= 0:
                widget.setCurrentIndex(idx)
        elif isinstance(widget, QLineEdit) and val is not None:
            widget.setText(str(val))

    def _collect_extra_fields_to_configs(self):
        """Sync dynamic extra_fields values into config.extras / yanghao_config.extras and mapped attributes."""
        extras: dict = {}
        for spec in self._extra_field_specs:
            key = str(spec.get("key") or "").strip()
            widget = self._extra_field_widgets.get(key)
            if not key or widget is None:
                continue
            val = self._read_extra_field_value(spec, widget)
            extras[key] = val
            attr = str(spec.get("config_attr") or "").strip()
            if attr:
                for cfg in (self.config, self.yanghao_config):
                    if cfg is not None:
                        setattr(cfg, attr, val)

        for cfg in (self.config, self.yanghao_config):
            if cfg is not None:
                cfg.extras = copy.deepcopy(extras)

    def _restore_ui_state(self):
        state = self.settings.get_section("ui_state")
        by_proj = self.settings.get_section("ui_state_by_project")
        proj_state = (
            by_proj.get(self.project_spec.name, {})
            if isinstance(by_proj, dict)
            else {}
        )
        if not isinstance(proj_state, dict):
            proj_state = {}

        if isinstance(state, dict):
            global_text_widgets = [
                ("thread_count", "lineEdit_register_thread"),
                ("register_num", "lineEdit_register_num"),
                ("code_retry", "lineEdit_register_jiemanum"),
                ("captcha_api_key", "lineEdit_dama_apikey"),
                ("proxy_input", "lineEdit_proxy"),
            ]
            for key, w_name in global_text_widgets:
                val = state.get(key)
                w = self._w(w_name)
                if w is not None and isinstance(val, str) and val != "":
                    w.setText(val)

            radio_idx = state.get("proxy_radio")
            if radio_idx is not None:
                radio_map = {
                    0: self._w("radioButton_noproxy"),
                    1: self._w("radioButton_Virtual_proxy"),
                    2: self._w("radioButton_proxy"),
                }
                rb = radio_map.get(radio_idx)
                if rb is not None:
                    rb.setChecked(True)

            rand_pwd = state.get("random_password")
            chk_pwd = self._w("checkBox_password")
            if chk_pwd is not None and isinstance(rand_pwd, bool):
                chk_pwd.setChecked(rand_pwd)

        if bool(getattr(self.project_spec, "show_invite_code", True)):
            inv_val = proj_state.get("invite_code")
            w_inv = self._w("lineEdit_invatecode")
            if w_inv is not None and isinstance(inv_val, str) and inv_val != "":
                w_inv.setText(inv_val)

        if self._extra_field_specs:
            saved_extras = proj_state.get("extras")
            if not isinstance(saved_extras, dict):
                saved_extras = {}
            for spec in self._extra_field_specs:
                key = str(spec.get("key") or "").strip()
                widget = self._extra_field_widgets.get(key)
                if not key or widget is None:
                    continue
                if spec.get("persist", True) is False:
                    continue
                if key in saved_extras:
                    self._write_extra_field_value(spec, widget, saved_extras[key])
                elif key == "transfer_value" and isinstance(proj_state.get("transfer_value"), str) and proj_state.get("transfer_value"):
                    self._write_extra_field_value(spec, widget, proj_state["transfer_value"])
        else:
            val = proj_state.get("transfer_value")
            w = self._w("lineEdit_zhuanzhang_value")
            if w is not None and isinstance(val, str) and val != "":
                w.setText(val)

        wt_idx = proj_state.get("worker_type_index")
        cb_wt = self._w("comboBox_workerType")
        if cb_wt is not None and isinstance(wt_idx, int) and 0 <= wt_idx < cb_wt.count():
            cb_wt.setCurrentIndex(wt_idx)

    def save_ui_state(self):
        """Persist global and per-project UI inputs into app_settings.json."""
        try:
            proxy_radio = 0
            if self._w("radioButton_Virtual_proxy") and self._w("radioButton_Virtual_proxy").isChecked():
                proxy_radio = 1
            elif self._w("radioButton_proxy") and self._w("radioButton_proxy").isChecked():
                proxy_radio = 2

            cb_wt = self._w("comboBox_workerType")
            chk_pwd = self._w("checkBox_password")

            def _txt(name: str) -> str:
                w = self._w(name)
                return w.text().strip() if w is not None else ""

            global_payload = {
                "thread_count": _txt("lineEdit_register_thread"),
                "register_num": _txt("lineEdit_register_num"),
                "code_retry": _txt("lineEdit_register_jiemanum"),
                "captcha_api_key": _txt("lineEdit_dama_apikey"),
                "proxy_input": _txt("lineEdit_proxy"),
                "proxy_radio": proxy_radio,
                "random_password": bool(chk_pwd.isChecked()) if chk_pwd is not None else None,
            }
            proj_payload: dict = {
                "worker_type_index": cb_wt.currentIndex() if cb_wt is not None else None,
            }
            if bool(getattr(self.project_spec, "show_invite_code", True)):
                proj_payload["invite_code"] = _txt("lineEdit_invatecode")

            if self._extra_field_specs:
                extras_saved: dict = {}
                for spec in self._extra_field_specs:
                    if spec.get("persist", True) is False:
                        continue
                    key = str(spec.get("key") or "").strip()
                    widget = self._extra_field_widgets.get(key)
                    if key and widget is not None:
                        extras_saved[key] = self._read_extra_field_value(spec, widget)
                proj_payload["extras"] = extras_saved
                if "transfer_value" in extras_saved:
                    proj_payload["transfer_value"] = str(extras_saved["transfer_value"] or "")
            elif self._w("lineEdit_zhuanzhang_value") is not None:
                proj_payload["transfer_value"] = _txt("lineEdit_zhuanzhang_value")

            self.settings.update_section("ui_state", global_payload, persist=True)
            self.settings.update_section(
                "ui_state_by_project",
                {self.project_spec.name: proj_payload},
                persist=True,
            )
        except Exception as e:
            print(f"[MainController] save_ui_state failed: {e}")

    # ------------------ 菜单配置对话框 ------------------
    def on_menu_vpn_config_triggered(self):
        dlg = VPNConfigDialog(self.settings.get_section("vpn"), self.main_window)
        if dlg.exec():
            new_cfg = dlg.get_config()
            self.settings.update_section("vpn", new_cfg, persist=True)
            ok, msg = vpn_manager.apply(new_cfg)
            self._sync_network_to_configs()
            prefix = "✅" if ok else "❌"
            self._append_log(f"{prefix} {msg}")
            show_theme_toast(self.ui, msg, "success" if ok else "error")

    def on_menu_proxy_config_triggered(self):
        dlg = ProxyConfigDialog(self.settings.get_section("proxy"), self.main_window)
        if dlg.exec():
            new_cfg = dlg.get_config()
            self.settings.update_section("proxy", new_cfg, persist=True)
            self._sync_network_to_configs()
            provider = new_cfg.get("dynamic_provider", "tunnel")
            msg = f"动态代理配置已保存，当前方式: {provider}"
            self._append_log(f"✅ {msg}")
            show_theme_toast(self.ui, msg, "success")

    def on_menu_project_system_triggered(self):
        if self.is_running():
            QMessageBox.warning(
                self.main_window,
                "无法切换",
                "当前仍有任务正在运行，请先停止任务后再切换项目或修改系统设置。",
            )
            return

        projects_map = discover_projects()
        dlg = ProjectAndSystemDialog(
            projects_map=projects_map,
            active_project=self.project_spec.name,
            output_cfg=self.settings.get_section("output"),
            runtime_cfg=self.settings.get_section("runtime"),
            settings_path=self.settings.path,
            parent=self.main_window,
        )
        if not dlg.exec():
            return

        res = dlg.get_result()
        self.settings.update_section("output", res["output"], persist=True)
        self.settings.update_section("runtime", res["runtime"], persist=True)

        title = self.main_window.windowTitle() if self.main_window else self.project_spec.name
        self.folder_path = self.settings.resolve_output_dir(title or self.project_spec.name)
        self._init_log_limit()
        if hasattr(self.ui, "set_project_header"):
            self.ui.set_project_header(self.project_spec.name, self.folder_path)

        target_project = res.get("active_project") or self.project_spec.name
        if target_project != self.project_spec.name and callable(self.on_switch_project):
            self.save_ui_state()
            self.settings.set_value("active_project", None, target_project, persist=True)
            self.on_switch_project(target_project)
            return

        self._append_log(f"✅ 系统设置已保存 | 输出目录: {self.folder_path}")
        show_theme_toast(self.ui, "系统与输出设置已保存", "success")

    def on_menu_new_instance_triggered(self):
        projects_map = discover_projects()
        names = sorted(projects_map.keys(), key=str.lower) or [self.project_spec.name]
        default_idx = names.index(self.project_spec.name) if self.project_spec.name in names else 0

        chosen, ok = QInputDialog.getItem(
            self.main_window,
            "多开新窗口",
            "选择新窗口要启动的项目：",
            names,
            default_idx,
            False,
        )
        if not ok or not chosen:
            return

        default_cfg_path = os.path.abspath(os.path.join(get_app_root_dir(), "app_settings.json"))
        custom_settings = (
            self.settings.path
            if os.path.abspath(self.settings.path) != default_cfg_path
            else None
        )
        ok_spawn, msg = spawn_new_instance(project_name=chosen, settings_path=custom_settings)
        prefix = "✅" if ok_spawn else "❌"
        self._append_log(f"{prefix} {msg}")
        show_theme_toast(self.ui, msg, "success" if ok_spawn else "error")
        if not ok_spawn:
            QMessageBox.warning(self.main_window, "多开失败", msg)

    # ------------------ 表格初始化 ------------------
    def _init_table(self):
        table = self._w("tableWidget")
        if table is None:
            return
        table.setColumnCount(3)
        table.setHorizontalHeaderLabels(["账号", "密码", "状态"])
        table.setRowCount(0)

        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setColumnWidth(0, 260)
        table.setColumnWidth(1, 180)

        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setStretchLastSection(True)

    def _init_yanghao_table(self):
        table = self._w("tableWidget_yanghao")
        if table is None:
            return
        table.setColumnCount(5)
        table.setHorizontalHeaderLabels(["序号", "信息一", "信息二", "信息三", "状态"])
        table.setRowCount(0)

        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

        table.setColumnWidth(0, 45)
        table.setColumnWidth(1, 180)
        table.setColumnWidth(2, 180)
        table.setColumnWidth(3, 180)

        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        header.setStretchLastSection(True)

    # ------------------ 事件绑定 ------------------
    def _bind_events(self):
        btn_start = self._w("pushButton_start")
        if btn_start is not None:
            btn_start.clicked.connect(self.start_batch)
        btn_stop = self._w("pushButton_stop")
        if btn_stop is not None:
            btn_stop.clicked.connect(self.stop_all)

    # ------------------ 启动注册/批量任务 ------------------
    def start_batch(self):
        if self.batch_task_cls is None:
            QMessageBox.warning(
                self.main_window,
                "不支持的操作",
                f"项目 [{self.project_spec.name}] 未定义批量生成/注册任务 (task.py)。",
            )
            return

        self._collect_config_from_ui()
        self._sync_network_to_configs()
        self.save_ui_state()

        self.config.current_count = 0
        self.row_map.clear()
        self.next_row = 0

        table = self._w("tableWidget")
        if table is not None:
            table.setRowCount(0)
        self.set_ui_locked(True)

        for worker in list(self.workers.values()):
            worker.stop()
            worker.wait()
        self.workers.clear()
        self._active_batch_workers.clear()

        le_invite = self._w("lineEdit_invatecode")
        le_dama = self._w("lineEdit_dama_apikey")
        self.config.referCode = le_invite.text().strip() if le_invite else ""
        self.config.captcha_api_key = le_dama.text().strip() if le_dama else ""
        self.config.proxy_type = self.get_proxy_type()
        self.config.password_type = self.get_password_type()
        self._collect_extra_fields_to_configs()

        for i in range(self.config.thread_count):
            self._active_batch_workers.add(i)
            worker = BaseWorker(
                thread_id=i,
                task_cls=self.batch_task_cls,
                config=self.config,
            )
            self._bind_worker(worker)
            self.workers[i] = worker
            worker.start()

        set_theme_status(self.ui, "running", "运行中")

    # ------------------ 启动任务（常规批量模式 / 循环挂机模式） ------------------
    def yanghao_start(self):
        accounts = self.get_yanghao_table_data()
        self._start_yanghao_accounts(accounts, clear_all_statuses=True)

    def _start_yanghao_accounts(self, accounts: list[dict], clear_all_statuses: bool = True):
        if self.yanghao_loop_thread is not None and self.yanghao_loop_thread.isRunning():
            self._append_log(">>> 循环挖矿线程已在运行中，如需重启请先点击停止。")
            show_theme_toast(self.ui, "循环挖矿线程已在运行中", "warning")
            return

        if not accounts:
            self._append_log(">>> 未找到待执行账号")
            set_theme_status(self.ui, "idle", "待命中", show_toast=False)
            show_theme_toast(self.ui, "未找到待执行账号，请先导入", "warning")
            return

        cb_wt = self._w("comboBox_workerType")
        worker_type = cb_wt.currentIndex() if cb_wt is not None else 0
        if worker_type not in self.project_spec.task_registry:
            msg = f"当前项目 [{self.project_spec.name}] 未配置模式索引 [{worker_type}] 的执行任务"
            self._append_log(f"❌ {msg}")
            set_theme_status(self.ui, "idle", "待命中", show_toast=False)
            show_theme_toast(self.ui, msg, "error")
            return

        self.yanghao_task_version += 1
        current_version = self.yanghao_task_version
        self.remaining_count = len(accounts)

        self.controller.stop()
        self.pool.clear()
        self.controller.reset()

        self.yanghao_config.worker_type = worker_type
        self.yanghao_config.proxy_type = self.get_proxy_type()

        le_invite = self._w("lineEdit_invatecode")
        le_dama = self._w("lineEdit_dama_apikey")
        le_pk = self._w("lineEdit_private_key")
        le_val = self._w("lineEdit_zhuanzhang_value")

        self.yanghao_config.referralCode = le_invite.text().strip() if le_invite else ""
        self.yanghao_config.api_key = le_dama.text().strip() if le_dama else ""
        self.yanghao_config.secret_token = le_pk.text().strip() if le_pk else ""
        self.yanghao_config.zhuanzhang_value = le_val.text().strip() if le_val else ""
        self._collect_extra_fields_to_configs()

        self._sync_network_to_configs()
        self.save_ui_state()

        self.set_ui_locked(True)
        if clear_all_statuses:
            self._clear_yanghao_status_column()
        else:
            table = self._w("tableWidget_yanghao")
            if table is not None:
                self._suppress_table_item_changed = True
                try:
                    for acc in accounts:
                        row = acc.get("row", -1)
                        if 0 <= row < table.rowCount():
                            chk = table.item(row, 0)
                            if chk is not None:
                                chk.setCheckState(Qt.CheckState.Unchecked)
                            st = table.item(row, 4)
                            if st is None:
                                st = QTableWidgetItem()
                                st.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                                table.setItem(row, 4, st)
                            st.setText("")
                            self.ui_update_cache.pop(row, None)
                finally:
                    self._suppress_table_item_changed = False
                if hasattr(self.ui, "reapply_table_filter"):
                    self.ui.reapply_table_filter()
                self._refresh_studio_stats()

        runtime = self.settings.get_section("runtime")
        try:
            max_limit = max(1, int(runtime.get("max_threads_limit") or 200))
        except (ValueError, TypeError):
            max_limit = 200

        thread_count = self._safe_int(self._w("lineEdit_register_thread"), 10, 1, max_limit)

        task_exec_modes = getattr(self.project_spec, "task_execution_modes", None) or {}
        effective_exec_mode = task_exec_modes.get(
            worker_type, getattr(self.project_spec, "execution_mode", "batch")
        )
        if effective_exec_mode == "loop":
            self.remaining_count = 0
            task_path = self.project_spec.task_registry[worker_type]
            loop_thread = YanghaoLoopThread(
                accounts=accounts,
                check_func=self.controller.check,
                worker_config=copy.copy(self.yanghao_config),
                max_threads=thread_count,
                task_cls_or_path=task_path,
            )
            self.yanghao_loop_thread = loop_thread
            loop_thread.finished.connect(
                lambda t=loop_thread: self._on_yanghao_loop_finished(t)
            )
            self._append_log(
                f">>> 循环任务启动 [{self.project_spec.name}]: 共 {len(accounts)} 个账号，"
                f"并发 {thread_count}，循环周期 {loop_thread.cycle_seconds} 秒"
            )
            set_theme_status(self.ui, "running", "循环挖矿中")
            loop_thread.start()
            return

        self.pool.setMaxThreadCount(thread_count)

        self._append_log(
            f">>> 任务启动 [{self.project_spec.name}]: 共 {len(accounts)} 个账号，并发 {thread_count}，版本号: {current_version}"
        )
        set_theme_status(self.ui, "running", "任务运行中")
        self._yanghao_batch_recursive(accounts, current_version)

    def _yanghao_batch_recursive(self, remaining_accounts, version):
        if version != self.yanghao_task_version or not self.controller._running:
            return

        if self.controller._is_paused:
            QTimer.singleShot(
                1000, lambda: self._yanghao_batch_recursive(remaining_accounts, version)
            )
            return

        if not remaining_accounts:
            self._append_log(">>> 所有账号已加入队列")
            return

        runtime = self.settings.get_section("runtime")
        try:
            batch_size = max(1, int(runtime.get("batch_dispatch_size") or 5))
        except (ValueError, TypeError):
            batch_size = 5
        try:
            interval_ms = max(10, int(runtime.get("batch_dispatch_interval_ms") or 300))
        except (ValueError, TypeError):
            interval_ms = 300

        current_batch = remaining_accounts[:batch_size]
        next_accounts = remaining_accounts[batch_size:]

        save_rules = get_merged_save_rules(self.project_spec)
        task_registry = self.project_spec.task_registry

        for acc in current_batch:
            task_config = copy.copy(self.yanghao_config)
            runnable = YanghaoRunnable(
                acc,
                self.controller.check,
                task_config,
                task_registry=task_registry,
                save_rules=save_rules,
            )
            self.pool.start(runnable)

        if next_accounts:
            QTimer.singleShot(
                interval_ms, lambda: self._yanghao_batch_recursive(next_accounts, version)
            )

    def _on_yanghao_loop_finished(self, thread=None):
        if thread is not None and thread in self._stopping_loop_threads:
            self._stopping_loop_threads.remove(thread)
        if thread is None or self.yanghao_loop_thread is thread:
            self.yanghao_loop_thread = None

        if not self.is_running():
            self.set_ui_locked(False)
            self._batch_refresh_yanghao_ui()
            if getattr(self.controller, "_running", False):
                set_theme_status(self.ui, "done", "全部完成")
            else:
                set_theme_status(self.ui, "stopped", "已停止")

    # ------------------ 配置邮箱 ------------------
    def handle_config_action(self):
        email, ok1 = QInputDialog.getText(
            self.main_window,
            "配置谷歌邮箱",
            "请输入 Gmail 地址 (例如: user@gmail.com):",
        )
        if not (ok1 and email.strip()):
            return

        pwd, ok2 = QInputDialog.getText(
            self.main_window,
            "配置应用密码",
            "请输入16位 Google 应用专用密码\n(系统会自动处理空格):",
            echo=QLineEdit.EchoMode.Password,
        )
        if not (ok2 and pwd.strip()):
            return

        success, result = save_google_config(email, pwd)
        if success:
            QMessageBox.information(
                self.main_window,
                "配置成功",
                f"邮箱 [{email}] 的配置已成功保存！\n\n配置文件：{os.path.basename(result)}",
            )
        else:
            QMessageBox.warning(self.main_window, "配置失败", f"保存出错：{result}")

    def get_proxy_type(self):
        le_proxy = self._w("lineEdit_proxy")
        proxy_text = le_proxy.text().strip() if le_proxy is not None else ""
        if self.config is not None:
            self.config.api_proxy_url = proxy_text
        if self.yanghao_config is not None:
            self.yanghao_config.api_proxy_url = proxy_text

        rb_virt = self._w("radioButton_Virtual_proxy")
        if rb_virt is not None and rb_virt.isChecked():
            return 1
        rb_dyn = self._w("radioButton_proxy")
        if rb_dyn is not None and rb_dyn.isChecked():
            return 2
        return 0

    def get_password_type(self):
        chk_pwd = self._w("checkBox_password")
        is_random = bool(chk_pwd.isChecked()) if chk_pwd is not None else True
        if not is_random:
            le_pwd = self._w("lineEdit_register_password")
            self.config.password = le_pwd.text().strip() if le_pwd is not None else ""
        return is_random

    def import_file(self):
        last_dir = str(self.settings.get("ui_state", "last_open_dir", "") or "").strip()
        if not last_dir or not os.path.isdir(last_dir):
            last_dir = os.path.expanduser("~")

        parent_widget = self._w("centralwidget") or self.main_window
        file_path, _ = QFileDialog.getOpenFileName(
            parent_widget,
            "选择文本文件",
            last_dir,
            "Text Files (*.txt);;All Files (*)",
        )
        if not file_path:
            return

        self.settings.set_value("ui_state", "last_open_dir", os.path.dirname(file_path), persist=True)
        self.load_file_to_table(file_path)

    def daochuwenben(self):
        table = self._w("tableWidget_yanghao")
        if table is None:
            return
        row_count = table.rowCount()
        export_lines = []

        for row in range(row_count):
            check_item = table.item(row, 0)
            if not check_item or check_item.checkState() == Qt.CheckState.Unchecked:
                row_data = []
                for col in (1, 2, 3):
                    item = table.item(row, col)
                    text = item.text().strip() if item else ""
                    row_data.append(text)

                if any(row_data):
                    export_lines.append("----".join(row_data))

        if not export_lines:
            QMessageBox.warning(self.main_window, "提醒", "当前没有未成功的账号可供导出")
            return

        default_path = os.path.join(self.folder_path, "failed_tasks.txt")
        save_path, _ = QFileDialog.getSaveFileName(
            self.main_window,
            "导出未成功执行任务",
            default_path,
            "Text Files (*.txt);;All Files (*)",
        )
        if not save_path:
            return

        self.save_to_txt(export_lines, target_path=save_path)

    def save_to_txt(self, lines, target_path: str | None = None):
        try:
            full_path = target_path or os.path.join(self.folder_path, "failed_tasks.txt")
            parent_dir = os.path.dirname(os.path.abspath(full_path))
            os.makedirs(parent_dir, exist_ok=True)

            with open(full_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))

            msg = QMessageBox(self.main_window)
            msg.setWindowFlags(Qt.WindowType.WindowStaysOnTopHint)
            msg.setIcon(QMessageBox.Icon.Information)
            msg.setWindowTitle("导出成功")
            msg.setText(f"已导出 {len(lines)} 条数据")
            msg.setInformativeText(f"保存路径：\n{full_path}")
            msg.setStandardButtons(QMessageBox.StandardButton.Ok)
            msg.button(QMessageBox.StandardButton.Ok).setText("确定")
            msg.exec()

        except Exception as e:
            QMessageBox.warning(self.main_window, "导出失败", f"写入文件失败：{e}")

    def _clear_yanghao_status_column(self):
        log_edit = self._w("logtextEdit")
        if log_edit is not None:
            log_edit.clear()
        table = self._w("tableWidget_yanghao")
        if table is None:
            return
        status_col = 4

        for row in range(table.rowCount()):
            item = table.item(row, status_col)
            if not item:
                item = QTableWidgetItem()
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                table.setItem(row, status_col, item)
            item.setText("")

        self.ui_update_cache.clear()
        self._refresh_studio_stats()

    def load_file_to_table(self, path) -> bool:
        table = self._w("tableWidget_yanghao")
        if table is None:
            return False

        content = None
        last_err = None
        for enc in ("utf-8-sig", "gbk", "utf-8"):
            try:
                with open(path, "r", encoding=enc, errors=("ignore" if enc == "utf-8" else "strict")) as f:
                    content = f.read()
                break
            except Exception as e:
                last_err = e

        if content is None:
            QMessageBox.warning(self.main_window, "导入失败", f"读取文件失败：{last_err}")
            return False

        lines = content.splitlines()
        self._suppress_table_item_changed = True
        try:
            table.setRowCount(0)

            for line in lines:
                if not line.strip():
                    continue

                fields = [part.strip() for part in line.split("----")]
                if len(fields) > 3:
                    col_values = [fields[0], fields[1], "----".join(fields[2:])]
                else:
                    col_values = (fields + ["", "", ""])[:3]

                row = table.rowCount()
                table.insertRow(row)

                check_item = QTableWidgetItem("")
                check_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
                check_item.setCheckState(Qt.CheckState.Unchecked)
                table.setItem(row, 0, check_item)

                for col_idx, value in enumerate(col_values):
                    item = QTableWidgetItem(value)
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    table.setItem(row, col_idx + 1, item)

                status_item = QTableWidgetItem("")
                status_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                table.setItem(row, 4, status_item)
        finally:
            self._suppress_table_item_changed = False

        table.setColumnWidth(0, 45)
        self._append_log(f">>> 已导入 {table.rowCount()} 条账号记录: {path}")
        if hasattr(self.ui, "reapply_table_filter"):
            self.ui.reapply_table_filter()
        self._refresh_studio_stats()
        return True

    def _selected_yanghao_rows(self) -> list[int]:
        table = self._w("tableWidget_yanghao")
        if table is None:
            return []
        rows: set[int] = set()
        sel_model = table.selectionModel()
        if sel_model is not None:
            for idx in sel_model.selectedIndexes():
                if 0 <= idx.row() < table.rowCount():
                    rows.add(idx.row())
        if not rows:
            cur = table.currentRow()
            if 0 <= cur < table.rowCount():
                rows.add(cur)
        return sorted(rows)

    def _reset_selected_yanghao_rows(self, rows: list[int]):
        if self.is_running():
            show_theme_toast(self.ui, "任务运行中，请停止后再重置选中行", "warning")
            return
        table = self._w("tableWidget_yanghao")
        if table is None or not rows:
            return
        default_fg = table.palette().color(table.palette().ColorRole.Text)
        self._suppress_table_item_changed = True
        try:
            for row in rows:
                if not (0 <= row < table.rowCount()):
                    continue
                chk = table.item(row, 0)
                if chk is not None:
                    chk.setCheckState(Qt.CheckState.Unchecked)
                st = table.item(row, 4)
                if st is None:
                    st = QTableWidgetItem()
                    st.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    table.setItem(row, 4, st)
                st.setText("")
                st.setForeground(default_fg)
                self.ui_update_cache.pop(row, None)
        finally:
            self._suppress_table_item_changed = False
        if hasattr(self.ui, "reapply_table_filter"):
            self.ui.reapply_table_filter()
        self._refresh_studio_stats()
        show_theme_toast(self.ui, f"已重置 {len(rows)} 行状态", "info")

    def _rerun_selected_yanghao_rows(self, rows: list[int]):
        if self.is_running():
            show_theme_toast(self.ui, "任务运行中，请停止后再重跑选中行", "warning")
            return
        table = self._w("tableWidget_yanghao")
        if table is None or not rows:
            return
        accounts = []
        for row in rows:
            if not (0 <= row < table.rowCount()):
                continue
            v1 = table.item(row, 1).text().strip() if table.item(row, 1) else ""
            v2 = table.item(row, 2).text().strip() if table.item(row, 2) else ""
            v3 = table.item(row, 3).text().strip() if table.item(row, 3) else ""
            if not (v1 or v2 or v3):
                continue
            accounts.append({
                "row": row,
                "info_1": v1,
                "info_2": v2,
                "info_3": v3,
            })
        self._start_yanghao_accounts(accounts, clear_all_statuses=False)

    def _show_menu(self, pos):
        table = self._w("tableWidget_yanghao")
        if table is None:
            return
        menu = QMenu(table)

        clicked_row = table.indexAt(pos).row()
        target_rows = self._selected_yanghao_rows()
        if 0 <= clicked_row < table.rowCount() and clicked_row not in target_rows:
            target_rows = sorted(set(target_rows) | {clicked_row})
        if target_rows:
            running = self.is_running()
            act_reset = QAction(f"重置选中行状态 ({len(target_rows)})", menu)
            act_reset.setEnabled(not running)
            act_reset.triggered.connect(lambda _c=False, r=list(target_rows): self._reset_selected_yanghao_rows(r))
            act_rerun = QAction(f"仅重跑选中行 ({len(target_rows)})", menu)
            act_rerun.setEnabled(not running)
            act_rerun.triggered.connect(lambda _c=False, r=list(target_rows): self._rerun_selected_yanghao_rows(r))
            menu.addAction(act_reset)
            menu.addAction(act_rerun)
            menu.addSeparator()

        for name in ("yanghao_start", "yanghao_stop", "yanghao_wait", "yanghao_recover"):
            act = self._w(name)
            if act is not None:
                menu.addAction(act)
        menu.addSeparator()

        for name in ("import_file", "daochuwenben"):
            act = self._w(name)
            if act is not None:
                menu.addAction(act)
        menu.addSeparator()

        act_vpn = self._w("actionVPN")
        if act_vpn is not None:
            menu.addAction(act_vpn)
        if self.actionProxyConfig is not None:
            menu.addAction(self.actionProxyConfig)
        if self.actionProjectSystem is not None:
            menu.addAction(self.actionProjectSystem)
        if self.actionNewInstance is not None:
            menu.addAction(self.actionNewInstance)

        act_email = self._w("actionEmail")
        if act_email is not None:
            menu.addAction(act_email)

        menu.exec(table.viewport().mapToGlobal(pos))

    def _collect_config_from_ui(self):
        runtime = self.settings.get_section("runtime")
        try:
            max_limit = max(1, int(runtime.get("max_threads_limit") or 200))
        except (ValueError, TypeError):
            max_limit = 200

        self.config.thread_count = self._safe_int(
            self._w("lineEdit_register_thread"), 1, 1, max_limit
        )
        self.config.total_accounts = self._safe_int(
            self._w("lineEdit_register_num"), 1, 1
        )
        self.config.code_retry = self._safe_int(
            self._w("lineEdit_register_jiemanum"), 3, 0, 50
        )

        table_yh = self._w("tableWidget_yanghao")
        self.config.yanghao_total_accounts = table_yh.rowCount() if table_yh is not None else 0

        chk_pwd = self._w("checkBox_password")
        self.config.password_type = bool(chk_pwd.isChecked()) if chk_pwd is not None else True
        if not self.config.password_type:
            le_pwd = self._w("lineEdit_register_password")
            self.config.password = le_pwd.text().strip() if le_pwd is not None else ""

        if self.config.thread_count > self.config.total_accounts:
            self.config.thread_count = self.config.total_accounts

    def _safe_int(self, edit, default=0, min_val=None, max_val=None):
        if edit is None:
            return default
        text = edit.text().strip()
        if not text.isdigit():
            return default

        value = int(text)
        if min_val is not None:
            value = max(min_val, value)
        if max_val is not None:
            value = min(max_val, value)
        return value

    def _bind_worker(self, worker):
        worker.signals.row_update.connect(self.on_row_update)
        worker.signals.log.connect(self.on_log)
        worker.signals.error.connect(self.on_error)
        worker.signals.finished.connect(self.on_finished)
        worker.signals.save_data.connect(self.save_success_info)

    def on_row_update(self, account_index, data):
        table = self._w("tableWidget")
        if table is None:
            return

        if account_index not in self.row_map:
            row = self.next_row
            self.row_map[account_index] = row
            self.next_row += 1

            table.insertRow(row)
            table.setItem(row, 0, QTableWidgetItem(""))
            table.setItem(row, 1, QTableWidgetItem(""))
            table.setItem(row, 2, QTableWidgetItem("初始化"))

        row = self.row_map[account_index]
        if "username" in data:
            table.setItem(row, 0, QTableWidgetItem(data["username"]))
        if "password" in data:
            table.setItem(row, 1, QTableWidgetItem(data["password"]))

        display_text = data.get("msg") or data.get("status")
        if display_text:
            item = QTableWidgetItem(display_text)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            status = data.get("status", "")
            if status == "running":
                item.setForeground(self._status_color("running"))
            elif status == "success":
                item.setForeground(self._status_color("success"))
            elif "失败" in status or status == "fail":
                item.setForeground(self._status_color("fail"))

            table.setItem(row, 2, item)

    def on_log(self, msg):
        time_str = datetime.now().strftime("%H:%M:%S")
        self._append_log(f"[{time_str}]{msg}")

    def on_error(self, tid, msg):
        print(f"[T{tid}] ERROR: {msg}")

    def on_finished(self, tid):
        self._active_batch_workers.discard(tid)
        if not self._active_batch_workers:
            self.set_ui_locked(False)
            set_theme_status(self.ui, "done", "全部完成")

    def stop_all(self):
        for worker in list(self.workers.values()):
            worker.stop()
        self._active_batch_workers.clear()
        self.set_ui_locked(False)
        set_theme_status(self.ui, "stopped", "已停止")

    # ------------------ 停止任务（常规批量模式 / 循环挂机模式） ------------------
    def yanghao_stop(self, silent: bool = False):
        if self.controller:
            self.controller.stop()
            self.yanghao_task_version += 1
            stop_version = self.yanghao_task_version
            self.remaining_count = 0
            self.pool.clear()

            if self.yanghao_loop_thread is not None:
                thread = self.yanghao_loop_thread
                self.yanghao_loop_thread = None
                self._stopping_loop_threads.append(thread)
                thread.stop()
                if not silent:
                    self._append_log(">>> 正在停止循环挖矿线程，等待当前在途请求安全退出...")
                    set_theme_status(self.ui, "stopped", "已停止")
                    if not thread.isRunning():
                        self._on_yanghao_loop_finished(thread)
                return

            if not silent:
                self._append_log(">>> 正在撤回所有线程并清空队列...")
                set_theme_status(self.ui, "stopped", "已停止")
                QTimer.singleShot(
                    1500,
                    lambda v=stop_version: self.set_ui_locked(False)
                    if self.yanghao_task_version == v and not self.is_running()
                    else None,
                )

    def yanghao_wait(self):
        if self.controller:
            self._append_log(">>> [暂停] 拦截新任务派发...")
            self.controller.pause()
            set_theme_status(self.ui, "paused", "已暂停")

    def yanghao_recover(self):
        if self.controller:
            self._append_log(">>> [恢复] 正在重新开启派发逻辑...")
            self.controller.resume()
            status_text = (
                "循环挖矿中"
                if self.yanghao_loop_thread is not None and self.yanghao_loop_thread.isRunning()
                else "任务运行中"
            )
            set_theme_status(self.ui, "running", status_text)

    def on_yanghao_progress(self, row, info):
        text = info.get("msg", "")
        status = info.get("status", "")

        color = self._status_color(status if status in ("running", "success", "fail", "warning") else "default")
        self.ui_update_cache[row] = {"text": text, "color": color, "checked": None}

    def on_yanghao_finished(self, row):
        self.ui_update_cache[row] = {
            "text": "完成",
            "color": self._status_color("success"),
            "checked": Qt.CheckState.Checked,
        }
        self._handle_task_count_logic(row)

    def on_yanghao_error(self, row, msg):
        self.ui_update_cache[row] = {
            "text": f"错误: {msg}",
            "color": self._status_color("fail"),
            "checked": Qt.CheckState.Unchecked,
        }
        self._handle_task_count_logic(row, is_error=True, error_msg=msg)

    def _batch_refresh_yanghao_ui(self):
        if not self.ui_update_cache:
            return

        table = self._w("tableWidget_yanghao")
        if table is None:
            self.ui_update_cache.clear()
            return

        table.setUpdatesEnabled(False)
        self._suppress_table_item_changed = True
        try:
            for row in list(self.ui_update_cache.keys()):
                data = self.ui_update_cache.pop(row, None)
                if not data or row < 0 or row >= table.rowCount():
                    continue

                item = table.item(row, 4)
                if not item:
                    item = QTableWidgetItem()
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    table.setItem(row, 4, item)

                item.setText(data["text"])
                item.setForeground(data["color"])

                if data["checked"] is not None:
                    check_item = table.item(row, 0)
                    if check_item:
                        check_item.setCheckState(data["checked"])
        finally:
            self._suppress_table_item_changed = False
            table.setUpdatesEnabled(True)
        if hasattr(self.ui, "reapply_table_filter"):
            self.ui.reapply_table_filter()
        self._refresh_studio_stats()

    def _handle_task_count_logic(self, row, is_error=False, error_msg=""):
        is_final_trigger = False
        current_rem = 0
        should_clear = False

        try:
            auto_clear_every = int(
                self.settings.get("runtime", "auto_clear_log_every", 0) or 0
            )
        except (ValueError, TypeError):
            auto_clear_every = 0

        with QMutexLocker(self._count_lock):
            if self.remaining_count <= 0:
                return

            self.remaining_count -= 1
            self.flag_count += 1
            current_rem = self.remaining_count

            if current_rem == 0:
                is_final_trigger = True

            if auto_clear_every > 0 and self.flag_count >= auto_clear_every:
                self.flag_count = 0
                should_clear = True

        def update_log_safe():
            log_edit = self._w("logtextEdit")
            if should_clear and log_edit is not None:
                log_edit.clear()

            display_msg = f">>> 账号[行:{row + 1}] 处理完毕"
            if is_error:
                display_msg += f" | 异常: {error_msg}"

            self._append_log(f"{display_msg}，剩余任务: {current_rem}")

            if is_final_trigger:
                self.set_ui_locked(False)
                self._batch_refresh_yanghao_ui()
                self._append_log(
                    f"\n{'=' * 30}\n🏆 [通知] 所有任务执行完毕，配置已解锁！\n{'=' * 30}"
                )
                if getattr(self.controller, "_running", False):
                    set_theme_status(self.ui, "done", "全部完成")

        app_inst = QApplication.instance()
        if app_inst is not None and QThread.currentThread() == app_inst.thread():
            update_log_safe()
        else:
            QTimer.singleShot(0, update_log_safe)

    def on_yanghao_log(self, message):
        time_str = datetime.now().strftime("%H:%M:%S")
        self._append_log(f"[{time_str}] {message}")

    def on_yanghao_invite_code(self, msg):
        if not msg:
            return
        le_inv = self._w("lineEdit_invatecode")
        if le_inv is not None:
            le_inv.setText(str(msg))
        if self.yanghao_config is not None:
            self.yanghao_config.referralCode = str(msg)
        self._append_log(f">>> 邀请码已更新为: {msg}")

    def get_yanghao_table_data(self):
        table = self._w("tableWidget_yanghao")
        if table is None:
            return []
        accounts = []

        for row in range(table.rowCount()):
            col1 = table.item(row, 1)
            col2 = table.item(row, 2)
            col3 = table.item(row, 3)

            v1 = col1.text().strip() if col1 else ""
            v2 = col2.text().strip() if col2 else ""
            v3 = col3.text().strip() if col3 else ""

            if not (v1 or v2 or v3):
                continue

            accounts.append({
                "row": row,
                "info_1": v1,
                "info_2": v2,
                "info_3": v3,
            })
        return accounts

    def _append_output_line(self, info_list, file_name):
        with QMutexLocker(self.file_lock):
            try:
                target_dir = Path(self.folder_path)
                target_dir.mkdir(parents=True, exist_ok=True)
                clean_name = sanitize_filename(file_name, "result")
                out_name = time.strftime(f"%Y-%m-%d_{clean_name}.txt")
                file_path = target_dir / out_name
                line = "----".join(map(str, info_list)) + "\n"

                locked_append_text(str(file_path), line)
            except Exception as e:
                print(f"文件保存出错: {e}")

    def save_success_info(self, info_list, file_name):
        self._append_output_line(info_list, file_name)

    def yanghao_save_success_info(self, info_list, file_name):
        self._append_output_line(info_list, file_name)

    def set_ui_locked(self, locked=True):
        state = not locked
        for name in (
            "lineEdit_invatecode",
            "lineEdit_register_thread",
            "comboBox_workerType",
            "combo_project_switcher",
            "pushButton_start",
            "yanghao_start",
            "btn_yanghao_start",
            "import_file",
            "btn_import_file",
            "btn_empty_import",
            "actionVPN",
            "btn_open_vpn",
            "btn_open_proxy",
            "btn_open_system",
            "btn_proxy_dialog_inline",
            "btn_system_dialog_inline",
            "radioButton_noproxy",
            "radioButton_Virtual_proxy",
            "radioButton_proxy",
            "lineEdit_proxy",
        ):
            w = self._w(name)
            if w is not None:
                w.setEnabled(state)
        for w in self._extra_field_widgets.values():
            w.setEnabled(state)
        if self.actionProxyConfig is not None:
            self.actionProxyConfig.setEnabled(state)
        if self.actionProjectSystem is not None:
            self.actionProjectSystem.setEnabled(state)

    def on_handle_crash_report(self, row, full_stack):
        try:
            now_str = time.strftime("%Y-%m-%d %H:%M:%S")
            date_str = time.strftime("%Y-%m-%d")
            log_dir = Path(self.folder_path)
            with QMutexLocker(self.file_lock):
                log_dir.mkdir(parents=True, exist_ok=True)
                file_path = log_dir / f"{date_str}_崩溃堆栈.txt"
                block = (
                    f"\n{'=' * 50}\n"
                    f"发生时间: {now_str}\n"
                    f"账号行号: {row + 1}\n"
                    f"详细堆栈:\n{full_stack}\n"
                    f"{'=' * 50}\n"
                )
                locked_append_text(str(file_path), block)
        except Exception as e:
            print(f"❌ 严重错误：主线程写入崩溃日志失败: {str(e)}")

        self.ui_update_cache[row] = {
            "text": "脚本崩溃 (见日志)",
            "color": self._status_color("fail"),
            "checked": Qt.CheckState.Unchecked,
        }
        self._handle_task_count_logic(row, is_error=True, error_msg="脚本崩溃")

    def handle_login(self):
        cb = self._w("comboBox_Platform")
        le_det = self._w("lineEdit_jiema_detail")
        if cb is not None and cb.currentIndex() != 4 and le_det is not None:
            le_det.setText("登录成功")
            self.set_jiema_ui_locked(True)

    def handle_logout(self):
        le_det = self._w("lineEdit_jiema_detail")
        if le_det is not None:
            le_det.clear()
            le_det.setText("")
        self.set_jiema_ui_locked(False)

    def set_jiema_ui_locked(self, is_locked):
        state = not is_locked
        for name in (
            "lineEdit_jiema_account",
            "lineEdit_jiema_detail",
            "lineEdit_jiema_password",
            "comboBox_Platform",
            "pushButton_login",
        ):
            w = self._w(name)
            if w is not None:
                w.setEnabled(state)
        btn_logout = self._w("pushButton_logout")
        if btn_logout is not None:
            btn_logout.setEnabled(is_locked)

    def is_running(self) -> bool:
        if self._active_batch_workers:
            return True
        if any(w.isRunning() for w in self.workers.values()):
            return True
        if self.yanghao_loop_thread is not None and self.yanghao_loop_thread.isRunning():
            return True
        if any(t.isRunning() for t in self._stopping_loop_threads):
            return True
        if self.remaining_count > 0 or self.pool.activeThreadCount() > 0:
            return True
        return False

    def cleanup(self):
        """Persist state, stop workers/timers, and disconnect global signal slots."""
        self.save_ui_state()

        if hasattr(self, "ui_refresh_timer") and self.ui_refresh_timer is not None:
            try:
                self.ui_refresh_timer.stop()
            except Exception:
                pass

        for worker in list(self.workers.values()):
            try:
                worker.stop()
                worker.wait(1000)
            except Exception:
                pass
        self.workers.clear()
        self._active_batch_workers.clear()

        self.yanghao_stop(silent=True)
        for loop_thread in list(self._stopping_loop_threads):
            try:
                loop_thread.stop()
                loop_thread.wait(2000)
            except Exception:
                pass
        self._stopping_loop_threads.clear()
        try:
            self.pool.waitForDone(1500)
        except Exception:
            pass

        for sig, slot in self._connected_signals:
            try:
                sig.disconnect(slot)
            except Exception:
                pass
        self._connected_signals.clear()
