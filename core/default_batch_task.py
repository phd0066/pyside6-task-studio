# -*- coding: utf-8 -*-
import random
import threading
import time


class DefaultBatchTask:
    """Shared default batch task runner for plugins without a custom task.py."""

    _lock = threading.Lock()

    def __init__(self, config):
        self.config = config

    def run(self, worker):
        while getattr(worker, "_running", True):
            with self._lock:
                if self.config.current_count >= self.config.total_accounts:
                    worker.signals.log.emit(
                        f"线程 {worker.thread_id}: 所有任务已分配完毕，退出。"
                    )
                    break

                self.config.current_count += 1
                task_index = self.config.current_count

            if not getattr(worker, "_running", True):
                break

            task_id = f"TASK-{task_index:04d}"
            worker.signals.log.emit(f"线程 {worker.thread_id} 开始执行 {task_id}")
            worker.signals.row_update.emit(
                task_index,
                {
                    "thread_id": worker.thread_id,
                    "status": "running",
                    "msg": "正在执行...",
                },
            )

            try:
                t0 = time.perf_counter()
                time.sleep(random.uniform(0.08, 0.22))
                latency_ms = int((time.perf_counter() - t0) * 1000)

                worker.signals.save_data.emit(
                    [task_id, "ok", f"{latency_ms}ms"], "batch_results"
                )
                worker.signals.log.emit(f"{task_id} 执行成功 ({latency_ms}ms)")
                worker.signals.row_update.emit(
                    task_index,
                    {
                        "username": task_id,
                        "password": f"{latency_ms}ms",
                        "msg": f"执行成功 ({latency_ms}ms)",
                        "status": "success",
                    },
                )
            except Exception as e:
                worker.signals.row_update.emit(
                    task_index,
                    {
                        "status": "fail",
                        "msg": f"失败: {e}",
                    },
                )
                continue

        return True


DefaultWalletBatchTask = DefaultBatchTask
