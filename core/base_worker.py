from PySide6.QtCore import QThread
from core.signals import WorkerSignals

class BaseWorker(QThread):
    def __init__(self, thread_id, task_cls, config):
        super().__init__()
        self.thread_id = thread_id
        self.config = config
        self.task = task_cls(config)
        self.signals = WorkerSignals()
        self._running = True

    def stop(self):
        self._running = False

    def run(self):
        print(f"Thread {self.thread_id} started")
        try:
            self.task.run(self)
        except Exception as e:
            self.signals.error.emit(self.thread_id, str(e))
        finally:
            self.signals.finished.emit(self.thread_id)
