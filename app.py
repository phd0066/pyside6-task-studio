# -*- coding: utf-8 -*-
import argparse
import gc
import os
import platform
import sys

from PySide6.QtCore import QBuffer, QByteArray, QEvent, QObject, QTimer, Qt
from PySide6.QtGui import QFont
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import QApplication

import gui.img  # noqa: F401 (registers Qt resources :img/...)
from core.app_settings import app_settings
from core.controller import MainController
from core.network import vpn_manager
from core.project_registry import resolve_project
from gui.studio_ui import StudioMainWindow
from gui.ui_effects import apply_starry_theme, cleanup_starry_theme
from utils.tools import get_resource_path


class _CloseGuardFilter(QObject):
    """Ensure workers, timers, and UI state are cleanly flushed on window close."""

    def __init__(self, on_close_cb, parent=None):
        super().__init__(parent)
        self._on_close_cb = on_close_cb
        self._enabled = True

    def disable(self):
        self._enabled = False

    def eventFilter(self, obj, event):
        if not self._enabled:
            return False
        if event.type() == QEvent.Type.Close:
            self._on_close_cb(obj)
        return super().eventFilter(obj, event)


class MainWindow:
    def __init__(self, project_name: str | None = None):
        self.ui = None
        self.controller: MainController | None = None
        self.project_spec = None
        self.folder_path = ""
        self._switching = False
        self._close_filter: _CloseGuardFilter | None = None
        self.load_project(project_name)

    def load_project(self, project_name: str | None = None):
        target_name = project_name or app_settings.get("active_project", default="DemoEval")
        self.project_spec = resolve_project(target_name)

        if getattr(self.project_spec, "use_unified_ui", False):
            print(f"[日志] 正在加载现代化工作台 UI [{self.project_spec.name}]...")
            saved_theme = str(app_settings.get("ui_state", "studio_theme", "aurora") or "aurora")
            raw_meteor = app_settings.get("ui_state", "meteor_shower", True)
            meteor_enabled = True if raw_meteor is None else bool(raw_meteor)
            self.ui = StudioMainWindow(
                project_name=self.project_spec.name,
                theme_id=saved_theme,
                meteor_enabled=meteor_enabled,
            )
        else:
            ui_file_path = get_resource_path(self.project_spec.ui_rel_path)
            print(f"开始读取 UI 文件 [{self.project_spec.name}]，路径为: {ui_file_path}")

            with open(ui_file_path, "r", encoding="utf-8") as f:
                ui_content = f.read()

            # 内存清洗微软雅黑字体，防止 Mac 扫描引发延迟警告
            if platform.system() == "Darwin":
                ui_content = ui_content.replace("微软雅黑", "PingFang SC")
                ui_content = ui_content.replace("Microsoft YaHei", "PingFang SC")

            byte_array = QByteArray(ui_content.encode("utf-8"))
            buffer = QBuffer(byte_array)
            buffer.open(QBuffer.OpenModeFlag.ReadOnly)

            loader = QUiLoader()
            print("[日志] 正在尝试通过 PySide6 动态加载 UI...")
            self.ui = loader.load(buffer)
            buffer.close()

            if self.ui is None:
                raise RuntimeError(f"致命错误：`.ui` 文件动态加载失败: {ui_file_path}")

            if self.ui.windowTitle() in ("", "MainWindow", "TaskStudio"):
                self.ui.setWindowTitle(self.project_spec.name)

        designer_title = self.ui.windowTitle() or self.project_spec.name
        print(f"✅ UI 成功加载！对象类型: {type(self.ui)}，标题为: '{designer_title}'")

        self.folder_path = self.init_folders(designer_title)

        print(f"[日志] 正在绑定 MainController ({self.project_spec.name})...")
        self.controller = MainController(
            self.ui,
            self.folder_path,
            main_window=self.ui,
            project_spec=self.project_spec,
            settings_manager=app_settings,
            on_switch_project=self.switch_project,
        )

        if hasattr(self.ui, "set_project_header"):
            self.ui.set_project_header(self.project_spec.name, self.folder_path)
        if hasattr(self.ui, "refresh_dynamic_controls"):
            self.ui.refresh_dynamic_controls()

        if hasattr(self.ui, "userQWidget") and self.ui.userQWidget:
            self.ui.userQWidget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        if hasattr(self.ui, "customerQWidget") and self.ui.customerQWidget:
            self.ui.customerQWidget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        apply_starry_theme(self.ui)

        self._close_filter = _CloseGuardFilter(self._on_window_closing, parent=self.ui)
        self.ui.installEventFilter(self._close_filter)

    def _teardown_current(self, ui_obj, ctrl_obj):
        if self._close_filter is not None:
            self._close_filter.disable()
            if ui_obj is not None:
                try:
                    ui_obj.removeEventFilter(self._close_filter)
                except Exception:
                    pass
            self._close_filter = None

        if ctrl_obj is not None:
            try:
                ctrl_obj.cleanup()
            except Exception as e:
                print(f"[MainWindow] controller cleanup 异常: {e}")

        if ui_obj is not None:
            cleanup_starry_theme(ui_obj)
            for timer in ui_obj.findChildren(QTimer):
                try:
                    timer.stop()
                except Exception:
                    pass

    def _on_window_closing(self, closing_ui):
        if self._switching:
            return
        if closing_ui is self.ui:
            self._teardown_current(self.ui, self.controller)
            self.controller = None

    def switch_project(self, new_project_name: str):
        """Hot-switch active project UI and controller without restarting the process."""
        old_ui = self.ui
        old_ctrl = self.controller
        self._switching = True
        try:
            self._teardown_current(old_ui, old_ctrl)
            self.controller = None
            self.ui = None
            if old_ui is not None:
                old_ui.close()
                old_ui.deleteLater()

            self.load_project(new_project_name)
            self.show()
        finally:
            self._switching = False

    def init_folders(self, title: str) -> str:
        try:
            target_path = app_settings.resolve_output_dir(title)
            test_file = os.path.join(target_path, f".lock_test_{os.getpid()}")
            try:
                with open(test_file, "w", encoding="utf-8") as f:
                    f.write("test")
                os.remove(test_file)
            except IOError:
                print(f"警告：文件夹 {target_path} 似乎被另一个进程锁定！")
            return target_path
        except PermissionError:
            print("拒绝访问：请检查是否有旧程序未关闭或尝试以管理员身份运行。")
            return os.path.join(os.path.expanduser("~"), "Desktop")

    def show(self):
        if self.ui:
            print("[日志] 正在执行窗口展示 show()...")
            self.ui.show()
            self.ui.raise_()
            self.ui.activateWindow()


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Multi-Project Automation Runner")
    parser.add_argument("--project", default=None, help="指定启动项目名称（例如 DemoEval）")
    parser.add_argument("--settings", default=None, help="指定配置文件路径（默认 app_settings.json）")
    args, _unknown = parser.parse_known_args(argv)
    return args


def main(argv=None):
    args = parse_args(argv)

    if args.settings:
        app_settings.set_path(args.settings)

    vpn_cfg = app_settings.get_section("vpn")
    if vpn_cfg.get("auto_apply_on_start"):
        ok, msg = vpn_manager.apply(vpn_cfg)
        print(f"[VPN启动挂载] {'✅' if ok else '❌'} {msg}")
    else:
        vpn_manager.apply({"mode": "direct"})

    selected_project = (
        args.project
        or os.environ.get("QT_PROJECT")
        or app_settings.get("active_project", default="DemoEval")
        or "DemoEval"
    )

    app = QApplication(sys.argv)
    app.setApplicationName("TaskStudio")
    app.setOrganizationName("TaskStudio")

    # 禁止工作子线程触发 GC，改由主线程定时安全回收（规避 Python 3.14.0 多线程 GC 崩溃）
    gc.disable()
    gc_interval_ms = max(
        5000, int(app_settings.get("runtime", "gc_gen1_interval_ms", 60000) or 60000)
    )
    gc_gen2_every = max(
        1, int(app_settings.get("runtime", "gc_gen2_every_ticks", 10) or 10)
    )
    gc_state = {"ticks": 0}

    def _run_gc():
        gc_state["ticks"] += 1
        gc.collect(1)
        if gc_state["ticks"] % gc_gen2_every == 0:
            gc.collect()

    gc_timer = QTimer()
    gc_timer.timeout.connect(_run_gc)
    gc_timer.start(gc_interval_ms)

    global_font = QFont()
    if platform.system() == "Darwin":
        global_font.setFamilies(["PingFang SC", ".AppleSystemUIFont", "Helvetica Neue"])
    else:
        global_font.setFamilies(["Microsoft YaHei", "Segoe UI"])
    app.setFont(global_font)

    window = MainWindow(project_name=selected_project)
    window.show()

    print("[日志] 进入 PySide6 主循环...")
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
