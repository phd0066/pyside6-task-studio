# core/yanghao_signals.py
from PySide6.QtCore import QObject, Signal

class YanghaoSignals(QObject):
    progress = Signal(int, dict)
    finished = Signal(int)
    invite_code = Signal(str)
    save_data = Signal(list, str)
    error = Signal(int, str)
    # 新增：用于发送实时日志文本
    log = Signal(str)
    # 新增一个专门用于传输崩溃堆栈的信号
    crash_report = Signal(int, str)  # row, full_stack_text
    def __init__(self):
        super().__init__()

# ✅ 添加这一行，创建一个全局唯一的信号实例
yanghao_signals = YanghaoSignals()