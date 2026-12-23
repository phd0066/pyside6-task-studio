# -*- coding: utf-8 -*-
import os
from types import SimpleNamespace

from PySide6.QtCore import QEvent, QObject, QPointF, QThread, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.app_settings import app_settings
from core.network import (
    build_tunnel_proxy,
    mask_proxy_url,
    probe_exit_ip,
    proxy_manager,
    vpn_manager,
)


def _configure_form(form: QFormLayout, spacing: int = 10) -> QFormLayout:
    """Force macOS QFormLayout fields to stretch horizontally instead of hugging sizeHint."""
    form.setSpacing(spacing)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.DontWrapRows)
    form.setFormAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
    form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return form


def _expand_field(widget: QWidget):
    sp = widget.sizePolicy()
    sp.setHorizontalPolicy(QSizePolicy.Policy.Expanding)
    widget.setSizePolicy(sp)
    return widget


_DIALOG_EXTRA_QSS = """
QSpinBox {
    background-color: rgba(255, 255, 255, 0.90);
    color: #1e293b;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 4px 22px 4px 8px;
}
QSpinBox:hover {
    border: 1px solid #60a5fa;
    background-color: #ffffff;
}
QSpinBox:focus {
    border: 1.5px solid #38bdf8;
    background-color: #ffffff;
}
QSpinBox:disabled {
    background-color: #f1f5f9;
    color: #94a3b8;
    border: 1px solid #e2e8f0;
}
QSpinBox::up-button, QSpinBox::down-button {
    subcontrol-origin: border;
    width: 18px;
    border-left: 1px solid #e2e8f0;
    background: #f8fafc;
}
QSpinBox::up-button {
    subcontrol-position: top right;
    border-top-right-radius: 7px;
    border-bottom: 1px solid #e2e8f0;
}
QSpinBox::down-button {
    subcontrol-position: bottom right;
    border-bottom-right-radius: 7px;
}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {
    background: #e0f2fe;
}
QComboBox::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
}
"""

_DIALOG_DARK_QSS = """
QDialog {
    background-color: #0D1320;
    color: #F1F5F9;
}
QGroupBox {
    background-color: #111827;
    border: 1px solid #1E293B;
    border-radius: 10px;
    margin-top: 14px;
    padding: 14px 12px 12px 12px;
    color: #E2E8F0;
    font-weight: 700;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    top: 2px;
    padding: 2px 8px;
    color: #38BDF8;
    background-color: #131E33;
    border: 1px solid #263449;
    border-radius: 6px;
}
QLabel, QCheckBox {
    color: #CBD5E1;
}
QLineEdit, QSpinBox, QComboBox {
    background-color: #0B111E;
    color: #F1F5F9;
    border: 1px solid #263449;
    border-radius: 8px;
    padding: 5px 10px;
    min-height: 20px;
}
QSpinBox {
    padding: 4px 22px 4px 8px;
}
QComboBox {
    combobox-popup: 0;
    padding: 5px 30px 5px 10px;
}
QLineEdit:hover, QSpinBox:hover, QComboBox:hover {
    border-color: #3B82F6;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border: 1.5px solid #38BDF8;
}
QSpinBox::up-button, QSpinBox::down-button {
    subcontrol-origin: border;
    width: 18px;
    border-left: 1px solid #1E293B;
    background: #131C2E;
}
QSpinBox::up-button {
    subcontrol-position: top right;
    border-top-right-radius: 7px;
    border-bottom: 1px solid #1E293B;
}
QSpinBox::down-button {
    subcontrol-position: bottom right;
    border-bottom-right-radius: 7px;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 26px;
    border: none;
}
QComboBox::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
}
QComboBox QAbstractItemView {
    background-color: #111827;
    border: 1px solid #2B3B55;
    border-radius: 8px;
    color: #E2E8F0;
    padding: 4px;
}
QComboBox QAbstractItemView::item:selected, QComboBox QAbstractItemView::item:hover {
    background-color: #1E3A5F;
    color: #38BDF8;
}
QPushButton {
    background-color: #162033;
    color: #E2E8F0;
    border: 1px solid #2B3B55;
    border-radius: 8px;
    padding: 6px 14px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #1E2C45;
    border-color: #38BDF8;
    color: #FFFFFF;
}
QCheckBox::indicator {
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1.5px solid #475569;
    background-color: #0B111E;
}
QCheckBox::indicator:checked {
    border: 1.5px solid #38BDF8;
    background-color: #0284C7;
}
"""


def _wrap_in_scroll(content_widget: QWidget) -> QScrollArea:
    """Wrap dialog body content in a frameless vertical scroll area."""
    content_widget.setObjectName("_dlg_scroll_body")
    content_widget.setAutoFillBackground(False)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.viewport().setAutoFillBackground(False)
    scroll.setStyleSheet(
        "QScrollArea { background: transparent; border: none; }"
        "QWidget#_dlg_scroll_body { background: transparent; }"
    )
    scroll.setWidget(content_widget)
    return scroll


class _SpinBoxArrowOverlay(QWidget):
    """Draw crisp up/down chevrons over QSpinBox buttons styled via Qt stylesheets."""

    def __init__(self, spin: QSpinBox):
        super().__init__(spin)
        self._spin = spin
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setGeometry(spin.rect())
        self.raise_()
        spin.installEventFilter(self)

    def eventFilter(self, obj, event):
        if obj is self._spin and event.type() == QEvent.Type.Resize:
            self.setGeometry(self._spin.rect())
        return super().eventFilter(obj, event)

    def paintEvent(self, _event):
        w, h = float(self.width()), float(self.height())
        if w <= 22 or h <= 14:
            return
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            col = QColor("#64748b") if self._spin.isEnabled() else QColor("#94a3b8")
            pen = QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            cx = w - 9.5
            up_y = h * 0.28
            dn_y = h * 0.72
            painter.drawPolyline([QPointF(cx - 3.0, up_y + 1.8), QPointF(cx, up_y - 1.5), QPointF(cx + 3.0, up_y + 1.8)])
            painter.drawPolyline([QPointF(cx - 3.0, dn_y - 1.8), QPointF(cx, dn_y + 1.5), QPointF(cx + 3.0, dn_y - 1.8)])
        finally:
            painter.end()


def _fit_dialog_to_screen(dialog: QDialog, scroll_area: QScrollArea | None = None):
    """Resize and center dialog based on polished content size and screen availableGeometry."""
    dialog.ensurePolished()
    for w in dialog.findChildren(QWidget):
        w.ensurePolished()

    layout = dialog.layout()
    if layout is not None:
        layout.invalidate()
        layout.activate()

    dlg_hint = dialog.sizeHint()
    desired_h = dlg_hint.height()
    if scroll_area is not None and scroll_area.widget() is not None:
        body = scroll_area.widget()
        if body.layout() is not None:
            body.layout().invalidate()
            body.layout().activate()
        body_h = body.sizeHint().height()
        chrome_h = max(0, dlg_hint.height() - scroll_area.sizeHint().height())
        desired_h = chrome_h + body_h + 16

    parent_w = dialog.parentWidget()
    screen = None
    if parent_w is not None and parent_w.windowHandle() is not None:
        screen = parent_w.windowHandle().screen()
    if screen is None and parent_w is not None:
        screen = parent_w.screen()
    if screen is None:
        screen = QApplication.primaryScreen()

    if screen is not None:
        avail = screen.availableGeometry()
        max_w = max(520, avail.width() - 48)
        max_h = max(420, avail.height() - 64)
        target_w = min(max(dialog.minimumWidth(), dlg_hint.width()), max_w)
        target_h = min(max(dialog.minimumHeight(), desired_h), max_h)
        dialog.resize(target_w, target_h)
        x = avail.x() + (avail.width() - target_w) // 2
        y = avail.y() + max(12, (avail.height() - target_h) // 2)
        dialog.move(x, y)
    else:
        dialog.resize(max(dialog.minimumWidth(), dlg_hint.width()), desired_h)


class _DialogAutoFitFilter(QObject):
    """Recompute dialog size once on first show after ancestor stylesheets finish polishing."""

    def __init__(self, dialog: QDialog, scroll_area: QScrollArea | None = None):
        super().__init__(dialog)
        self._dialog = dialog
        self._scroll_area = scroll_area
        self._done = False

    def eventFilter(self, obj, event):
        if not getattr(self, "_done", True) and obj is self._dialog and event.type() == QEvent.Type.Show:
            self._done = True
            _fit_dialog_to_screen(self._dialog, self._scroll_area)
        return super().eventFilter(obj, event)


def _is_dark_parent(dialog: QDialog) -> bool:
    p = dialog.parentWidget()
    while p is not None:
        if getattr(p, "_is_studio_dark", False):
            return True
        p = p.parentWidget()
    return False


def _polish_dialog(dialog: QDialog, scroll_area: QScrollArea | None = None):
    """Apply Aurora or Obsidian Dark styling, vector arrows, natural sizing, and screen-safe clamping."""
    is_dark = _is_dark_parent(dialog)
    dialog.setStyleSheet(_DIALOG_DARK_QSS if is_dark else _DIALOG_EXTRA_QSS)
    if is_dark:
        for attr, color in (
            ("lbl_test_result", "#94A3B8"),
            ("lbl_tun_preview", "#38BDF8"),
            ("lbl_pool_count", "#94A3B8"),
        ):
            w = getattr(dialog, attr, None)
            if w is not None:
                w.setStyleSheet(f"color: {color}; font-size: 12px; padding: 2px;")
    refs = getattr(dialog, "_ui_fx_refs", None)
    if not isinstance(refs, list):
        refs = []
        dialog._ui_fx_refs = refs
    if is_dark:
        try:
            from gui.studio_ui import _StudioComboArrowOverlay

            for cb in dialog.findChildren(QComboBox):
                refs.append(_StudioComboArrowOverlay(cb))
        except Exception:
            pass
    else:
        try:
            from gui.ui_effects import ComboArrowOverlay

            for cb in dialog.findChildren(QComboBox):
                refs.append(ComboArrowOverlay(cb))
        except Exception:
            pass

    for sb in dialog.findChildren(QSpinBox):
        refs.append(_SpinBoxArrowOverlay(sb))

    fit_filter = _DialogAutoFitFilter(dialog, scroll_area)
    dialog.installEventFilter(fit_filter)
    refs.append(fit_filter)
    _fit_dialog_to_screen(dialog, scroll_area)


class _AsyncTestThread(QThread):
    """Generic one-shot background thread for non-blocking network tests in dialogs."""

    completed = Signal(bool, str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self._fn = fn

    def run(self):
        try:
            ok, msg = self._fn()
            self.completed.emit(bool(ok), str(msg))
        except Exception as e:
            self.completed.emit(False, f"测试异常: {e}")


class VPNConfigDialog(QDialog):
    """VPN / 本地代理配置对话框（支持直连/TUN、本地/局域网、认证、协议与连通性测试）"""

    def __init__(self, current_cfg: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("VPN / 本地代理配置")
        self.setMinimumWidth(520)
        self._test_thread: _AsyncTestThread | None = None
        self._init_ui(current_cfg or {})

    def _init_ui(self, cfg: dict):
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        box = QGroupBox("代理挂载方式")
        form = _configure_form(QFormLayout(box), spacing=8)

        self.combo_mode = _expand_field(QComboBox())
        self.combo_mode.addItem("直连 / 系统 TUN 网卡（不走本地端口）", "direct")
        self.combo_mode.addItem("本地 / 局域网代理（HTTP / SOCKS5）", "local_proxy")
        mode_val = str(cfg.get("mode") or "direct").strip().lower()
        self.combo_mode.setCurrentIndex(1 if mode_val == "local_proxy" else 0)
        form.addRow("运行模式:", self.combo_mode)

        self.combo_protocol = _expand_field(QComboBox())
        for proto in ("socks5", "socks5h", "http", "https"):
            self.combo_protocol.addItem(proto, proto)
        proto_val = str(cfg.get("protocol") or "socks5").strip().lower()
        idx_proto = self.combo_protocol.findData(proto_val)
        self.combo_protocol.setCurrentIndex(idx_proto if idx_proto >= 0 else 0)
        form.addRow("代理协议:", self.combo_protocol)

        self.edit_host = _expand_field(QLineEdit(str(cfg.get("host") or "127.0.0.1")))
        self.edit_host.setPlaceholderText("例如 127.0.0.1 或局域网设备 IP")
        form.addRow("主机地址:", self.edit_host)

        self.spin_port = _expand_field(QSpinBox())
        self.spin_port.setRange(0, 65535)
        try:
            self.spin_port.setValue(int(cfg.get("port") or 7890))
        except (ValueError, TypeError):
            self.spin_port.setValue(7890)
        form.addRow("端口号:", self.spin_port)

        self.edit_username = _expand_field(QLineEdit(str(cfg.get("username") or "")))
        self.edit_username.setPlaceholderText("无认证可留空")
        form.addRow("用户名:", self.edit_username)

        pwd_row = QHBoxLayout()
        self.edit_password = _expand_field(QLineEdit(str(cfg.get("password") or "")))
        self.edit_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit_password.setPlaceholderText("无认证可留空")
        self.btn_toggle_pwd = QPushButton("显示")
        self.btn_toggle_pwd.setCheckable(True)
        self.btn_toggle_pwd.setFixedWidth(64)
        self.btn_toggle_pwd.toggled.connect(self._on_toggle_password)
        pwd_row.addWidget(self.edit_password, 1)
        pwd_row.addWidget(self.btn_toggle_pwd)
        form.addRow("密码:", pwd_row)

        self.chk_rdns = QCheckBox("启用远程 DNS 解析 (rdns，防止 DNS 泄漏)")
        self.chk_rdns.setChecked(bool(cfg.get("rdns", True)))
        form.addRow("", self.chk_rdns)

        self.chk_patch_socket = QCheckBox("全局劫持 socket.socket（仅底层原生 Socket/WS 脚本需要）")
        self.chk_patch_socket.setChecked(bool(cfg.get("patch_socket", False)))
        form.addRow("", self.chk_patch_socket)

        self.chk_auto_apply = QCheckBox("软件启动时自动应用此 VPN 配置")
        self.chk_auto_apply.setChecked(bool(cfg.get("auto_apply_on_start", False)))
        form.addRow("", self.chk_auto_apply)

        root.addWidget(box)

        # 连通性测试区
        test_row = QHBoxLayout()
        self.btn_test = QPushButton("测试连通性")
        self.btn_test.clicked.connect(self._on_test_clicked)
        self.lbl_test_result = QLabel("未测试")
        self.lbl_test_result.setWordWrap(True)
        self.lbl_test_result.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.MinimumExpanding
        )
        self.lbl_test_result.setStyleSheet("color: #475569; padding: 2px;")
        test_row.addWidget(self.btn_test)
        test_row.addWidget(self.lbl_test_result, 1)
        root.addLayout(test_row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("保存并应用")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self.combo_mode.currentIndexChanged.connect(self._sync_mode_enabled)
        self._sync_mode_enabled()
        _polish_dialog(self)

    def _on_toggle_password(self, checked: bool):
        self.edit_password.setEchoMode(
            QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
        )
        self.btn_toggle_pwd.setText("隐藏" if checked else "显示")

    def _sync_mode_enabled(self):
        is_local = self.combo_mode.currentData() == "local_proxy"
        for w in (
            self.combo_protocol,
            self.edit_host,
            self.spin_port,
            self.edit_username,
            self.edit_password,
            self.btn_toggle_pwd,
            self.chk_rdns,
            self.chk_patch_socket,
        ):
            w.setEnabled(is_local)

    def get_config(self) -> dict:
        return {
            "mode": self.combo_mode.currentData(),
            "protocol": self.combo_protocol.currentData(),
            "host": self.edit_host.text().strip() or "127.0.0.1",
            "port": int(self.spin_port.value()),
            "username": self.edit_username.text().strip(),
            "password": self.edit_password.text(),
            "rdns": bool(self.chk_rdns.isChecked()),
            "patch_socket": bool(self.chk_patch_socket.isChecked()),
            "auto_apply_on_start": bool(self.chk_auto_apply.isChecked()),
        }

    def _on_test_clicked(self):
        if self._test_thread and self._test_thread.isRunning():
            return
        draft = self.get_config()
        self.btn_test.setEnabled(False)
        self.lbl_test_result.setStyleSheet("color: #0284c7;")
        self.lbl_test_result.setText("正在探测连通性与出口 IP...")

        def _run():
            return vpn_manager.test_connection(draft, timeout=6.0)

        self._test_thread = _AsyncTestThread(_run, self)
        self._test_thread.completed.connect(self._on_test_finished)
        self._test_thread.start()

    def _on_test_finished(self, ok: bool, msg: str):
        self.btn_test.setEnabled(True)
        color = "#15803d" if ok else "#dc2626"
        self.lbl_test_result.setStyleSheet(f"color: {color};")
        self.lbl_test_result.setText(msg)

    def _on_accept(self):
        cfg = self.get_config()
        if cfg["mode"] == "local_proxy":
            if not cfg["host"]:
                QMessageBox.warning(self, "配置错误", "本地/局域网代理模式下主机地址不能为空。")
                return
            if cfg["port"] <= 0:
                QMessageBox.warning(self, "配置错误", "本地/局域网代理模式下端口必须大于 0。")
                return
        self.accept()

    def closeEvent(self, event):
        if self._test_thread and self._test_thread.isRunning():
            self._test_thread.wait(500)
        super().closeEvent(event)


class ProxyConfigDialog(QDialog):
    """动态代理与 IP 池配置对话框（隧道 / API / 本地池 / 固定单代理）"""

    _PROVIDERS = [
        ("tunnel", "动态隧道网关 (Tunnel)"),
        ("api", "API 提取动态 IP"),
        ("pool", "本地代理池文件 (.txt)"),
        ("direct_proxy", "固定单代理地址"),
    ]

    def __init__(self, current_cfg: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("动态代理 / IP 池配置")
        self.setMinimumWidth(680)
        self._test_thread: _AsyncTestThread | None = None
        self._init_ui(current_cfg or {})

    def _init_ui(self, cfg: dict):
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        top_row = _configure_form(QFormLayout(), spacing=8)
        self.combo_provider = _expand_field(QComboBox())
        for key, label in self._PROVIDERS:
            self.combo_provider.addItem(label, key)
        curr_provider = str(cfg.get("dynamic_provider") or "tunnel").strip().lower()
        p_idx = self.combo_provider.findData(curr_provider)
        self.combo_provider.setCurrentIndex(p_idx if p_idx >= 0 else 0)
        top_row.addRow("动态代理方式:", self.combo_provider)
        root.addLayout(top_row)

        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 2, 0)
        body_layout.setSpacing(8)

        self.stack = QStackedWidget()
        body_layout.addWidget(self.stack)

        # ---- Page 0: Tunnel ----
        tunnel = cfg.get("tunnel") if isinstance(cfg.get("tunnel"), dict) else {}
        page_tunnel = QGroupBox("隧道网关参数")
        f_tun = _configure_form(QFormLayout(page_tunnel), spacing=7)

        gw_row = QHBoxLayout()
        gw_row.setSpacing(6)
        self.combo_tun_scheme = QComboBox()
        self.combo_tun_scheme.setFixedWidth(104)
        for sc in ("http", "https", "socks5", "socks5h"):
            self.combo_tun_scheme.addItem(sc, sc)
        s_idx = self.combo_tun_scheme.findData(str(tunnel.get("scheme") or "http").lower())
        self.combo_tun_scheme.setCurrentIndex(s_idx if s_idx >= 0 else 0)
        self.edit_tun_gateway = _expand_field(QLineEdit(str(tunnel.get("gateway") or "")))
        self.edit_tun_gateway.setPlaceholderText("例如 gw.provider.com 或 网关 IP")
        self.spin_tun_port = QSpinBox()
        self.spin_tun_port.setRange(0, 65535)
        self.spin_tun_port.setFixedWidth(100)
        try:
            self.spin_tun_port.setValue(int(tunnel.get("port") or 0))
        except (ValueError, TypeError):
            self.spin_tun_port.setValue(0)
        gw_row.addWidget(self.combo_tun_scheme)
        gw_row.addWidget(self.edit_tun_gateway, 1)
        gw_row.addWidget(QLabel("端口:"))
        gw_row.addWidget(self.spin_tun_port)
        f_tun.addRow("网关连接:", gw_row)

        ch_row = QHBoxLayout()
        ch_row.setSpacing(6)
        self.edit_tun_channel = _expand_field(QLineEdit(str(tunnel.get("channel") or "")))
        self.edit_tun_channel.setPlaceholderText("通道/账号")
        self.edit_tun_ptype = _expand_field(QLineEdit(str(tunnel.get("proxy_type") or "residential_lite")))
        self.edit_tun_ptype.setPlaceholderText("如 residential_lite")
        ch_row.addWidget(self.edit_tun_channel, 1)
        ch_row.addWidget(QLabel("线路:"))
        ch_row.addWidget(self.edit_tun_ptype, 1)
        f_tun.addRow("通道与线路:", ch_row)

        tun_pwd_row = QHBoxLayout()
        tun_pwd_row.setSpacing(6)
        self.edit_tun_password = _expand_field(QLineEdit(str(tunnel.get("password") or "")))
        self.edit_tun_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.btn_toggle_tun_pwd = QPushButton("显示")
        self.btn_toggle_tun_pwd.setCheckable(True)
        self.btn_toggle_tun_pwd.setFixedWidth(64)
        self.btn_toggle_tun_pwd.toggled.connect(self._on_toggle_tun_pwd)
        tun_pwd_row.addWidget(self.edit_tun_password, 1)
        tun_pwd_row.addWidget(self.btn_toggle_tun_pwd)
        f_tun.addRow("隧道密码:", tun_pwd_row)

        ttl_row = QHBoxLayout()
        ttl_row.setSpacing(6)
        self.spin_tun_sticky = QSpinBox()
        self.spin_tun_sticky.setRange(0, 1440)
        self.spin_tun_sticky.setFixedWidth(92)
        try:
            self.spin_tun_sticky.setValue(int(tunnel.get("sticky_minutes") or 10))
        except (ValueError, TypeError):
            self.spin_tun_sticky.setValue(10)
        self.spin_tun_ttl = QSpinBox()
        self.spin_tun_ttl.setRange(30, 86400)
        self.spin_tun_ttl.setFixedWidth(104)
        try:
            self.spin_tun_ttl.setValue(max(30, int(tunnel.get("ttl_seconds") or 510)))
        except (ValueError, TypeError):
            self.spin_tun_ttl.setValue(510)
        ttl_row.addWidget(QLabel("粘性(分):"))
        ttl_row.addWidget(self.spin_tun_sticky)
        ttl_row.addSpacing(12)
        ttl_row.addWidget(QLabel("轮换(秒):"))
        ttl_row.addWidget(self.spin_tun_ttl)
        ttl_row.addStretch(1)
        f_tun.addRow("粘性与轮换:", ttl_row)

        countries = tunnel.get("countries") or ["GB", "DE", "FR", "NL", "JP", "SG", "AU", "CA"]
        if isinstance(countries, list):
            countries_text = ", ".join(str(c).strip() for c in countries if str(c).strip())
        else:
            countries_text = str(countries)
        self.edit_tun_countries = _expand_field(QLineEdit(countries_text))
        self.edit_tun_countries.setPlaceholderText("逗号分隔国家码，如 GB, DE, FR, JP, SG")
        self.edit_tun_countries.setCursorPosition(0)
        f_tun.addRow("出口国家池:", self.edit_tun_countries)

        self.edit_tun_template = _expand_field(
            QLineEdit(
                str(
                    tunnel.get("username_template")
                    or "{channel}-{proxy_type}-country_{country}-r_{sticky}m-s_{session}"
                )
            )
        )
        self.edit_tun_template.setToolTip(
            "可用占位符: {channel}, {proxy_type}, {country}, {sticky}, {session}, {seed}"
        )
        self.edit_tun_template.setCursorPosition(0)
        f_tun.addRow("用户名模板:", self.edit_tun_template)

        self.lbl_tun_preview = QLabel("")
        self.lbl_tun_preview.setWordWrap(True)
        self.lbl_tun_preview.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.lbl_tun_preview.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.MinimumExpanding
        )
        self.lbl_tun_preview.setMinimumHeight(34)
        self.lbl_tun_preview.setStyleSheet("color: #0369a1; font-size: 12px; padding: 3px 2px;")
        f_tun.addRow("生成预览 (脱敏):", self.lbl_tun_preview)

        self.stack.addWidget(page_tunnel)

        # ---- Page 1: API ----
        page_api = QGroupBox("API 提取动态代理设置")
        f_api = _configure_form(QFormLayout(page_api), spacing=8)

        self.edit_api_url = _expand_field(QLineEdit(str(cfg.get("api_url") or "")))
        self.edit_api_url.setPlaceholderText("http(s)://... 返回 ip:port 或 JSON")
        self.edit_api_url.setCursorPosition(0)
        f_api.addRow("默认提取 API:", self.edit_api_url)

        self.combo_api_scheme = _expand_field(QComboBox())
        for sc in ("http", "https", "socks5", "socks5h"):
            self.combo_api_scheme.addItem(sc, sc)
        as_idx = self.combo_api_scheme.findData(str(cfg.get("api_scheme") or "http").lower())
        self.combo_api_scheme.setCurrentIndex(as_idx if as_idx >= 0 else 0)
        f_api.addRow("返回代理协议:", self.combo_api_scheme)

        self.chk_api_use_vpn = QCheckBox("提取 API 请求时通过当前本地 VPN 中转")
        self.chk_api_use_vpn.setChecked(bool(cfg.get("api_use_vpn", False)))
        f_api.addRow("", self.chk_api_use_vpn)

        self.stack.addWidget(page_api)

        # ---- Page 2: Pool ----
        page_pool = QGroupBox("本地代理池文件 (.txt)")
        f_pool = _configure_form(QFormLayout(page_pool), spacing=8)

        pool_row = QHBoxLayout()
        self.edit_pool_file = _expand_field(QLineEdit(str(cfg.get("pool_file") or "")))
        self.edit_pool_file.setPlaceholderText("每行一条: ip:port 或 user:pass@ip:port 或完整 URL")
        self.edit_pool_file.setCursorPosition(0)
        btn_browse_pool = QPushButton("浏览...")
        btn_browse_pool.clicked.connect(self._on_browse_pool)
        pool_row.addWidget(self.edit_pool_file, 1)
        pool_row.addWidget(btn_browse_pool)
        f_pool.addRow("代理池文件:", pool_row)

        self.combo_pool_strategy = _expand_field(QComboBox())
        self.combo_pool_strategy.addItem("顺序轮询 (round_robin)", "round_robin")
        self.combo_pool_strategy.addItem("随机抽取 (random)", "random")
        st_idx = self.combo_pool_strategy.findData(
            str(cfg.get("pool_strategy") or "round_robin").lower()
        )
        self.combo_pool_strategy.setCurrentIndex(st_idx if st_idx >= 0 else 0)
        f_pool.addRow("调度策略:", self.combo_pool_strategy)

        self.lbl_pool_count = QLabel("")
        self.lbl_pool_count.setStyleSheet("color: #475569;")
        f_pool.addRow("当前可用数量:", self.lbl_pool_count)

        self.stack.addWidget(page_pool)

        # ---- Page 3: Direct Proxy ----
        page_direct = QGroupBox("固定单代理设置")
        f_dir = _configure_form(QFormLayout(page_direct), spacing=8)

        self.edit_direct_proxy = _expand_field(QLineEdit(str(cfg.get("direct_proxy") or "")))
        self.edit_direct_proxy.setPlaceholderText("http://user:pass@host:port 或 socks5://host:port")
        self.edit_direct_proxy.setCursorPosition(0)
        f_dir.addRow("固定代理地址:", self.edit_direct_proxy)

        self.stack.addWidget(page_direct)

        # ---- Shared IP Probe Section ----
        probe_box = QGroupBox("出口 IP 探测")
        f_probe = _configure_form(QFormLayout(probe_box), spacing=6)
        self.chk_probe_ip = QCheckBox("装配动态代理后自动探测真实出口 IP")
        self.chk_probe_ip.setChecked(bool(cfg.get("probe_exit_ip", True)))
        f_probe.addRow("", self.chk_probe_ip)

        urls = cfg.get("ip_check_urls") or [
            "https://api.ipify.org?format=json",
            "https://ifconfig.me/ip",
        ]
        self.edit_ip_urls = _expand_field(
            QLineEdit(", ".join(str(u).strip() for u in urls if str(u).strip()))
        )
        self.edit_ip_urls.setPlaceholderText("逗号分隔探测 URL")
        self.edit_ip_urls.setCursorPosition(0)
        f_probe.addRow("IP 探测地址:", self.edit_ip_urls)
        body_layout.addWidget(probe_box)

        scroll = _wrap_in_scroll(body)
        root.addWidget(scroll, 1)

        # ---- Fixed Footer: Test Button + Dialog Actions ----
        test_row = QHBoxLayout()
        self.btn_test = QPushButton("测试获取代理")
        self.btn_test.clicked.connect(self._on_test_clicked)
        self.lbl_test_result = QLabel("未测试")
        self.lbl_test_result.setWordWrap(True)
        self.lbl_test_result.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.MinimumExpanding
        )
        self.lbl_test_result.setStyleSheet("color: #475569; padding: 2px;")
        test_row.addWidget(self.btn_test)
        test_row.addWidget(self.lbl_test_result, 1)
        root.addLayout(test_row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("保存设置")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        # Signals
        self.combo_provider.currentIndexChanged.connect(self._on_provider_changed)
        for w in (
            self.combo_tun_scheme,
            self.edit_tun_gateway,
            self.edit_tun_channel,
            self.edit_tun_password,
            self.edit_tun_ptype,
            self.edit_tun_countries,
            self.edit_tun_template,
        ):
            if isinstance(w, QComboBox):
                w.currentIndexChanged.connect(self._refresh_tunnel_preview)
            else:
                w.textChanged.connect(self._refresh_tunnel_preview)
        self.spin_tun_port.valueChanged.connect(self._refresh_tunnel_preview)
        self.spin_tun_sticky.valueChanged.connect(self._refresh_tunnel_preview)
        self.edit_pool_file.textChanged.connect(self._refresh_pool_count)

        self._on_provider_changed()
        self._refresh_tunnel_preview()
        self._refresh_pool_count()
        _polish_dialog(self, scroll_area=scroll)

    def _on_toggle_tun_pwd(self, checked: bool):
        self.edit_tun_password.setEchoMode(
            QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
        )
        self.btn_toggle_tun_pwd.setText("隐藏" if checked else "显示")

    def _on_provider_changed(self):
        self.stack.setCurrentIndex(max(0, self.combo_provider.currentIndex()))

    def _on_browse_pool(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择代理池文本文件",
            self.edit_pool_file.text().strip() or os.path.expanduser("~"),
            "Text Files (*.txt);;All Files (*)",
        )
        if path:
            self.edit_pool_file.setText(path)

    def _refresh_pool_count(self):
        path = self.edit_pool_file.text().strip()
        if not path:
            self.lbl_pool_count.setText("未选择文件")
            return
        cnt = proxy_manager.pool.count(path)
        if cnt > 0:
            self.lbl_pool_count.setText(f"已识别 {cnt} 条有效代理")
        else:
            self.lbl_pool_count.setText("文件不存在或无有效代理")

    def _refresh_tunnel_preview(self):
        tun = self._collect_tunnel_cfg()
        url, country = build_tunnel_proxy(tun, wallet_seed="demo")
        if url:
            c_txt = f" [{country}]" if country else ""
            self.lbl_tun_preview.setText(f"{mask_proxy_url(url)}{c_txt}")
        else:
            self.lbl_tun_preview.setText("请填写网关地址与有效端口")

    def _collect_tunnel_cfg(self) -> dict:
        countries = [
            c.strip().upper()
            for c in self.edit_tun_countries.text().split(",")
            if c.strip()
        ]
        return {
            "scheme": self.combo_tun_scheme.currentData() or "http",
            "gateway": self.edit_tun_gateway.text().strip(),
            "port": int(self.spin_tun_port.value()),
            "channel": self.edit_tun_channel.text().strip(),
            "password": self.edit_tun_password.text(),
            "proxy_type": self.edit_tun_ptype.text().strip() or "residential_lite",
            "sticky_minutes": int(self.spin_tun_sticky.value()),
            "countries": countries,
            "username_template": self.edit_tun_template.text().strip()
            or "{channel}-{proxy_type}-country_{country}-r_{sticky}m-s_{session}",
            "ttl_seconds": int(self.spin_tun_ttl.value()),
        }

    def get_config(self) -> dict:
        urls = [
            u.strip() for u in self.edit_ip_urls.text().split(",") if u.strip()
        ]
        return {
            "dynamic_provider": self.combo_provider.currentData() or "tunnel",
            "api_url": self.edit_api_url.text().strip(),
            "api_scheme": self.combo_api_scheme.currentData() or "http",
            "api_use_vpn": bool(self.chk_api_use_vpn.isChecked()),
            "direct_proxy": self.edit_direct_proxy.text().strip(),
            "pool_file": self.edit_pool_file.text().strip(),
            "pool_strategy": self.combo_pool_strategy.currentData() or "round_robin",
            "tunnel": self._collect_tunnel_cfg(),
            "probe_exit_ip": bool(self.chk_probe_ip.isChecked()),
            "ip_check_urls": urls or [
                "https://api.ipify.org?format=json",
                "https://ifconfig.me/ip",
            ],
        }

    def _on_test_clicked(self):
        if self._test_thread and self._test_thread.isRunning():
            return
        draft = self.get_config()
        self.btn_test.setEnabled(False)
        self.lbl_test_result.setStyleSheet("color: #0284c7;")
        self.lbl_test_result.setText("正在获取代理并测试出口...")

        def _run():
            from curl_cffi import requests as c_requests

            logs: list[str] = []
            sess = c_requests.Session(impersonate="chrome120", trust_env=False)
            try:
                proxy_url, provider_used, tag = proxy_manager.acquire_dynamic_proxy(
                    proxy_cfg=draft,
                    ui_proxy_text="",
                    wallet_seed="test",
                    log_cb=logs.append,
                )
                if not proxy_url:
                    detail = logs[-1] if logs else "未能获取到有效代理"
                    return False, detail
                sess.proxies = {"http": proxy_url, "https": proxy_url}
                masked = mask_proxy_url(proxy_url)
                tag_str = f" [{tag}]" if tag else ""
                if draft.get("probe_exit_ip", True):
                    ip = probe_exit_ip(sess, ip_check_urls=draft.get("ip_check_urls"), timeout=8.0)
                    if ip:
                        return True, f"获取成功 ({provider_used}{tag_str}): {masked} -> 出口 IP: {ip}"
                    return False, f"代理已生成 ({masked})，但出口 IP 探测超时/失败"
                return True, f"获取成功 ({provider_used}{tag_str}): {masked}"
            finally:
                try:
                    sess.close()
                except Exception:
                    pass

        self._test_thread = _AsyncTestThread(_run, self)
        self._test_thread.completed.connect(self._on_test_finished)
        self._test_thread.start()

    def _on_test_finished(self, ok: bool, msg: str):
        self.btn_test.setEnabled(True)
        color = "#15803d" if ok else "#dc2626"
        self.lbl_test_result.setStyleSheet(f"color: {color};")
        self.lbl_test_result.setText(msg)

    def closeEvent(self, event):
        if self._test_thread and self._test_thread.isRunning():
            self._test_thread.wait(500)
        super().closeEvent(event)


class ProjectAndSystemDialog(QDialog):
    """项目切换、输出目录与运行参数设置对话框"""

    def __init__(
        self,
        projects_map: dict,
        active_project: str,
        output_cfg: dict,
        runtime_cfg: dict,
        settings_path: str,
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("项目与系统设置")
        self.setMinimumWidth(600)
        self._projects_map = projects_map or {}
        self._init_ui(active_project, output_cfg or {}, runtime_cfg or {}, settings_path)

    def _init_ui(
        self,
        active_project: str,
        output_cfg: dict,
        runtime_cfg: dict,
        settings_path: str,
    ):
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 2, 0)
        body_layout.setSpacing(8)

        # ---- 1. 项目切换 ----
        proj_box = QGroupBox("当前运行项目")
        f_proj = _configure_form(QFormLayout(proj_box), spacing=8)
        self.combo_project = _expand_field(QComboBox())
        for name in sorted(self._projects_map.keys(), key=str.lower):
            spec = self._projects_map[name]
            task_cnt = len(spec.task_registry)
            label = f"{name}  ({task_cnt}个模式)"
            self.combo_project.addItem(label, name)
        p_idx = self.combo_project.findData(active_project)
        if p_idx >= 0:
            self.combo_project.setCurrentIndex(p_idx)
        f_proj.addRow("选择项目:", self.combo_project)
        body_layout.addWidget(proj_box)

        # ---- 2. 输出目录 ----
        out_box = QGroupBox("结果与日志输出目录")
        f_out = _configure_form(QFormLayout(out_box), spacing=8)

        dir_row = QHBoxLayout()
        self.edit_base_dir = _expand_field(QLineEdit(str(output_cfg.get("base_dir") or "")))
        self.edit_base_dir.setPlaceholderText("留空默认桌面 (Desktop)")
        btn_browse = QPushButton("浏览...")
        btn_browse.clicked.connect(self._on_browse_dir)
        btn_clear = QPushButton("清空(默认桌面)")
        btn_clear.clicked.connect(lambda: self.edit_base_dir.setText(""))
        btn_open = QPushButton("打开目录")
        btn_open.clicked.connect(self._on_open_dir)
        dir_row.addWidget(self.edit_base_dir, 1)
        dir_row.addWidget(btn_browse)
        dir_row.addWidget(btn_clear)
        dir_row.addWidget(btn_open)
        f_out.addRow("基础目录:", dir_row)

        self.edit_prefix = _expand_field(
            QLineEdit(str(output_cfg.get("folder_prefix") or "【少年】活动文件夹"))
        )
        self.edit_prefix.setPlaceholderText("可自定义或留空直接按项目名建目录")
        f_out.addRow("活动文件夹名:", self.edit_prefix)
        body_layout.addWidget(out_box)

        # ---- 3. 运行时参数 ----
        rt_box = QGroupBox("调度与运行时参数")
        f_rt = _configure_form(QFormLayout(rt_box), spacing=7)

        self.spin_max_threads = _expand_field(QSpinBox())
        self.spin_max_threads.setRange(1, 1000)
        self.spin_max_threads.setValue(int(runtime_cfg.get("max_threads_limit") or 200))
        f_rt.addRow("最大线程上限:", self.spin_max_threads)

        self.spin_batch_size = _expand_field(QSpinBox())
        self.spin_batch_size.setRange(1, 100)
        self.spin_batch_size.setValue(int(runtime_cfg.get("batch_dispatch_size") or 5))
        f_rt.addRow("单批派发数量:", self.spin_batch_size)

        self.spin_batch_interval = _expand_field(QSpinBox())
        self.spin_batch_interval.setRange(10, 5000)
        self.spin_batch_interval.setValue(int(runtime_cfg.get("batch_dispatch_interval_ms") or 300))
        f_rt.addRow("派发间隔 (ms):", self.spin_batch_interval)

        self.spin_log_blocks = _expand_field(QSpinBox())
        self.spin_log_blocks.setRange(100, 20000)
        self.spin_log_blocks.setValue(int(runtime_cfg.get("log_max_blocks") or 1000))
        f_rt.addRow("日志最大保留行数:", self.spin_log_blocks)

        self.spin_auto_clear = _expand_field(QSpinBox())
        self.spin_auto_clear.setRange(0, 10000)
        self.spin_auto_clear.setValue(int(runtime_cfg.get("auto_clear_log_every") or 0))
        self.spin_auto_clear.setSpecialValueText("0（不自动清屏）")
        f_rt.addRow("每N个账号清屏:", self.spin_auto_clear)

        self.spin_loop_cycle = _expand_field(QSpinBox())
        self.spin_loop_cycle.setRange(60, 86400)
        self.spin_loop_cycle.setValue(int(runtime_cfg.get("loop_cycle_seconds") or 10860))
        f_rt.addRow("循环挂机周期 (秒):", self.spin_loop_cycle)

        body_layout.addWidget(rt_box)

        scroll = _wrap_in_scroll(body)
        root.addWidget(scroll, 1)

        # ---- Fixed Footer ----
        lbl_cfg = QLabel(f"配置文件路径: {settings_path}")
        lbl_cfg.setWordWrap(True)
        lbl_cfg.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lbl_cfg.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.MinimumExpanding)
        lbl_cfg.setStyleSheet("color: #64748b; font-size: 12px; padding: 2px;")
        root.addWidget(lbl_cfg)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("保存配置")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        _polish_dialog(self, scroll_area=scroll)

    def _on_browse_dir(self):
        curr = self.edit_base_dir.text().strip() or os.path.join(os.path.expanduser("~"), "Desktop")
        chosen = QFileDialog.getExistingDirectory(self, "选择结果保存根目录", curr)
        if chosen:
            self.edit_base_dir.setText(chosen)

    def _on_open_dir(self):
        raw_base = self.edit_base_dir.text().strip()
        target = os.path.expanduser(raw_base) if raw_base else os.path.join(os.path.expanduser("~"), "Desktop")
        os.makedirs(target, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(target))

    def get_result(self) -> dict:
        return {
            "active_project": self.combo_project.currentData() or "",
            "output": {
                "base_dir": self.edit_base_dir.text().strip(),
                "folder_prefix": self.edit_prefix.text().strip(),
            },
            "runtime": {
                "max_threads_limit": int(self.spin_max_threads.value()),
                "batch_dispatch_size": int(self.spin_batch_size.value()),
                "batch_dispatch_interval_ms": int(self.spin_batch_interval.value()),
                "log_max_blocks": int(self.spin_log_blocks.value()),
                "auto_clear_log_every": int(self.spin_auto_clear.value()),
                "loop_cycle_seconds": int(self.spin_loop_cycle.value()),
            },
        }
