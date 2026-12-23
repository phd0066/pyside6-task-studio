# -*- coding: utf-8 -*-
import random
import time
import traceback

from PySide6.QtCore import QMutex, QMutexLocker, QRunnable

from core.app_settings import app_settings
from core.project_registry import get_merged_save_rules, load_symbol, resolve_project
from core.yanghao_signals import yanghao_signals

# 全局导入锁，防止多线程并发 importlib 导致 Python 内部死锁
_import_mutex = QMutex()
# 限频锁，确保修改全局时间戳时线程安全
_emit_mutex = QMutex()
_TASK_CLASS_CACHE: dict[str, type] = {}


class YanghaoRunnable(QRunnable):
    _last_emit_time = 0.0

    def __init__(
        self,
        account,
        check_func,
        worker_config,
        task_registry: dict[int, str] | None = None,
        save_rules: dict | None = None,
    ):
        super().__init__()
        self.account = account
        self.check_func = check_func
        self.worker_config = worker_config
        self.signals = yanghao_signals

        if task_registry is not None:
            self.task_registry = dict(task_registry)
        else:
            spec = resolve_project(app_settings.get("active_project", default="DemoEval"))
            self.task_registry = dict(spec.task_registry)

        self.save_rules = (
            dict(save_rules) if save_rules is not None else get_merged_save_rules()
        )

    def safe_emit(self, signal_type, *args):
        """线程安全版发射器：在锁外执行休眠，避免多线程排队阻塞"""
        try:
            if not self.signals or not self.check_func():
                return

            sleep_needed = 0.0
            with QMutexLocker(_emit_mutex):
                now = time.time()
                delta = now - YanghaoRunnable._last_emit_time
                if delta < 0.015:
                    sleep_needed = 0.015 - delta
                    YanghaoRunnable._last_emit_time = now + sleep_needed
                else:
                    YanghaoRunnable._last_emit_time = now

            if sleep_needed > 0:
                time.sleep(min(sleep_needed, 0.02))

            sig = getattr(self.signals, signal_type, None)
            if sig:
                sig.emit(*args)
        except (RuntimeError, AttributeError) as e:
            if "already deleted" not in str(e):
                print(f"[@] 信号安全拦截: {e}")

    def run(self):
        """核心业务生命周期控制"""
        row = self.account["row"]
        try:
            start_delay = (row % 8) * 0.15 + random.uniform(0.05, 0.2)
            time.sleep(start_delay)

            if not self.check_func():
                return

            task, err = self._load_task_instance()
            if err:
                print(f"❌ [行 {row + 1}] 任务模块加载失败:\n{err}")
                self.safe_emit("error", row, "模块加载异常，请检查控制台")
                return

            def progress_cb(step, status, msg):
                self.safe_emit("progress", row, {"step": step, "status": status, "msg": msg})

            def log_cb(message):
                self.safe_emit("log", f"账号[{row + 1}]: {message}")

            result = task.run_one(
                self.account, self.check_func, progress_cb, self.worker_config, log_cb
            )

            if not self.check_func():
                return

            if isinstance(result, dict) and result.get("status") == "success":
                self._handle_save_data(result)
                self.safe_emit("finished", row)
            elif isinstance(result, dict) and result.get("msg") in (
                "任务被手动停止",
                "停止",
                "stopped",
            ):
                progress_cb("stopped", "warning", "手动停止")
            else:
                error_msg = (
                    str(result.get("msg", "未知执行异常"))
                    if isinstance(result, dict)
                    else "任务返回空结果"
                )
                self.safe_emit("error", row, error_msg)

        except Exception:
            full_stack = traceback.format_exc()
            print(f"🚨 核心线程崩溃 (数据行 {row + 1}):\n{full_stack}")
            self.safe_emit("crash_report", int(row), full_stack)

    def _load_task_instance(self):
        """线程安全隔离的模块加载器（带类缓存）"""
        task_idx = (
            self.worker_config.worker_type
            if getattr(self.worker_config, "worker_type", None) is not None
            else 0
        )
        task_path = self.task_registry.get(task_idx)
        if not task_path:
            return None, f"未在注册表中找到索引为 [{task_idx}] 的执行任务"

        with QMutexLocker(_import_mutex):
            try:
                task_class = _TASK_CLASS_CACHE.get(task_path)
                if task_class is None:
                    task_class = load_symbol(task_path)
                    _TASK_CLASS_CACHE[task_path] = task_class
                return task_class(), None
            except Exception:
                return None, traceback.format_exc()

    def _handle_save_data(self, result: dict):
        """数据落盘分发：支持任务内 save_items 与可配置的 step 规则映射"""
        if not self.check_func() or not isinstance(result, dict):
            return

        values_map = {
            "info_1": self.account.get("info_1", "空"),
            "info_2": self.account.get("info_2", "空"),
            "info_3": self.account.get("info_3", "空"),
            "data": str(result.get("data", "")),
        }

        try:
            save_items = result.get("save_items")
            if isinstance(save_items, list) and save_items:
                for item in save_items:
                    if isinstance(item, (tuple, list)) and len(item) == 2:
                        content_list, file_name = item
                        if isinstance(content_list, (list, tuple)) and file_name:
                            self.safe_emit("save_data", list(content_list), str(file_name))
                    elif isinstance(item, dict):
                        file_name = str(item.get("file") or "").strip()
                        if not file_name:
                            continue
                        if isinstance(item.get("values"), list):
                            content_list = list(item["values"])
                        else:
                            fields = item.get("fields") or ["info_1", "info_2", "info_3"]
                            content_list = [values_map.get(f, str(f)) for f in fields]
                        self.safe_emit("save_data", content_list, file_name)
                return

            step = str(result.get("step") or "default_done")
            rules = self.save_rules.get(step)
            if isinstance(rules, list):
                for rule in rules:
                    if not isinstance(rule, dict):
                        continue
                    file_name = str(rule.get("file") or "").strip()
                    fields = rule.get("fields") or ["info_1", "info_2", "info_3"]
                    if not file_name:
                        continue
                    save_content = [values_map.get(f, str(f)) for f in fields]
                    self.safe_emit("save_data", save_content, file_name)

        except Exception as e:
            row_idx = self.account.get("row", 0) + 1
            self.safe_emit("log", f"⚠️ 账号[{row_idx}] 结果落盘分发异常: {str(e)}")
