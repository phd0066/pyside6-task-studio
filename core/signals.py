from PySide6.QtCore import QObject, Signal

class WorkerSignals(QObject):
    log = Signal(str)
    row_update = Signal(int, dict)         # 表格行更新
    error = Signal(int, str)
    finished = Signal(int)
    save_data = Signal(list, str)