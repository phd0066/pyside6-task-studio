# -*- coding: utf-8 -*-
import random
import time

import requests


class EvalBatchTask:
    """Example batch task plugin for HTTP/API latency and JSON schema checks."""

    def __init__(self, row_index, data, config, log_cb=None):
        self.row_index = row_index
        self.data = data if isinstance(data, dict) else {}
        self.config = config
        self.log_cb = log_cb

    def _log(self, message: str) -> None:
        if callable(self.log_cb):
            self.log_cb(f"[EvalBatch #{self.row_index}] {message}")

    def run_one(self, stop_flag=None) -> dict:
        extras = getattr(self.config, "extras", {}) or {}
        endpoint = str(extras.get("api_endpoint") or "https://httpbin.org/get").strip()
        timeout_sec = max(1, int(extras.get("timeout_sec") or 5))
        retry_times = max(0, int(extras.get("retry_times") or 1))
        offline_mock = bool(extras.get("offline_mock", True))
        sample_id = str(self.data.get("info_1") or f"SAMPLE-{self.row_index:04d}")

        if offline_mock:
            if callable(stop_flag) and stop_flag():
                return {"status": "fail", "msg": "已取消"}
            time.sleep(random.uniform(0.08, 0.25))
            latency_ms = random.randint(42, 260)
            schema_ok = True
            self._log(f"{sample_id} 本地模拟评测通过 ({latency_ms}ms)")
            return {
                "status": "success",
                "step": "eval_batch_done",
                "msg": f"PASS | {latency_ms}ms | schema={schema_ok}",
                "data": f"{latency_ms}ms",
            }

        last_err = ""
        for attempt in range(retry_times + 1):
            if callable(stop_flag) and stop_flag():
                return {"status": "fail", "msg": "已取消"}
            try:
                t0 = time.perf_counter()
                resp = requests.get(
                    endpoint,
                    params={"sample": sample_id},
                    timeout=timeout_sec,
                    headers={"User-Agent": getattr(self.config, "useragent", "TaskStudio/1.0")},
                )
                latency_ms = int((time.perf_counter() - t0) * 1000)
                resp.raise_for_status()
                is_json = False
                try:
                    resp.json()
                    is_json = True
                except ValueError:
                    is_json = False
                self._log(f"{sample_id} HTTP {resp.status_code} | {latency_ms}ms | json={is_json}")
                return {
                    "status": "success",
                    "step": "eval_batch_done",
                    "msg": f"HTTP {resp.status_code} | {latency_ms}ms | json={is_json}",
                    "data": f"{latency_ms}ms",
                }
            except Exception as exc:
                last_err = str(exc)
                self._log(f"{sample_id} 第 {attempt + 1} 次请求失败: {last_err}")
                if attempt < retry_times:
                    time.sleep(0.5)

        return {"status": "fail", "msg": f"失败: {last_err}"}
