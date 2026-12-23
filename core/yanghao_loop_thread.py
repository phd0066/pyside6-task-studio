# -*- coding: utf-8 -*-
import copy
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed

from PySide6.QtCore import QMutex, QMutexLocker, QThread

from core.app_settings import app_settings
from core.network import vpn_manager
from core.project_registry import load_symbol
from core.yanghao_signals import yanghao_signals

_emit_mutex = QMutex()


class YanghaoLoopThread(QThread):
    _last_emit_time = 0.0

    def __init__(
        self,
        accounts,
        check_func,
        worker_config,
        max_threads=5,
        task_cls_or_path=None,
        cycle_seconds=None,
    ):
        super().__init__()
        self.accounts = accounts
        self.check_func = check_func
        self.worker_config = worker_config
        self.max_threads = max(1, int(max_threads or 5))
        self.signals = yanghao_signals
        self._is_running = True

        self._task_cls_or_path = task_cls_or_path or "projects.DemoEval.loop_monitor_task.LoopMonitorTask"
        self._explicit_cycle_seconds = max(1, int(cycle_seconds)) if cycle_seconds is not None else None
        self.cycle_seconds = self._get_cycle_seconds()

        if isinstance(self._task_cls_or_path, str):
            parts = self._task_cls_or_path.split(".")
            self._task_label = parts[1] if len(parts) >= 2 and parts[0] == "projects" else parts[-1]
        else:
            self._task_label = getattr(self._task_cls_or_path, "__name__", "Task")

    def _get_cycle_seconds(self) -> int:
        if self._explicit_cycle_seconds is not None:
            return self._explicit_cycle_seconds
        try:
            return max(60, int(app_settings.get("runtime", "loop_cycle_seconds", 10860) or 10860))
        except (ValueError, TypeError):
            return 10860

    def _resolve_task_class(self):
        if isinstance(self._task_cls_or_path, str):
            return load_symbol(self._task_cls_or_path)
        return self._task_cls_or_path

    def safe_emit(self, signal_type, *args, force: bool = False):
        try:
            if not force and (not self._is_running or self.isInterruptionRequested()):
                return

            sleep_needed = 0.0
            with QMutexLocker(_emit_mutex):
                now = time.time()
                delta = now - YanghaoLoopThread._last_emit_time
                if delta < 0.01:
                    sleep_needed = 0.01 - delta
                    YanghaoLoopThread._last_emit_time = now + sleep_needed
                else:
                    YanghaoLoopThread._last_emit_time = now

            if sleep_needed > 0:
                time.sleep(min(sleep_needed, 0.015))

            sig = getattr(self.signals, signal_type, None)
            if sig:
                sig.emit(*args)
        except Exception:
            pass

    def run_single_account(self, account):
        row = account["row"]
        if not self._is_running or self.isInterruptionRequested() or not self.check_func():
            return

        def progress_cb(step, status, msg):
            self.safe_emit("progress", row, {"step": step, "status": status, "msg": msg})

        def log_cb(message):
            self.safe_emit("log", f"账号[{row + 1}]: {message}")

        try:
            task_cls = self._resolve_task_class()
            task_instance = task_cls()
            cfg = copy.copy(self.worker_config)
            vpn_cfg = vpn_manager.get_active_config()
            cfg.vpn_config = copy.deepcopy(vpn_cfg)
            cfg.vpn_port = str(vpn_manager.get_active_port(vpn_cfg))
            cfg.proxy_settings = copy.deepcopy(app_settings.get_section("proxy"))
            cfg.loop_mode = False
            cfg.wait_mine_claim = False

            result = task_instance.run_one(
                account,
                lambda: self._is_running and not self.isInterruptionRequested() and self.check_func(),
                progress_cb,
                cfg,
                log_cb,
            )

            if not self._is_running or self.isInterruptionRequested() or not self.check_func():
                self.safe_emit(
                    "progress",
                    row,
                    {"step": "stopped", "status": "warning", "msg": "手动停止"},
                    force=True,
                )
                return

            if isinstance(result, dict) and result.get("status") == "success":
                progress_cb("done", "success", result.get("msg") or "本轮完成")
            else:
                err_msg = str(result.get("msg", "执行异常")) if isinstance(result, dict) else "未知异常"
                progress_cb("error", "fail", err_msg)

        except Exception:
            stack = traceback.format_exc()
            self.safe_emit("crash_report", int(row), stack)
            progress_cb("crash", "fail", "脚本崩溃")

    def run(self):
        round_idx = 1
        self.safe_emit(
            "log",
            f"🚀 [{self._task_label}] 循环挂机调度启动，管理账号: {len(self.accounts)} 个，并发数: {self.max_threads}，周期: {self.cycle_seconds} 秒",
        )

        while self._is_running and not self.isInterruptionRequested() and self.check_func():
            round_start_time = time.time()
            self.safe_emit(
                "log", f"\n{'=' * 20} 开启第 {round_idx} 轮流水线 [{self._task_label}] {'=' * 20}"
            )

            with ThreadPoolExecutor(max_workers=self.max_threads) as executor:
                futures = []
                for acc in self.accounts:
                    if not self._is_running or self.isInterruptionRequested() or not self.check_func():
                        break
                    futures.append(executor.submit(self.run_single_account, acc))

                for _f in as_completed(futures):
                    if not self._is_running or self.isInterruptionRequested() or not self.check_func():
                        executor.shutdown(wait=False, cancel_futures=True)
                        break

            if not self._is_running or self.isInterruptionRequested() or not self.check_func():
                self.safe_emit("log", "🛑 调度器收到停止指令，安全退出。", force=True)
                break

            cycle_seconds = self._get_cycle_seconds()
            self.cycle_seconds = cycle_seconds
            elapsed = time.time() - round_start_time
            self.safe_emit("log", f"✅ 第 {round_idx} 轮全员执行完毕，耗时 {int(elapsed)} 秒")

            if elapsed < cycle_seconds:
                wait_time = int(cycle_seconds - elapsed)
                wait_h = wait_time // 3600
                wait_m = (wait_time % 3600) // 60
                self.safe_emit(
                    "log",
                    f"🔋 进入休眠等待下一轮: 预计等待 {wait_h} 小时 {wait_m} 分钟 ({wait_time} 秒)...",
                )

                end_time = time.time() + wait_time
                last_logged_minute = -1

                while time.time() < end_time:
                    if not self._is_running or self.isInterruptionRequested() or not self.check_func():
                        self.safe_emit("log", "🛑 休眠倒计时被打断，安全退出。", force=True)
                        return

                    rem = int(end_time - time.time())
                    current_m = rem // 60

                    if current_m != last_logged_minute:
                        if current_m % 15 == 0 or rem <= 10:
                            h = rem // 3600
                            m = (rem % 3600) // 60
                            s = rem % 60
                            self.safe_emit(
                                "log", f"⏳ 距离下一轮开始还剩: {h}小时 {m}分钟 {s}秒"
                            )
                            last_logged_minute = current_m

                    self.msleep(100)
            else:
                self.safe_emit("log", "⚡ 本轮耗时已达到设定周期，立即开启下一轮！")

            round_idx += 1

    def stop(self):
        self._is_running = False
        self.requestInterruption()
