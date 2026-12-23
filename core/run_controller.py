import random
import time


class RunController:
    def __init__(self):
        self._running = True
        self._is_paused = False

    def reset(self):
        self._running = True
        self._is_paused = False

    def pause(self):
        self._is_paused = True

    def resume(self):
        self._is_paused = False

    def stop(self):
        self._running = False
        self._is_paused = False

    def check(self):
        """线程安全检查点"""
        if not self._running:
            # ✅ 增加微小随机延迟，打散 50 个线程的退出时间点
            time.sleep(random.uniform(0.02, 0.08))
            return False

        while self._is_paused and self._running:
            time.sleep(0.3)
        return self._running