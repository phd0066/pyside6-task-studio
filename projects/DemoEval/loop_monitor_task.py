# -*- coding: utf-8 -*-
import random
import time


class LoopMonitorTask:
    """Example loop-mode plugin demonstrating cooperative cancellation."""

    def __init__(self, row_index, data, config, log_cb=None):
        self.row_index = row_index
        self.data = data if isinstance(data, dict) else {}
        self.config = config
        self.log_cb = log_cb

    def _log(self, message: str) -> None:
        if callable(self.log_cb):
            self.log_cb(f"[LoopMonitor #{self.row_index}] {message}")

    def run_one(self, stop_flag=None) -> dict:
        if callable(stop_flag) and stop_flag():
            return {"status": "fail", "msg": "已停止"}
        sample_id = str(self.data.get("info_1") or f"NODE-{self.row_index:04d}")
        time.sleep(random.uniform(0.1, 0.25))
        rtt_ms = random.randint(18, 95)
        self._log(f"{sample_id} 心跳正常 RTT={rtt_ms}ms")
        return {
            "status": "success",
            "step": "loop_check_done",
            "msg": f"健康 | RTT={rtt_ms}ms",
            "data": f"RTT={rtt_ms}ms",
        }
