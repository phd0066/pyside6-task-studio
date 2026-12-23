# -*- coding: utf-8 -*-
"""
TaskStudio 晴空流光玻璃态 + 动态流星雨 UI 插件 (长挂机零分配稳定版 / 纯 PySide6)
优化：离屏缓存背景 + 预分配画笔/画刷/星芒贴图池 + 窗口后台/最小化自动休眠全部动画
"""
import math
import os
import random
import re
import sys
import time

from PySide6.QtCore import (
    Qt, QTimer, QObject, QEvent, QPointF, QRectF, QSize, Slot,
    QAbstractAnimation, QPropertyAnimation, QEasingCurve, QSequentialAnimationGroup
)
from PySide6.QtGui import (
    QAction, QPainter, QPainterPath, QColor, QLinearGradient,
    QRadialGradient, QConicalGradient, QPen, QBrush, QPixmap, QCursor, QFont
)
from PySide6.QtWidgets import (
    QApplication, QWidget, QFrame, QGroupBox, QLabel, QPushButton, QComboBox,
    QListView, QStyledItemDelegate, QAbstractItemView, QStyleOptionViewItem,
    QTabWidget, QLineEdit, QRadioButton, QTableWidget,
    QVBoxLayout, QHBoxLayout, QGraphicsDropShadowEffect
)
from shiboken6 import isValid as _qt_is_valid


# =========================================================
# 1. 晴空流光玻璃态全局样式表
# =========================================================
LIGHT_AURORA_QSS = """
QMainWindow {
    background-color: #eef5ff;
}

#centralwidget {
    background: transparent;
}

QWidget {
    color: #334155;
    font-family: "PingFang SC", "Helvetica Neue", sans-serif;
    font-size: 14px;
}

/* 顶部菜单栏 & 底部状态栏 */
QMenuBar {
    background-color: rgba(255, 255, 255, 0.85);
    color: #334155;
    border-bottom: 1px solid rgba(147, 197, 253, 0.45);
    padding: 3px 6px;
}
QMenuBar::item {
    background: transparent;
    padding: 5px 14px;
    border-radius: 6px;
}
QMenuBar::item:selected {
    background-color: rgba(56, 189, 248, 0.16);
    color: #0284c7;
}
QMenu {
    background-color: rgba(255, 255, 255, 0.96);
    border: 1px solid #bfdbfe;
    border-radius: 8px;
    padding: 6px;
    color: #1e293b;
}
QMenu::item {
    padding: 7px 24px;
    border-radius: 5px;
}
QMenu::item:selected {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #38bdf8, stop:1 #60a5fa);
    color: #ffffff;
}
QStatusBar {
    background-color: rgba(255, 255, 255, 0.78);
    color: #64748b;
    border-top: 1px solid rgba(147, 197, 253, 0.38);
}

/* ================= 左侧用户栏专属美化 ================= */
#groupBox {
    background-color: rgba(255, 255, 255, 0.74);
    border: 1px solid rgba(147, 197, 253, 0.65);
    border-radius: 14px;
}
#userLabel {
    font-size: 16px;
    font-weight: bold;
    color: #0369a1;
    padding: 4px 0px 2px 0px;
}
#cusomerService {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(240, 249, 255, 0.92), stop:1 rgba(255, 255, 255, 0.88));
    border: 1px solid rgba(147, 197, 253, 0.65);
    border-radius: 12px;
}
#cusomerService:hover {
    border: 1px solid rgba(56, 189, 248, 0.85);
}
#label_2 {
    font-size: 13px;
    font-weight: bold;
    color: #1e293b;
}
#label_3 {
    font-size: 12px;
    font-weight: 600;
    color: #0284c7;
    background-color: rgba(224, 242, 254, 0.85);
    border: 1px solid rgba(125, 211, 252, 0.65);
    border-radius: 10px;
    padding: 4px 10px;
}
#label_3:hover {
    background-color: #0ea5e9;
    color: #ffffff;
    border: 1px solid #0284c7;
}

/* 左侧实时状态仪表卡片 */
#sidebarStatusCard {
    background-color: rgba(248, 251, 255, 0.88);
    border: 1px solid rgba(186, 230, 253, 0.85);
    border-radius: 12px;
}
#sidebarStatusCard:hover {
    border: 1px solid rgba(56, 189, 248, 0.78);
    background-color: rgba(255, 255, 255, 0.94);
}
#sidebarDivider {
    background-color: rgba(186, 230, 253, 0.75);
    max-height: 1px;
    min-height: 1px;
    border: none;
}

/* 磨砂白玻璃卡片 */
QGroupBox {
    background-color: rgba(255, 255, 255, 0.68);
    border: 1px solid rgba(147, 197, 253, 0.58);
    border-radius: 12px;
    margin-top: 16px;
    padding-top: 12px;
    color: #1e293b;
    font-weight: bold;
}
QGroupBox:hover {
    border: 1px solid rgba(56, 189, 248, 0.72);
    background-color: rgba(255, 255, 255, 0.76);
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 14px;
    top: 2px;
    padding: 2px 10px;
    color: #0369a1;
    background-color: rgba(235, 245, 255, 0.95);
    border: 1px solid rgba(147, 197, 253, 0.65);
    border-radius: 6px;
}

/* 输入框 & 下拉框 */
QLineEdit {
    background-color: rgba(255, 255, 255, 0.90);
    color: #1e293b;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 6px 10px;
    selection-background-color: #38bdf8;
    selection-color: #ffffff;
}
QComboBox {
    combobox-popup: 0;
    background-color: rgba(255, 255, 255, 0.90);
    color: #1e293b;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 6px 34px 6px 12px;
}
QLineEdit:hover, QComboBox:hover {
    border: 1px solid #60a5fa;
    background-color: #ffffff;
}
QLineEdit:focus, QComboBox:focus, QComboBox:on {
    border: 1.5px solid #38bdf8;
    background-color: #ffffff;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 30px;
    border: none;
    background: transparent;
}
QComboBox::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
}

/* ================= 柔和和谐按钮配色 ================= */
QPushButton {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #38bdf8, stop:1 #3b82f6);
    color: #ffffff;
    border: 1px solid rgba(59, 130, 246, 0.35);
    border-radius: 9px;
    padding: 8px 18px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7dd3fc, stop:1 #60a5fa);
    border: 1px solid #38bdf8;
}
QPushButton:pressed {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0284c7, stop:1 #2563eb);
    padding-top: 10px;
    padding-bottom: 6px;
}

#pushButton_logout {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #f1f5f9, stop:1 #e2e8f0);
    border: 1px solid #cbd5e1;
    color: #475569;
}
#pushButton_logout:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #ffffff, stop:1 #e2e8f0);
    border: 1px solid #94a3b8;
    color: #1e293b;
}
#pushButton_logout:pressed {
    background-color: #cbd5e1;
}

#pushButton_start {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #34d399, stop:1 #10b981);
    border: 1px solid rgba(16, 185, 129, 0.40);
    border-radius: 10px;
    color: #ffffff;
    font-size: 15px;
    letter-spacing: 2px;
}
#pushButton_start:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #6ee7b7, stop:1 #34d399);
    border: 1px solid #10b981;
}
#pushButton_start:pressed {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #10b981, stop:1 #059669);
    padding-top: 10px;
    padding-bottom: 6px;
}

#pushButton_stop {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #fb7185, stop:1 #f43f5e);
    border: 1px solid rgba(244, 63, 94, 0.40);
    border-radius: 10px;
    color: #ffffff;
    font-size: 15px;
    letter-spacing: 2px;
}
#pushButton_stop:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #fda4af, stop:1 #fb7185);
    border: 1px solid #f43f5e;
}
#pushButton_stop:pressed {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #f43f5e, stop:1 #e11d48);
    padding-top: 10px;
    padding-bottom: 6px;
}

/* Tab 栏 */
QTabWidget::pane {
    border: 1px solid rgba(147, 197, 253, 0.55);
    background-color: rgba(255, 255, 255, 0.52);
    border-radius: 12px;
    top: -1px;
}
QTabBar::tab {
    background-color: rgba(255, 255, 255, 0.55);
    color: #64748b;
    padding: 9px 22px 11px 22px;
    border-top-left-radius: 9px;
    border-top-right-radius: 9px;
    margin-right: 5px;
    border: 1px solid rgba(191, 219, 254, 0.70);
    border-bottom: none;
}
QTabBar::tab:selected {
    background-color: rgba(255, 255, 255, 0.94);
    color: #0284c7;
    border: 1px solid rgba(96, 165, 250, 0.75);
    border-bottom: none;
    font-weight: bold;
}
QTabBar::tab:hover:!selected {
    background-color: rgba(224, 242, 254, 0.80);
    color: #1e293b;
}

/* 单选框 & 复选框 */
QRadioButton, QCheckBox {
    color: #475569;
    spacing: 8px;
}
QRadioButton:checked, QCheckBox:checked {
    color: #0284c7;
    font-weight: bold;
}
QRadioButton::indicator {
    width: 15px;
    height: 15px;
    border-radius: 8px;
    border: 1.5px solid #94a3b8;
    background-color: #ffffff;
}
QRadioButton::indicator:checked {
    border: 1.5px solid #0ea5e9;
    background-color: qradialgradient(cx:0.5, cy:0.5, radius:0.45, fx:0.5, fy:0.5,
        stop:0 #0ea5e9, stop:0.65 #0ea5e9, stop:0.75 #ffffff, stop:1 #ffffff);
}
QCheckBox::indicator {
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1.5px solid #94a3b8;
    background-color: #ffffff;
}
QCheckBox::indicator:checked {
    border: 1.5px solid #0ea5e9;
    background-color: qradialgradient(cx:0.5, cy:0.5, radius:0.6, fx:0.5, fy:0.5,
        stop:0 #bae6fd, stop:0.55 #0ea5e9, stop:1 #0284c7);
}

/* 表格 */
QTableWidget {
    background-color: rgba(255, 255, 255, 0.82);
    alternate-background-color: rgba(239, 246, 255, 0.75);
    border: 1px solid rgba(147, 197, 253, 0.55);
    gridline-color: #e2e8f0;
    color: #1e293b;
    border-radius: 8px;
    selection-background-color: rgba(56, 189, 248, 0.22);
    selection-color: #0369a1;
}
QHeaderView::section {
    background-color: rgba(224, 242, 254, 0.90);
    color: #0369a1;
    padding: 7px 6px;
    border: none;
    border-right: 1px solid rgba(147, 197, 253, 0.45);
    border-bottom: 1px solid rgba(96, 165, 250, 0.55);
    font-weight: bold;
}
QTableCornerButton::section {
    background-color: rgba(224, 242, 254, 0.90);
    border: none;
    border-bottom: 1px solid rgba(96, 165, 250, 0.55);
}

/* 日志终端 */
QTextEdit {
    background-color: rgba(24, 34, 56, 0.88);
    border: 1px solid rgba(147, 197, 253, 0.65);
    border-radius: 10px;
    color: #6ee7b7;
    font-family: "Menlo", "Monaco", "Consolas", monospace;
    font-size: 13px;
    padding: 10px;
}

/* 细条清爽滚动条 */
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: rgba(96, 165, 250, 0.45);
    border-radius: 4px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: rgba(14, 165, 233, 0.72);
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
    height: 0px;
}
QScrollBar:horizontal {
    background: transparent;
    height: 8px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background: rgba(96, 165, 250, 0.45);
    border-radius: 4px;
    min-width: 28px;
}
QScrollBar::handle:horizontal:hover {
    background: rgba(14, 165, 233, 0.72);
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: none;
    width: 0px;
}
"""


# =========================================================
# 2. 零分配动态晴空流星雨画布（离屏背景缓存 + 预分配对象池 + 支持休眠）
# =========================================================
class StarryMeteorBackground(QWidget):
    _ALPHA_LEVELS = 16
    _STAR_COLORS = (
        (56, 189, 248),
        (99, 102, 241),
        (168, 85, 247),
        (255, 255, 255),
    )
    _METEOR_COLORS = (
        (14, 165, 233),
        (99, 102, 241),
        (56, 189, 248),
        (244, 114, 182),
        (45, 212, 191),
    )

    def __init__(self, parent=None, star_count=55, meteor_count=5, fps=24):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

        self._paused = False
        self._interval_ms = max(20, int(1000 / max(1, fps)))
        self._bg_cache = None
        self._bg_cache_key = None

        # 预分配星尘画刷池与十字星芒画笔池（彻底杜绝 paintEvent 中新建 QColor/QPen/QBrush）
        self._star_brushes = []
        self._glint_pens = []
        for r, g, b in self._STAR_COLORS:
            b_row = []
            p_row = []
            for lv in range(self._ALPHA_LEVELS):
                alpha = int(55 + 150 * (lv / (self._ALPHA_LEVELS - 1)))
                b_row.append(QBrush(QColor(r, g, b, alpha)))
                p_row.append(QPen(QColor(r, g, b, int(alpha * 0.65)), 0.9))
            self._star_brushes.append(tuple(b_row))
            self._glint_pens.append(tuple(p_row))

        # 预分配流星分段尾迹画笔（2 种粗细 × 5 种颜色 × 4 段渐变）与头部星芒贴图
        self._meteor_pens = []
        self._meteor_heads = []
        for r, g, b in self._METEOR_COLORS:
            size_variants = []
            for base_w in (1.9, 2.7):
                segs = (
                    QPen(QColor(255, 255, 255, 245), base_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap),
                    QPen(QColor(r, g, b, 205), base_w * 0.92, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap),
                    QPen(QColor(r, g, b, 115), base_w * 0.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap),
                    QPen(QColor(r, g, b, 42), base_w * 0.38, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap),
                )
                size_variants.append(segs)
            self._meteor_pens.append(tuple(size_variants))
            self._meteor_heads.append(self._make_meteor_head_pixmap(r, g, b))

        # 星星数据（列表存储比字典更省内存）
        self._stars = [
            [
                random.random(),                     # 0: rx
                random.random(),                     # 1: ry
                random.uniform(1.3, 2.6),            # 2: radius
                random.uniform(0.0, math.tau),       # 3: phase
                random.uniform(0.04, 0.10),          # 4: phase speed
                random.randrange(len(self._STAR_COLORS)),  # 5: color_idx
                random.random() < 0.28,              # 6: glint
            ]
            for _ in range(star_count)
        ]

        # 流星池
        self._meteors = []
        for _ in range(meteor_count):
            m = self._create_meteor(initial=True)
            m[9] = random.randint(0, 50)
            self._meteors.append(m)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(self._interval_ms)

    @staticmethod
    def _make_meteor_head_pixmap(r: int, g: int, b: int) -> QPixmap:
        dpr = 2.0
        logical = 24
        pm = QPixmap(int(logical * dpr), int(logical * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        center = logical / 2.0
        rad = QRadialGradient(center, center, center - 1.0)
        rad.setColorAt(0.0, QColor(255, 255, 255, 245))
        rad.setColorAt(0.35, QColor(r, g, b, 150))
        rad.setColorAt(1.0, QColor(r, g, b, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(rad))
        p.drawEllipse(1, 1, logical - 2, logical - 2)
        p.end()
        return pm

    def _rebuild_bg_cache(self, w: int, h: int, dpr: float):
        pm = QPixmap(max(1, int(w * dpr)), max(1, int(h * dpr)))
        pm.setDevicePixelRatio(dpr)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        fw, fh = float(w), float(h)
        bg_grad = QLinearGradient(0.0, 0.0, fw, fh)
        bg_grad.setColorAt(0.0, QColor(237, 246, 255))
        bg_grad.setColorAt(0.5, QColor(232, 241, 255))
        bg_grad.setColorAt(1.0, QColor(242, 236, 255))
        p.fillRect(0, 0, w, h, bg_grad)

        aurora_orbs = (
            (fw * 0.20, fh * 0.22, fw * 0.42, QColor(125, 211, 252, 74)),
            (fw * 0.80, fh * 0.76, fw * 0.46, QColor(196, 181, 253, 70)),
            (fw * 0.58, fh * 0.16, fw * 0.34, QColor(167, 243, 208, 54)),
            (fw * 0.28, fh * 0.82, fw * 0.32, QColor(251, 207, 232, 48)),
        )
        p.setPen(Qt.PenStyle.NoPen)
        for cx, cy, radius, col in aurora_orbs:
            rad = QRadialGradient(cx, cy, radius)
            rad.setColorAt(0.0, col)
            rad.setColorAt(1.0, QColor(col.red(), col.green(), col.blue(), 0))
            p.setBrush(QBrush(rad))
            p.drawEllipse(QPointF(cx, cy), radius, radius)

        p.end()
        self._bg_cache = pm
        self._bg_cache_key = (w, h, dpr)

    def _create_meteor(self, initial=False):
        w = max(self.width(), 1170)
        h = max(self.height(), 796)
        start_x = random.uniform(w * 0.15, w * 1.15)
        start_y = random.uniform(-h * 0.12, h * 0.45)
        angle = math.radians(random.uniform(140, 152))
        speed = random.uniform(8.5, 15.0)
        vx = math.cos(angle) * speed
        vy = math.sin(angle) * speed
        length = random.uniform(110.0, 210.0)
        dx = -(vx / speed) * length
        dy = -(vy / speed) * length
        return [
            start_x,                                  # 0: x
            start_y,                                  # 1: y
            vx,                                       # 2: vx
            vy,                                       # 3: vy
            dx,                                       # 4: tail_dx
            dy,                                       # 5: tail_dy
            0.0,                                      # 6: life
            random.uniform(36.0, 72.0),               # 7: max_life
            random.randrange(len(self._METEOR_COLORS)),  # 8: color_idx
            0 if initial else random.randint(10, 55), # 9: delay
            random.randrange(2),                      # 10: size_idx
        ]

    def set_paused(self, paused: bool):
        if self._paused == paused:
            return
        self._paused = paused
        if paused:
            self._timer.stop()
        else:
            if not self._timer.isActive():
                self._timer.start(self._interval_ms)

    def _tick(self):
        if self._paused or not self.isVisible():
            return
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return

        for s in self._stars:
            s[3] += s[4]

        for i, m in enumerate(self._meteors):
            if m[9] > 0:
                m[9] -= 1
                continue
            m[0] += m[2]
            m[1] += m[3]
            m[6] += 1.0
            if m[6] >= m[7] or m[0] < -240.0 or m[1] > h + 240.0:
                self._meteors[i] = self._create_meteor(initial=False)

        self.update()

    def paintEvent(self, _event):
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return

        dpr = float(self.devicePixelRatioF())
        if self._bg_cache is None or self._bg_cache_key != (w, h, dpr):
            self._rebuild_bg_cache(w, h, dpr)

        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

            # 1) 离屏缓存背景直接贴图
            painter.drawPixmap(0, 0, self._bg_cache)

            # 2) 零分配绘制闪烁繁星
            max_lv = self._ALPHA_LEVELS - 1
            no_pen = Qt.PenStyle.NoPen
            star_brushes = self._star_brushes
            glint_pens = self._glint_pens
            for s in self._stars:
                sx = int(s[0] * w)
                sy = int(s[1] * h)
                lv = int((0.5 + 0.5 * math.sin(s[3])) * max_lv)
                cidx = s[5]
                rad = int(s[2])
                diam = max(2, int(s[2] * 2.0))

                painter.setPen(no_pen)
                painter.setBrush(star_brushes[cidx][lv])
                painter.drawEllipse(sx - rad, sy - rad, diam, diam)

                if s[6] and lv >= 9:
                    gl = int(s[2] * 3.5)
                    painter.setPen(glint_pens[cidx][lv])
                    painter.drawLine(sx - gl, sy, sx + gl, sy)
                    painter.drawLine(sx, sy - gl, sx, sy + gl)

            # 3) 零分配绘制幻彩流星（预分配分段尾迹画笔 + 头部发光贴图）
            meteor_pens = self._meteor_pens
            meteor_heads = self._meteor_heads
            for m in self._meteors:
                if m[9] > 0:
                    continue
                prog = m[6] / m[7]
                if prog < 0.15:
                    fade = prog / 0.15
                elif prog > 0.65:
                    fade = max(0.0, (1.0 - prog) / 0.35)
                else:
                    fade = 1.0
                if fade <= 0.02:
                    continue

                hx, hy = m[0], m[1]
                dx, dy = m[4], m[5]
                pens = meteor_pens[m[8]][m[10]]

                painter.setOpacity(fade)
                # 从尾到头绘制 4 段渐亮变粗尾迹
                painter.setPen(pens[3])
                painter.drawLine(int(hx + dx * 0.68), int(hy + dy * 0.68), int(hx + dx), int(hy + dy))
                painter.setPen(pens[2])
                painter.drawLine(int(hx + dx * 0.40), int(hy + dy * 0.40), int(hx + dx * 0.70), int(hy + dy * 0.70))
                painter.setPen(pens[1])
                painter.drawLine(int(hx + dx * 0.14), int(hy + dy * 0.14), int(hx + dx * 0.42), int(hy + dy * 0.42))
                painter.setPen(pens[0])
                painter.drawLine(int(hx), int(hy), int(hx + dx * 0.16), int(hy + dy * 0.16))

                # 头部星芒光晕贴图（逻辑 24x24，偏移 12）
                painter.drawPixmap(int(hx - 12.0), int(hy - 12.0), meteor_heads[m[8]])

            painter.setOpacity(1.0)
        finally:
            painter.end()


# =========================================================
# 3. 组合框下拉面板「极光滑行胶囊 + 扫光 + 微位移」动效
# =========================================================
class AuroraComboItemDelegate(QStyledItemDelegate):
    def __init__(self, combo: QComboBox, list_view: "AuroraComboListView"):
        super().__init__(list_view)
        self._combo = combo
        self._view = list_view

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:
        sz = super().sizeHint(option, index)
        return QSize(sz.width(), 36)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        rect = QRectF(option.rect)
        row = index.row()
        is_current = (row == self._combo.currentIndex())
        is_hovered = (row == self._view.hover_row)
        shift = self._view.get_row_shift(row)

        if is_current and not is_hovered:
            pill = rect.adjusted(4.0, 2.0, -4.0, -2.0)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(224, 242, 254, 180))
            painter.drawRoundedRect(pill, 7.0, 7.0)

        if is_current:
            dot_x = rect.left() + 14.0 + shift
            dot_y = rect.center().y()
            dot_col = QColor(255, 255, 255) if is_hovered else QColor(14, 165, 233)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(dot_col)
            painter.drawEllipse(QPointF(dot_x, dot_y), 3.1, 3.1)

        font = QFont(option.font)
        font.setPointSize(13)
        if is_hovered or is_current:
            font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)

        text_col = (
            QColor(255, 255, 255)
            if is_hovered
            else (QColor(2, 132, 199) if is_current else QColor(51, 65, 85))
        )
        painter.setPen(text_col)

        left_pad = (25.0 if is_current else 13.0) + shift
        text_rect = QRectF(
            rect.left() + left_pad,
            rect.top(),
            rect.width() - left_pad - 28.0,
            rect.height(),
        )
        painter.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            str(index.data() or ""),
        )

        if is_current:
            cx = rect.right() - 16.0
            cy = rect.center().y()
            check_col = QColor(255, 255, 255) if is_hovered else QColor(14, 165, 233)
            pen = QPen(
                check_col,
                2.0,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
            painter.setPen(pen)
            path = QPainterPath()
            path.moveTo(cx - 4.2, cy + 0.2)
            path.lineTo(cx - 1.2, cy + 3.2)
            path.lineTo(cx + 4.5, cy - 3.0)
            painter.drawPath(path)

        painter.restore()


class AuroraComboListView(QListView):
    def __init__(self, combo: QComboBox):
        super().__init__(combo)
        self._combo = combo
        self.hover_row = -1
        self._pill_y = -1.0
        self._pill_h = 32.0
        self._pill_target_y = -1.0
        self._pill_alpha = 0.0
        self._shimmer_pos = -1.0
        self._row_shifts = {}
        self._fade_anim = None

        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setUniformItemSizes(True)
        self.setSpacing(2)
        self.setObjectName("auroraComboPopup")
        self.setStyleSheet(
            "QListView#auroraComboPopup {"
            "  background-color: rgba(255, 255, 255, 248);"
            "  border: 1.5px solid rgba(56, 189, 248, 0.82);"
            "  border-radius: 10px;"
            "  padding: 5px;"
            "  outline: none;"
            "}"
        )
        self.viewport().setAutoFillBackground(False)
        self.viewport().setStyleSheet("background: transparent; border: none;")

        self._delegate = AuroraComboItemDelegate(combo, self)
        self.setItemDelegate(self._delegate)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def get_row_shift(self, row: int) -> float:
        return self._row_shifts.get(row, 0.0)

    def _ensure_timer(self):
        if not self._timer.isActive():
            self._timer.start(16)

    def _move_pill_to_row(self, row: int, immediate: bool = False):
        if row < 0 or self.model() is None:
            return
        idx = self.model().index(row, 0)
        r = self.visualRect(idx)
        if not r.isValid():
            return
        target_y = float(r.y() + 2)
        self._pill_h = max(24.0, float(r.height() - 4))
        self._pill_target_y = target_y
        if immediate or self._pill_y < 0.0:
            self._pill_y = target_y
            self._pill_alpha = 1.0
        self._shimmer_pos = -0.35
        self._ensure_timer()

    def showEvent(self, event):
        super().showEvent(event)
        cur = self._combo.currentIndex()
        self.hover_row = cur
        self._row_shifts = {cur: 4.0} if cur >= 0 else {}
        QTimer.singleShot(0, lambda c=cur: self._move_pill_to_row(c, immediate=True))

        popup_win = self.window()
        if popup_win is not None and popup_win is not self._combo.window():
            popup_win.setWindowOpacity(0.0)
            anim = QPropertyAnimation(popup_win, b"windowOpacity", self)
            anim.setDuration(150)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            anim.start()
            self._fade_anim = anim

    def hideEvent(self, event):
        self._timer.stop()
        self._shimmer_pos = -1.0
        super().hideEvent(event)

    def currentChanged(self, current, previous):
        super().currentChanged(current, previous)
        if self.isVisible() and current.isValid() and current.row() != self.hover_row:
            self.hover_row = current.row()
            self._move_pill_to_row(self.hover_row, immediate=False)

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        idx = self.indexAt(pos)
        if idx.isValid():
            row = idx.row()
            if row != self.hover_row:
                self.hover_row = row
                self._move_pill_to_row(row, immediate=False)
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self.hover_row = -1
        self._ensure_timer()
        super().leaveEvent(event)

    def _tick(self):
        active = False

        if self.hover_row >= 0:
            if self._pill_alpha < 0.99:
                self._pill_alpha = min(1.0, self._pill_alpha + 0.16)
                active = True
            diff = self._pill_target_y - self._pill_y
            if abs(diff) > 0.35:
                self._pill_y += diff * 0.28
                active = True
            else:
                self._pill_y = self._pill_target_y
        else:
            if self._pill_alpha > 0.02:
                self._pill_alpha = max(0.0, self._pill_alpha - 0.14)
                active = True
            else:
                self._pill_alpha = 0.0

        if self._shimmer_pos >= -0.4:
            self._shimmer_pos += 0.065
            if self._shimmer_pos > 1.45:
                self._shimmer_pos = -1.0
            else:
                active = True

        rows = set(self._row_shifts.keys())
        if self.hover_row >= 0:
            rows.add(self.hover_row)
        for row in list(rows):
            target = 5.0 if row == self.hover_row else 0.0
            cur = self._row_shifts.get(row, 0.0)
            d = target - cur
            if abs(d) > 0.15:
                self._row_shifts[row] = cur + d * 0.25
                active = True
            elif target == 0.0:
                self._row_shifts.pop(row, None)
            else:
                self._row_shifts[row] = target

        self.viewport().update()
        if not active:
            self._timer.stop()

    def paintEvent(self, _event):
        if self._pill_alpha > 0.01 and self._pill_y >= 0.0:
            painter = QPainter(self.viewport())
            try:
                painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                vw = float(self.viewport().width())
                pill_rect = QRectF(4.0, self._pill_y, max(10.0, vw - 8.0), self._pill_h)

                alpha = int(245 * self._pill_alpha)
                grad = QLinearGradient(pill_rect.left(), 0.0, pill_rect.right(), 0.0)
                grad.setColorAt(0.0, QColor(14, 165, 233, alpha))
                grad.setColorAt(0.58, QColor(59, 130, 246, alpha))
                grad.setColorAt(1.0, QColor(129, 140, 248, alpha))

                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(grad))
                painter.drawRoundedRect(pill_rect, 7.0, 7.0)

                if self._shimmer_pos >= -0.4:
                    clip = QPainterPath()
                    clip.addRoundedRect(pill_rect, 7.0, 7.0)
                    painter.setClipPath(clip)
                    cx = pill_rect.left() + pill_rect.width() * self._shimmer_pos
                    band = max(35.0, pill_rect.width() * 0.28)
                    shimmer = QLinearGradient(cx - band, pill_rect.top(), cx + band, pill_rect.bottom())
                    shimmer.setColorAt(0.0, QColor(255, 255, 255, 0))
                    shimmer.setColorAt(0.5, QColor(255, 255, 255, int(98 * self._pill_alpha)))
                    shimmer.setColorAt(1.0, QColor(255, 255, 255, 0))
                    painter.fillRect(pill_rect, QBrush(shimmer))
            finally:
                painter.end()

        super().paintEvent(_event)


def _upgrade_combobox(combo: QComboBox) -> AuroraComboListView:
    list_view = AuroraComboListView(combo)
    combo.setView(list_view)
    combo.setMaxVisibleItems(8)

    container = list_view.parentWidget()
    if container is not None:
        container.setWindowFlags(
            Qt.WindowType.Popup
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        container.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        container.setStyleSheet("background: transparent; border: none;")

    return list_view


# =========================================================
# 4. 顶部 Tab 弹性流光滑动指示条
# =========================================================
class SlidingTabBarFX(QWidget):
    def __init__(self, tab_widget: QTabWidget):
        tab_bar = tab_widget.tabBar()
        super().__init__(tab_bar)
        self._tab_widget = tab_widget
        self._tab_bar = tab_bar

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

        self._cur_x = 0.0
        self._cur_w = 0.0
        self._vel_x = 0.0
        self._vel_w = 0.0
        self._target_x = 0.0
        self._target_w = 0.0
        self._initialized = False

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

        tab_bar.installEventFilter(self)
        tab_widget.currentChanged.connect(self._on_tab_changed)
        QTimer.singleShot(0, self._sync_immediate)

    def _get_target_rect(self):
        idx = self._tab_widget.currentIndex()
        if idx < 0 or idx >= self._tab_bar.count():
            return 0.0, 0.0
        r = self._tab_bar.tabRect(idx)
        return float(r.x() + 10), max(12.0, float(r.width() - 20))

    def _sync_immediate(self):
        if not _qt_is_valid(self) or not _qt_is_valid(self._tab_bar) or not _qt_is_valid(self._tab_widget):
            return
        self.setGeometry(self._tab_bar.rect())
        self.raise_()
        tx, tw = self._get_target_rect()
        if tw > 0:
            self._cur_x = self._target_x = tx
            self._cur_w = self._target_w = tw
            self._initialized = True
            self.update()

    def _on_tab_changed(self, _idx):
        if not _qt_is_valid(self) or not _qt_is_valid(self._tab_bar) or not _qt_is_valid(self._tab_widget):
            return
        self.setGeometry(self._tab_bar.rect())
        self.raise_()
        tx, tw = self._get_target_rect()
        if not self._initialized:
            self._cur_x, self._cur_w = tx, tw
            self._initialized = True
        self._target_x, self._target_w = tx, tw
        if not self._timer.isActive():
            self._timer.start(16)

    def _tick(self):
        if not _qt_is_valid(self):
            return
        k = 0.22
        damping = 0.68
        self._vel_x = (self._vel_x + (self._target_x - self._cur_x) * k) * damping
        self._vel_w = (self._vel_w + (self._target_w - self._cur_w) * k) * damping
        self._cur_x += self._vel_x
        self._cur_w += self._vel_w

        if (
            abs(self._target_x - self._cur_x) < 0.35
            and abs(self._target_w - self._cur_w) < 0.35
            and abs(self._vel_x) < 0.15
            and abs(self._vel_w) < 0.15
        ):
            self._cur_x = self._target_x
            self._cur_w = self._target_w
            self._vel_x = self._vel_w = 0.0
            self._timer.stop()

        self.update()

    def eventFilter(self, obj, event):
        if obj is self._tab_bar and event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            QTimer.singleShot(0, self._sync_immediate)
        return super().eventFilter(obj, event)

    def paintEvent(self, _event):
        if not self._initialized or self._cur_w <= 2.0:
            return
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

            bar_h = 3.2
            y = float(self.height()) - bar_h - 0.5
            rect = QRectF(self._cur_x, y, self._cur_w, bar_h)

            glow_rect = QRectF(self._cur_x - 3.0, y - 2.0, self._cur_w + 6.0, bar_h + 3.0)
            glow_grad = QLinearGradient(glow_rect.left(), 0.0, glow_rect.right(), 0.0)
            glow_grad.setColorAt(0.0, QColor(56, 189, 248, 55))
            glow_grad.setColorAt(0.5, QColor(129, 140, 248, 65))
            glow_grad.setColorAt(1.0, QColor(192, 132, 252, 55))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(glow_grad))
            painter.drawRoundedRect(glow_rect, 3.0, 3.0)

            grad = QLinearGradient(rect.left(), 0.0, rect.right(), 0.0)
            grad.setColorAt(0.0, QColor(14, 165, 233))
            grad.setColorAt(0.55, QColor(99, 102, 241))
            grad.setColorAt(1.0, QColor(168, 85, 247))
            painter.setBrush(QBrush(grad))
            painter.drawRoundedRect(rect, 1.8, 1.8)
        finally:
            painter.end()


# =========================================================
# 5. 卡片「流体微光追踪」（自动镂空标题胶囊，不穿线）
# =========================================================
class CardSpotlightOverlay(QWidget):
    def __init__(self, card: QGroupBox):
        super().__init__(card)
        self._card = card
        self._pos = QPointF(-999.0, -999.0)
        self._intensity = 0.0
        self._active = False

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setGeometry(card.rect())
        self.raise_()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        card.installEventFilter(self)

    def update_from_global(self, global_pos: QPointF):
        if not self._card.isVisible():
            return
        local = self._card.mapFromGlobal(global_pos.toPoint())
        margin = 45
        inside = (
            -margin <= local.x() <= self._card.width() + margin
            and -margin <= local.y() <= self._card.height() + margin
        )
        if inside:
            self._pos = QPointF(float(local.x()), float(local.y()))
            self._active = True
            if not self._timer.isActive():
                self._timer.start(28)
            else:
                self.update()
        elif self._active:
            self._active = False
            if not self._timer.isActive():
                self._timer.start(28)

    def _tick(self):
        target = 1.0 if self._active else 0.0
        diff = target - self._intensity
        if abs(diff) < 0.02:
            self._intensity = target
            if not self._active:
                self._timer.stop()
        else:
            self._intensity += diff * 0.22
        self.update()

    def eventFilter(self, obj, event):
        if obj is self._card and event.type() == QEvent.Type.Resize:
            self.setGeometry(self._card.rect())
            self.raise_()
        return super().eventFilter(obj, event)

    def paintEvent(self, _event):
        if self._intensity <= 0.01:
            return
        w, h = float(self.width()), float(self.height())
        if w <= 20 or h <= 20:
            return

        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

            title = self._card.title()
            title_hole = QPainterPath()
            if title:
                fm = self._card.fontMetrics()
                tw = float(fm.horizontalAdvance(title)) + 28.0
                title_hole.addRoundedRect(QRectF(12.0, 0.0, tw, 28.0), 6.0, 6.0)

            box_rect = QRectF(0.8, 16.5, w - 1.6, h - 17.3)
            radius = 12.0
            clip = QPainterPath()
            clip.addRoundedRect(box_rect, radius, radius)
            if not title_hole.isEmpty():
                clip = clip.subtracted(title_hole)

            painter.save()
            painter.setClipPath(clip)
            surf_grad = QRadialGradient(self._pos, 155.0)
            surf_grad.setColorAt(0.0, QColor(56, 189, 248, int(24 * self._intensity)))
            surf_grad.setColorAt(0.55, QColor(129, 140, 248, int(10 * self._intensity)))
            surf_grad.setColorAt(1.0, QColor(56, 189, 248, 0))
            painter.fillRect(box_rect, QBrush(surf_grad))
            painter.restore()

            painter.save()
            if not title_hole.isEmpty():
                full_path = QPainterPath()
                full_path.addRect(QRectF(0.0, 0.0, w, h))
                painter.setClipPath(full_path.subtracted(title_hole))

            border_grad = QRadialGradient(self._pos, 170.0)
            border_grad.setColorAt(0.0, QColor(14, 165, 233, int(195 * self._intensity)))
            border_grad.setColorAt(0.45, QColor(129, 140, 248, int(105 * self._intensity)))
            border_grad.setColorAt(1.0, QColor(129, 140, 248, 0))

            painter.setPen(QPen(QBrush(border_grad), 1.8))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(box_rect, radius, radius)
            painter.restore()
        finally:
            painter.end()


# =========================================================
# 6. 输入框聚焦「中心展开流光能量条」
# =========================================================
class LineEditFocusFX(QWidget):
    def __init__(self, line_edit: QLineEdit):
        super().__init__(line_edit)
        self._edit = line_edit
        self._progress = 1.0 if line_edit.hasFocus() else 0.0
        self._focused = line_edit.hasFocus()

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setGeometry(line_edit.rect())
        self.raise_()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        line_edit.installEventFilter(self)

    def _tick(self):
        target = 1.0 if self._focused else 0.0
        diff = target - self._progress
        if abs(diff) < 0.015:
            self._progress = target
            self._timer.stop()
        else:
            self._progress += diff * 0.22
        self.update()

    def eventFilter(self, obj, event):
        if obj is self._edit:
            etype = event.type()
            if etype == QEvent.Type.Resize:
                self.setGeometry(self._edit.rect())
            elif etype == QEvent.Type.FocusIn:
                self._focused = True
                if not self._timer.isActive():
                    self._timer.start(16)
            elif etype == QEvent.Type.FocusOut:
                self._focused = False
                if not self._timer.isActive():
                    self._timer.start(16)
        return super().eventFilter(obj, event)

    def paintEvent(self, _event):
        if self._progress <= 0.01:
            return
        w, h = float(self.width()), float(self.height())
        if w <= 12 or h <= 8:
            return

        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

            clip = QPainterPath()
            clip.addRoundedRect(QRectF(self.rect()), 8.0, 8.0)
            painter.setClipPath(clip)

            half = (w / 2.0) * self._progress
            bar_rect = QRectF(w / 2.0 - half, h - 2.6, half * 2.0, 2.6)
            grad = QLinearGradient(bar_rect.left(), 0.0, bar_rect.right(), 0.0)
            grad.setColorAt(0.0, QColor(56, 189, 248))
            grad.setColorAt(0.5, QColor(99, 102, 241))
            grad.setColorAt(1.0, QColor(244, 114, 182))

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(grad))
            painter.drawRect(bar_rect)
        finally:
            painter.end()


# =========================================================
# 7. 全局点击微星尘粒子层（按需运行，空闲 0% CPU）
# =========================================================
class ClickSparkleOverlay(QWidget):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._particles = []
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def burst(self, pos: QPointF):
        palette = (
            (14, 165, 233),
            (99, 102, 241),
            (244, 114, 182),
            (45, 212, 191),
        )
        count = 8
        for i in range(count):
            ang = (math.tau / count) * i + random.uniform(-0.28, 0.28)
            spd = random.uniform(1.8, 4.2)
            self._particles.append([
                pos.x(),
                pos.y(),
                math.cos(ang) * spd,
                math.sin(ang) * spd - 0.6,
                random.uniform(1.8, 3.2),
                1.0,
                random.uniform(0.036, 0.056),
                random.choice(palette),
                i % 2 == 0,
            ])
        self.raise_()
        if not self._timer.isActive():
            self._timer.start(20)

    def _tick(self):
        alive = []
        for p in self._particles:
            p[0] += p[2]
            p[1] += p[3]
            p[2] *= 0.92
            p[3] = p[3] * 0.92 + 0.06
            p[5] -= p[6]
            if p[5] > 0.02:
                alive.append(p)
        self._particles = alive
        self.update()
        if not self._particles:
            self._timer.stop()

    def paintEvent(self, _event):
        if not self._particles:
            return
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            for p in self._particles:
                r, g, b = p[7]
                alpha = max(0, min(255, int(235 * p[5])))
                sz = p[4] * (0.45 + 0.55 * p[5])
                x, y = int(p[0]), int(p[1])

                if p[8]:
                    arm = int(sz * 1.9)
                    painter.setPen(QPen(QColor(r, g, b, alpha), 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    painter.drawLine(x - arm, y, x + arm, y)
                    painter.drawLine(x, y - arm, x, y + arm)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QColor(255, 255, 255, alpha))
                    c_sz = max(1, int(sz * 0.9))
                    painter.drawEllipse(x - c_sz // 2, y - c_sz // 2, c_sz, c_sz)
                else:
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QColor(r, g, b, alpha))
                    d = max(2, int(sz * 2.0))
                    painter.drawEllipse(x - d // 2, y - d // 2, d, d)
        finally:
            painter.end()


# =========================================================
# 8. 顶部「灵动岛」毛玻璃 Toast 胶囊提示
# =========================================================
class FloatingToast(QWidget):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._text = ""
        self._dot_color = QColor(14, 165, 233)
        self._alpha = 0.0
        self._y = -40.0
        self._phase = "idle"
        self._hold_frames = 0

        self._font = QFont("PingFang SC", 13)
        self._font.setWeight(QFont.Weight.DemiBold)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.hide()

    def show_message(self, text: str, dot_color: QColor = QColor(14, 165, 233)):
        parent = self.parentWidget()
        if not parent or not parent.isVisible():
            return
        self._text = text
        self._dot_color = dot_color
        self._phase = "in"
        self._hold_frames = 80

        self.setFont(self._font)
        fm = self.fontMetrics()
        w = max(130, fm.horizontalAdvance(text) + 54)
        h = 38
        self.resize(w, h)
        self._y = -32.0
        self._alpha = 0.0
        self._reposition()
        self.raise_()
        self.show()
        if not self._timer.isActive():
            self._timer.start(18)

    def _reposition(self):
        parent = self.parentWidget()
        if not parent:
            return
        x = (parent.width() - self.width()) // 2
        self.move(x, int(self._y))

    def _tick(self):
        if self._phase == "in":
            self._y += (14.0 - self._y) * 0.24
            self._alpha = min(1.0, self._alpha + 0.12)
            if abs(14.0 - self._y) < 0.6 and self._alpha >= 0.98:
                self._y = 14.0
                self._alpha = 1.0
                self._phase = "hold"
        elif self._phase == "hold":
            self._hold_frames -= 1
            if self._hold_frames <= 0:
                self._phase = "out"
        elif self._phase == "out":
            self._y -= 1.6
            self._alpha = max(0.0, self._alpha - 0.08)
            if self._alpha <= 0.01:
                self._phase = "idle"
                self._timer.stop()
                self.hide()
                return

        self._reposition()
        self.update()

    def paintEvent(self, _event):
        if self._alpha <= 0.01:
            return
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setOpacity(self._alpha)

            rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
            radius = rect.height() / 2.0

            bg = QLinearGradient(0.0, 0.0, self.width(), 0.0)
            bg.setColorAt(0.0, QColor(255, 255, 255, 238))
            bg.setColorAt(1.0, QColor(240, 249, 255, 238))
            painter.setBrush(QBrush(bg))
            painter.setPen(QPen(QColor(125, 211, 252, 185), 1.3))
            painter.drawRoundedRect(rect, radius, radius)

            dot_x = 19.0
            dot_y = self.height() / 2.0
            halo = QRadialGradient(dot_x, dot_y, 8.0)
            halo.setColorAt(0.0, QColor(self._dot_color.red(), self._dot_color.green(), self._dot_color.blue(), 110))
            halo.setColorAt(1.0, QColor(self._dot_color.red(), self._dot_color.green(), self._dot_color.blue(), 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(halo))
            painter.drawEllipse(QPointF(dot_x, dot_y), 8.0, 8.0)
            painter.setBrush(self._dot_color)
            painter.drawEllipse(QPointF(dot_x, dot_y), 4.2, 4.2)

            painter.setFont(self._font)
            painter.setPen(QColor(30, 41, 59))
            text_rect = QRectF(32.0, 0.0, self.width() - 46.0, float(self.height()))
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self._text)
        finally:
            painter.end()


# =========================================================
# 9. 圆形头像炫彩悬浮动效组件（支持全局休眠）
# =========================================================
def _load_avatar_pixmap(raw_stylesheet: str) -> QPixmap:
    match = re.search(r"url\(\s*['\"]?([^)'\"]+)['\"]?\s*\)", raw_stylesheet or "")
    if not match:
        return QPixmap()

    res_url = match.group(1).strip()
    rel_path = re.sub(r"^:/[^/]+/", "", res_url)
    base_dirs = [os.getcwd()]
    if hasattr(sys, "_MEIPASS"):
        base_dirs.append(getattr(sys, "_MEIPASS"))
    base_dirs.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    root_no_ext, _ = os.path.splitext(rel_path)
    candidate_rels = [rel_path, f"{root_no_ext}.png", f"{root_no_ext}.jpg", f"{root_no_ext}.jpeg"]
    for bdir in base_dirs:
        for crel in candidate_rels:
            full_path = os.path.join(bdir, crel)
            if os.path.isfile(full_path):
                pm = QPixmap(full_path)
                if not pm.isNull():
                    return pm

    return QPixmap(res_url)


class CircularAvatarFX(QWidget):
    def __init__(self, target: QWidget, size: int, pixmap: QPixmap, breathing: bool = True):
        super().__init__(target)
        self._target = target
        self._size = size
        self._pixmap = pixmap
        self._external_paused = False

        self._hovered = False
        self._hover_t = 0.0
        self._ring_angle = 0.0
        self._shimmer_pos = -1.0
        self._click_pulse = 0.0
        self._sparkles = [(0.65, 0.0), (2.25, 1.8), (3.90, 3.4), (5.35, 4.9)]

        target.setFixedSize(size, size)
        target.setStyleSheet("background: transparent; border: none;")
        target.setCursor(Qt.CursorShape.PointingHandCursor)

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setGeometry(0, 0, size, size)
        self.show()
        self.raise_()

        self._shadow = QGraphicsDropShadowEffect(target)
        self._shadow.setOffset(0, 4)
        self._shadow.setColor(QColor(56, 189, 248, 125))
        self._shadow.setBlurRadius(12)
        target.setGraphicsEffect(self._shadow)

        self._glow_anim = QPropertyAnimation(self._shadow, b"blurRadius", self)
        self._glow_anim.setDuration(260)
        self._glow_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._breath_group = None
        if breathing:
            g1 = QPropertyAnimation(self._shadow, b"blurRadius")
            g1.setDuration(2200)
            g1.setStartValue(10.0)
            g1.setEndValue(20.0)
            g1.setEasingCurve(QEasingCurve.Type.InOutSine)

            g2 = QPropertyAnimation(self._shadow, b"blurRadius")
            g2.setDuration(2200)
            g2.setStartValue(20.0)
            g2.setEndValue(10.0)
            g2.setEasingCurve(QEasingCurve.Type.InOutSine)

            self._breath_group = QSequentialAnimationGroup(self)
            self._breath_group.addAnimation(g1)
            self._breath_group.addAnimation(g2)
            self._breath_group.setLoopCount(-1)
            self._breath_group.start()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        target.installEventFilter(self)

    def _pause_breath(self):
        if self._breath_group and self._breath_group.state() == QAbstractAnimation.State.Running:
            self._breath_group.pause()

    def _resume_breath(self):
        if self._breath_group and self._breath_group.state() == QAbstractAnimation.State.Paused:
            self._breath_group.resume()

    def set_paused(self, paused: bool):
        self._external_paused = paused
        if paused:
            self._timer.stop()
            self._pause_breath()
        else:
            if not self._hovered:
                self._resume_breath()
            if self._hovered or self._hover_t > 0.01:
                self._ensure_timer()

    def _ensure_timer(self):
        if not self._external_paused and not self._timer.isActive():
            self._timer.start(20)

    def eventFilter(self, obj, event):
        if obj is self._target:
            etype = event.type()
            if etype == QEvent.Type.Resize:
                self.setGeometry(self._target.rect())
            elif etype == QEvent.Type.Enter:
                self._hovered = True
                self._shimmer_pos = -0.35
                self._ensure_timer()
                self._pause_breath()
                self._shadow.setColor(QColor(99, 102, 241, 165))
                self._glow_anim.stop()
                self._glow_anim.setStartValue(self._shadow.blurRadius())
                self._glow_anim.setEndValue(28.0)
                self._glow_anim.start()
            elif etype == QEvent.Type.Leave:
                self._hovered = False
                self._ensure_timer()
                self._shadow.setColor(QColor(56, 189, 248, 125))
                self._glow_anim.stop()
                if self._breath_group and not self._external_paused:
                    self._resume_breath()
                else:
                    self._glow_anim.setStartValue(self._shadow.blurRadius())
                    self._glow_anim.setEndValue(10.0)
                    self._glow_anim.start()
            elif etype == QEvent.Type.MouseButtonPress:
                self._click_pulse = 1.0
                self._shimmer_pos = -0.35
                self._ensure_timer()
        return super().eventFilter(obj, event)

    def _tick(self):
        active = False

        target_t = 1.0 if self._hovered else 0.0
        diff = target_t - self._hover_t
        if abs(diff) > 0.008:
            self._hover_t += diff * 0.16
            active = True
        else:
            self._hover_t = target_t

        if self._hover_t > 0.01:
            self._ring_angle = (self._ring_angle - 4.5) % 360.0
            self._sparkles = [(ang, ph + 0.14) for ang, ph in self._sparkles]
            active = True

        if self._shimmer_pos >= -0.4:
            self._shimmer_pos += 0.06
            if self._shimmer_pos > 1.45:
                self._shimmer_pos = -1.0
            else:
                active = True

        if self._click_pulse > 0.01:
            self._click_pulse *= 0.85
            if self._click_pulse <= 0.02:
                self._click_pulse = 0.0
            else:
                active = True

        self.update()
        if not active:
            self._timer.stop()

    def paintEvent(self, _event):
        w, h = float(self.width()), float(self.height())
        if w <= 8 or h <= 8:
            return

        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

            cx, cy = w / 2.0, h / 2.0
            pad = 4.5
            outer_r = min(w, h) / 2.0 - pad
            inner_r = outer_r - 2.2

            clip_path = QPainterPath()
            clip_path.addEllipse(QPointF(cx, cy), inner_r, inner_r)

            painter.save()
            painter.setClipPath(clip_path)

            bg = QRadialGradient(cx, cy, inner_r)
            bg.setColorAt(0.0, QColor(255, 255, 255, 245))
            bg.setColorAt(1.0, QColor(224, 242, 254, 235))
            painter.fillPath(clip_path, QBrush(bg))

            if not self._pixmap.isNull():
                zoom = 1.0 + 0.12 * self._hover_t - 0.04 * self._click_pulse
                draw_side = inner_r * 2.0 * zoom
                pw, ph = float(self._pixmap.width()), float(self._pixmap.height())
                if pw > 0 and ph > 0:
                    ratio = max(draw_side / pw, draw_side / ph)
                    tw, th = pw * ratio, ph * ratio
                    painter.drawPixmap(
                        QRectF(cx - tw / 2.0, cy - th / 2.0, tw, th),
                        self._pixmap,
                        QRectF(0, 0, pw, ph)
                    )

            if self._shimmer_pos >= -0.4:
                sx = w * self._shimmer_pos
                band = max(24.0, w * 0.34)
                shimmer = QLinearGradient(sx - band, 0.0, sx + band, h)
                shimmer.setColorAt(0.0, QColor(255, 255, 255, 0))
                shimmer.setColorAt(0.5, QColor(255, 255, 255, 130))
                shimmer.setColorAt(1.0, QColor(255, 255, 255, 0))
                painter.fillRect(self.rect(), shimmer)

            if self._click_pulse > 0.01:
                r_pulse = inner_r * (1.25 - self._click_pulse * 0.85)
                alpha = int(170 * self._click_pulse)
                pulse_grad = QRadialGradient(cx, cy, max(1.0, r_pulse))
                pulse_grad.setColorAt(0.55, QColor(255, 255, 255, 0))
                pulse_grad.setColorAt(0.88, QColor(255, 255, 255, alpha))
                pulse_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(pulse_grad))
                painter.drawEllipse(QPointF(cx, cy), r_pulse, r_pulse)

            painter.restore()

            painter.setPen(QPen(QColor(96, 165, 250, 155), 2.2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(cx, cy), outer_r, outer_r)

            if self._hover_t > 0.01:
                ring_alpha = int(245 * self._hover_t)
                conic = QConicalGradient(cx, cy, self._ring_angle)
                conic.setColorAt(0.00, QColor(56, 189, 248, ring_alpha))
                conic.setColorAt(0.28, QColor(129, 140, 248, ring_alpha))
                conic.setColorAt(0.55, QColor(244, 114, 182, ring_alpha))
                conic.setColorAt(0.80, QColor(45, 212, 191, ring_alpha))
                conic.setColorAt(1.00, QColor(56, 189, 248, ring_alpha))

                painter.setPen(QPen(QBrush(conic), 2.8 + 0.8 * self._hover_t))
                painter.drawEllipse(QPointF(cx, cy), outer_r, outer_r)

                sparkle_r = outer_r + 0.5
                for ang, ph in self._sparkles:
                    twinkle = 0.5 + 0.5 * math.sin(ph)
                    s_alpha = int(235 * self._hover_t * twinkle)
                    if s_alpha < 25:
                        continue
                    sx = cx + math.cos(ang) * sparkle_r
                    sy = cy + math.sin(ang) * sparkle_r
                    arm = (3.2 if self._size >= 90 else 2.2) * (0.65 + 0.55 * twinkle)

                    painter.setPen(QPen(QColor(255, 255, 255, s_alpha), 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    painter.drawLine(QPointF(sx - arm, sy), QPointF(sx + arm, sy))
                    painter.drawLine(QPointF(sx, sy - arm), QPointF(sx, sy + arm))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QColor(186, 230, 253, s_alpha))
                    painter.drawEllipse(QPointF(sx, sy), 1.4, 1.4)
        finally:
            painter.end()


# =========================================================
# 10. 下拉框高清矢量旋转箭头
# =========================================================
class ComboArrowOverlay(QWidget):
    def __init__(self, combo: QComboBox):
        super().__init__(combo)
        self._combo = combo
        self._hovered = False
        self._angle = 0.0
        self._target_angle = 0.0

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setGeometry(combo.rect())
        self.raise_()

        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._tick)

        combo.installEventFilter(self)
        view = combo.view()
        if view is not None:
            view.installEventFilter(self)
            if view.window() is not None and view.window() is not view:
                view.window().installEventFilter(self)

    def _set_open(self, is_open: bool):
        self._target_angle = 180.0 if is_open else 0.0
        if not self._anim_timer.isActive():
            self._anim_timer.start(16)

    def _tick(self):
        diff = self._target_angle - self._angle
        if abs(diff) < 1.5:
            self._angle = self._target_angle
            self._anim_timer.stop()
        else:
            self._angle += diff * 0.28
        self.update()

    def eventFilter(self, obj, event):
        etype = event.type()
        if obj is getattr(self, "_combo", None):
            if etype == QEvent.Type.Resize:
                self.setGeometry(self._combo.rect())
            elif etype == QEvent.Type.Enter:
                self._hovered = True
                self.update()
            elif etype == QEvent.Type.Leave:
                self._hovered = False
                self.update()
        else:
            if etype == QEvent.Type.Show:
                self._set_open(True)
            elif etype == QEvent.Type.Hide:
                self._set_open(False)
        return super().eventFilter(obj, event)

    def paintEvent(self, _event):
        w, h = float(self.width()), float(self.height())
        if w <= 24 or h <= 10:
            return

        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

            cx = w - 17.0
            cy = h / 2.0

            pill_r = min(11.0, (h - 8.0) / 2.0)
            if pill_r > 4.0:
                bg_col = (
                    QColor(56, 189, 248, 42)
                    if (self._hovered or self._target_angle > 0)
                    else QColor(148, 163, 184, 24)
                )
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(bg_col)
                painter.drawEllipse(QPointF(cx, cy), pill_r, pill_r)

            painter.save()
            painter.translate(cx, cy)
            painter.rotate(self._angle)

            arrow_col = (
                QColor(2, 132, 199)
                if (self._hovered or self._target_angle > 0)
                else QColor(100, 116, 139)
            )
            pen = QPen(
                arrow_col,
                1.9,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin
            )
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)

            path = QPainterPath()
            path.moveTo(-4.2, -1.8)
            path.lineTo(0.0, 2.5)
            path.lineTo(4.2, -1.8)
            painter.drawPath(path)
            painter.restore()
        finally:
            painter.end()


# =========================================================
# 11. 左侧栏实时状态卡片 + 零分配脉冲灯 + 可休眠运行态极光边框
# =========================================================
class _PulseDot(QWidget):
    _STEPS = 20

    def __init__(self, color=QColor(14, 165, 233), parent=None):
        super().__init__(parent)
        self.setFixedSize(16, 16)
        self._step = 0
        self._paused = False
        self._core_brush = None
        self._ring_brushes = ()
        self.set_color(color)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(65)  # ~15 FPS，低开销且顺滑

    def set_color(self, color: QColor):
        r, g, b = color.red(), color.green(), color.blue()
        self._core_brush = QBrush(QColor(r, g, b))
        self._ring_brushes = tuple(
            QBrush(QColor(r, g, b, int((1.0 - i / self._STEPS) * 140)))
            for i in range(self._STEPS)
        )
        self.update()

    def set_paused(self, paused: bool):
        if self._paused == paused:
            return
        self._paused = paused
        if paused:
            self._timer.stop()
        elif not self._timer.isActive():
            self._timer.start(65)

    def _tick(self):
        if self._paused or not self.isVisible():
            return
        self._step = (self._step + 1) % self._STEPS
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setPen(Qt.PenStyle.NoPen)

            cx = self.width() // 2
            cy = self.height() // 2
            ring_r = int(3.5 + (self._step / self._STEPS) * 4.5)
            painter.setBrush(self._ring_brushes[self._step])
            painter.drawEllipse(cx - ring_r, cy - ring_r, ring_r * 2, ring_r * 2)

            painter.setBrush(self._core_brush)
            painter.drawEllipse(cx - 3, cy - 3, 7, 7)
        finally:
            painter.end()


class _RunningBorderOverlay(QWidget):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._running = False
        self._paused = False
        self._alpha = 0.0
        self._angle = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        parent.installEventFilter(self)

    def set_running(self, running: bool):
        self._running = running
        self.setGeometry(self.parentWidget().rect())
        self.raise_()
        if not self._paused and not self._timer.isActive():
            self._timer.start(40)

    def set_paused(self, paused: bool):
        self._paused = paused
        if paused:
            self._timer.stop()
        elif (self._running or self._alpha > 0.02) and not self._timer.isActive():
            self._timer.start(40)

    def _tick(self):
        if self._paused:
            return
        target = 1.0 if self._running else 0.0
        self._alpha += (target - self._alpha) * 0.16
        if self._alpha > 0.02:
            self._angle = (self._angle - 5.5) % 360.0
        elif not self._running:
            self._alpha = 0.0
            self._timer.stop()
        self.update()

    def eventFilter(self, obj, event):
        if obj is self.parentWidget() and event.type() == QEvent.Type.Resize:
            self.setGeometry(obj.rect())
        return super().eventFilter(obj, event)

    def paintEvent(self, _event):
        if self._alpha <= 0.01:
            return
        w, h = float(self.width()), float(self.height())
        if w <= 10 or h <= 10:
            return
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

            a_hi = int(230 * self._alpha)
            a_mid = int(110 * self._alpha)
            conic = QConicalGradient(w / 2.0, h / 2.0, self._angle)
            conic.setColorAt(0.00, QColor(16, 185, 129, a_hi))
            conic.setColorAt(0.20, QColor(56, 189, 248, a_hi))
            conic.setColorAt(0.45, QColor(16, 185, 129, 0))
            conic.setColorAt(0.75, QColor(45, 212, 191, a_mid))
            conic.setColorAt(1.00, QColor(16, 185, 129, a_hi))

            painter.setPen(QPen(QBrush(conic), 2.2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(1.1, 1.1, w - 2.2, h - 2.2), 12.0, 12.0)
        finally:
            painter.end()


class _SidebarStatusCard(QFrame):
    _STATUS_STYLE = {
        "idle":    (QColor(14, 165, 233), "#0284c7", "待命中",   False, "已进入待命状态"),
        "running": (QColor(16, 185, 129), "#059669", "运行中",   True,  "任务引擎已启动"),
        "paused":  (QColor(245, 158, 11), "#d97706", "已暂停",   False, "任务已暂停"),
        "stopped": (QColor(244, 63, 94),  "#e11d48", "已停止",   False, "任务已停止"),
        "done":    (QColor(59, 130, 246), "#2563eb", "全部完成", False, "全部任务执行完成"),
    }

    def __init__(self, window, toast: FloatingToast = None, parent=None):
        super().__init__(parent)
        self.setObjectName("sidebarStatusCard")
        self._toast = toast
        self._state = "idle"
        self._manual_block_until = 0.0
        self._disposed = False
        self._global_signal_conns = []
        self._border_fx = _RunningBorderOverlay(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 11, 12, 11)
        layout.setSpacing(8)

        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        self._dot = _PulseDot(QColor(14, 165, 233), self)
        self._status_lbl = QLabel("待命中", self)
        self._status_lbl.setStyleSheet("color: #0284c7; font-weight: bold; font-size: 13px;")
        top_row.addWidget(self._dot)
        top_row.addWidget(self._status_lbl)
        top_row.addStretch()
        layout.addLayout(top_row)

        divider = QFrame(self)
        divider.setObjectName("sidebarDivider")
        layout.addWidget(divider)

        self._val_mode = self._add_row(layout, "模式", "批量执行")
        self._val_thread = self._add_row(layout, "线程", "5")
        self._val_proxy = self._add_row(layout, "代理", "动态代理")

        self._bind_live_widgets(window)

    def set_paused(self, paused: bool):
        self._dot.set_paused(paused)
        self._border_fx.set_paused(paused)

    def _add_row(self, parent_layout: QVBoxLayout, key: str, default_val: str) -> QLabel:
        row = QHBoxLayout()
        row.setSpacing(4)
        k_lbl = QLabel(key, self)
        k_lbl.setStyleSheet("color: #64748b; font-size: 12px; font-weight: normal;")
        v_lbl = QLabel(default_val, self)
        v_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        v_lbl.setStyleSheet("color: #1e293b; font-size: 12px; font-weight: 600;")
        row.addWidget(k_lbl)
        row.addStretch()
        row.addWidget(v_lbl)
        parent_layout.addLayout(row)
        return v_lbl

    def _bind_live_widgets(self, window):
        btn_start = window.findChild(QPushButton, "pushButton_start")
        btn_stop = window.findChild(QPushButton, "pushButton_stop")
        btn_login = window.findChild(QPushButton, "pushButton_login")
        btn_logout = window.findChild(QPushButton, "pushButton_logout")
        if btn_start:
            btn_start.clicked.connect(lambda: self.set_status("running"))
        if btn_stop:
            btn_stop.clicked.connect(lambda: self.set_status("stopped"))
        if btn_login and self._toast:
            btn_login.clicked.connect(
                lambda: self._toast.show_message("正在连接接码平台...", QColor(14, 165, 233))
            )
        if btn_logout and self._toast:
            btn_logout.clicked.connect(
                lambda: self._toast.show_message("已注销接码账号", QColor(100, 116, 139))
            )

        action_bindings = [
            ("yanghao_start",   "running", "任务运行中"),
            ("yanghao_wait",    "paused",  "已暂停"),
            ("yanghao_recover", "running", "任务运行中"),
            ("yanghao_stop",    "stopped", "已停止"),
        ]
        for act_name, st, lbl_text in action_bindings:
            act = window.findChild(QAction, act_name)
            if act is not None:
                act.triggered.connect(
                    lambda _checked=False, s=st, t=lbl_text: self.set_status(s, t)
                )

        try:
            from core.yanghao_signals import yanghao_signals
            for sig_name in ("progress", "log"):
                sig = getattr(yanghao_signals, sig_name, None)
                if sig is not None:
                    sig.connect(
                        self._on_worker_activity,
                        Qt.ConnectionType.QueuedConnection,
                    )
                    self._global_signal_conns.append((sig, self._on_worker_activity))
        except Exception:
            pass

        cb_mode = window.findChild(QComboBox, "comboBox_workerType")
        if cb_mode:
            self._val_mode.setText(cb_mode.currentText() or "-")
            cb_mode.currentTextChanged.connect(lambda txt: self._val_mode.setText(txt or "-"))

        le_thread = window.findChild(QLineEdit, "lineEdit_register_thread")
        if le_thread:
            self._update_thread(le_thread.text())
            le_thread.textChanged.connect(self._update_thread)

        radios = [
            (window.findChild(QRadioButton, "radioButton_noproxy"), "直连"),
            (window.findChild(QRadioButton, "radioButton_Virtual_proxy"), "虚拟代理"),
            (window.findChild(QRadioButton, "radioButton_proxy"), "动态代理"),
        ]
        for rb, label in radios:
            if rb:
                if rb.isChecked():
                    self._val_proxy.setText(label)
                rb.toggled.connect(lambda checked, lb=label: self._val_proxy.setText(lb) if checked else None)

    def _update_thread(self, text: str):
        t = text.strip()
        self._val_thread.setText(f"{t} 并发" if t else "-")

    def dispose(self):
        if self._disposed:
            return
        self._disposed = True
        try:
            if _qt_is_valid(self):
                self.set_paused(True)
        except Exception:
            pass
        for sig, slot in self._global_signal_conns:
            try:
                sig.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
        self._global_signal_conns.clear()

    @Slot()
    def _on_worker_activity(self):
        if self._disposed or not _qt_is_valid(self) or not _qt_is_valid(self._dot):
            return
        if self._state != "running" and time.monotonic() >= self._manual_block_until:
            self.set_status("running", "任务运行中", show_toast=True)

    def set_status(self, state: str, text: str = None, show_toast: bool = True):
        if self._disposed or not _qt_is_valid(self) or not _qt_is_valid(self._dot):
            return
        color, hex_col, default_text, border_on, toast_msg = self._STATUS_STYLE.get(
            state, self._STATUS_STYLE["idle"]
        )
        self._state = state
        if state in ("paused", "stopped", "done"):
            self._manual_block_until = time.monotonic() + 2.0

        self._dot.set_color(color)
        self._status_lbl.setText(text or default_text)
        self._status_lbl.setStyleSheet(f"color: {hex_col}; font-weight: bold; font-size: 13px;")
        self._border_fx.set_running(border_on)

        if show_toast and self._toast:
            self._toast.show_message(text if (text and text != default_text) else toast_msg, color)


# =========================================================
# 12. 点击复制 QQ 事件过滤器
# =========================================================
class _CopyQQFilter(QObject):
    def __init__(self, label: QLabel, toast: FloatingToast = None):
        super().__init__(label)
        self._label = label
        self._toast = toast
        self._origin_text = label.text()
        self._reset_timer = QTimer(self)
        self._reset_timer.setSingleShot(True)
        self._reset_timer.timeout.connect(self._restore)

        label.setCursor(Qt.CursorShape.PointingHandCursor)
        label.setToolTip("点击一键复制 QQ")
        label.installEventFilter(self)

    def eventFilter(self, obj, event):
        if obj is self._label and event.type() == QEvent.Type.MouseButtonPress:
            digits = "".join(re.findall(r"\d+", self._origin_text))
            target = digits if digits else self._origin_text
            QApplication.clipboard().setText(target)
            self._label.setText("✓ 已复制 QQ")
            self._reset_timer.start(1400)
            if self._toast:
                self._toast.show_message(f"已复制 QQ：{target}", QColor(14, 165, 233))
            return True
        return super().eventFilter(obj, event)

    def _restore(self):
        self._label.setText(self._origin_text)


# =========================================================
# 13. 按钮动态特效层（点击水波纹 + 悬停流光 + 可休眠呼吸光晕）
# =========================================================
class ButtonFXOverlay(QWidget):
    def __init__(self, button: QPushButton, glow_color: QColor, breathing: bool = False):
        super().__init__(button)
        self._btn = button
        self._hovered = False
        self._external_paused = False
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setGeometry(button.rect())
        self.raise_()

        self._ripples = []
        self._shimmer_pos = -1.0

        self._shadow = QGraphicsDropShadowEffect(button)
        self._shadow.setOffset(0, 3)
        self._shadow.setColor(glow_color)
        self._shadow.setBlurRadius(12 if breathing else 6)
        button.setGraphicsEffect(self._shadow)

        self._glow_anim = QPropertyAnimation(self._shadow, b"blurRadius", self)
        self._glow_anim.setDuration(220)
        self._glow_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._breath_group = None
        if breathing:
            a1 = QPropertyAnimation(self._shadow, b"blurRadius")
            a1.setDuration(1800)
            a1.setStartValue(10.0)
            a1.setEndValue(24.0)
            a1.setEasingCurve(QEasingCurve.Type.InOutSine)

            a2 = QPropertyAnimation(self._shadow, b"blurRadius")
            a2.setDuration(1800)
            a2.setStartValue(24.0)
            a2.setEndValue(10.0)
            a2.setEasingCurve(QEasingCurve.Type.InOutSine)

            self._breath_group = QSequentialAnimationGroup(self)
            self._breath_group.addAnimation(a1)
            self._breath_group.addAnimation(a2)
            self._breath_group.setLoopCount(-1)
            self._breath_group.start()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        button.installEventFilter(self)

    def _pause_breath(self):
        if self._breath_group and self._breath_group.state() == QAbstractAnimation.State.Running:
            self._breath_group.pause()

    def _resume_breath(self):
        if self._breath_group and self._breath_group.state() == QAbstractAnimation.State.Paused:
            self._breath_group.resume()

    def set_paused(self, paused: bool):
        self._external_paused = paused
        if paused:
            self._timer.stop()
            self._pause_breath()
        else:
            if not self._hovered:
                self._resume_breath()

    def _ensure_timer(self):
        if not self._external_paused and not self._timer.isActive():
            self._timer.start(18)

    def eventFilter(self, obj, event):
        if obj is self._btn:
            etype = event.type()
            if etype == QEvent.Type.Resize:
                self.setGeometry(self._btn.rect())
            elif etype == QEvent.Type.Enter:
                self._hovered = True
                self._shimmer_pos = -0.35
                self._ensure_timer()
                self._pause_breath()
                self._glow_anim.stop()
                self._glow_anim.setStartValue(self._shadow.blurRadius())
                self._glow_anim.setEndValue(24.0)
                self._glow_anim.start()
            elif etype == QEvent.Type.Leave:
                self._hovered = False
                self._glow_anim.stop()
                if self._breath_group and not self._external_paused:
                    self._resume_breath()
                else:
                    self._glow_anim.setStartValue(self._shadow.blurRadius())
                    self._glow_anim.setEndValue(6.0)
                    self._glow_anim.start()
            elif etype == QEvent.Type.MouseButtonPress:
                pos = event.position()
                max_r = math.hypot(self.width(), self.height()) * 1.05
                self._ripples.append({
                    "cx": pos.x(),
                    "cy": pos.y(),
                    "r": 4.0,
                    "max_r": max_r,
                    "alpha": 165.0,
                })
                self._ensure_timer()
        return super().eventFilter(obj, event)

    def _tick(self):
        active = False

        if self._shimmer_pos >= -0.4:
            self._shimmer_pos += 0.06
            if self._shimmer_pos > 1.45:
                self._shimmer_pos = -1.0
            else:
                active = True

        alive = []
        for rp in self._ripples:
            rp["r"] += (rp["max_r"] - rp["r"]) * 0.14 + 3.5
            rp["alpha"] -= 7.0
            if rp["alpha"] > 2.0 and rp["r"] < rp["max_r"]:
                alive.append(rp)
                active = True
        self._ripples = alive

        self.update()
        if not active:
            self._timer.stop()

    def paintEvent(self, _event):
        if not self._ripples and self._shimmer_pos < -0.4:
            return

        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

            clip_path = QPainterPath()
            clip_path.addRoundedRect(QRectF(self.rect()), 9.0, 9.0)
            painter.setClipPath(clip_path)

            w, h = float(self.width()), float(self.height())

            if self._shimmer_pos >= -0.4:
                cx = w * self._shimmer_pos
                band = max(45.0, w * 0.35)
                grad = QLinearGradient(cx - band, 0.0, cx + band, h)
                grad.setColorAt(0.0, QColor(255, 255, 255, 0))
                grad.setColorAt(0.5, QColor(255, 255, 255, 105))
                grad.setColorAt(1.0, QColor(255, 255, 255, 0))
                painter.fillRect(self.rect(), grad)

            painter.setPen(Qt.PenStyle.NoPen)
            for rp in self._ripples:
                alpha = max(0, min(255, int(rp["alpha"])))
                rad = QRadialGradient(rp["cx"], rp["cy"], rp["r"])
                rad.setColorAt(0.0, QColor(255, 255, 255, int(alpha * 0.45)))
                rad.setColorAt(0.75, QColor(255, 255, 255, alpha))
                rad.setColorAt(1.0, QColor(255, 255, 255, 0))
                painter.setBrush(QBrush(rad))
                painter.drawEllipse(QPointF(rp["cx"], rp["cy"]), rp["r"], rp["r"])
        finally:
            painter.end()


# =========================================================
# 14. Tab 切换轻量平滑淡入遮罩
# =========================================================
class _TabFadeOverlay(QWidget):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._alpha = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._step)
        self.hide()

    def trigger(self):
        parent = self.parentWidget()
        if not parent:
            return
        self.setGeometry(parent.rect())
        self._alpha = 130
        self.raise_()
        self.show()
        self._timer.start(18)

    def _step(self):
        self._alpha -= 16
        if self._alpha <= 0:
            self._alpha = 0
            self._timer.stop()
            self.hide()
        else:
            self.update()

    def paintEvent(self, _event):
        if self._alpha > 0:
            painter = QPainter(self)
            try:
                painter.fillRect(self.rect(), QColor(238, 246, 255, self._alpha))
            finally:
                painter.end()


# =========================================================
# 15. 全局主题与交互动效管理器（含前后台自动休眠调度）
# =========================================================
class _StarryThemeManager(QObject):
    def __init__(
        self,
        window,
        container: QWidget,
        bg_widget: StarryMeteorBackground,
        enable_click_sparkles: bool = True,
        enable_card_spotlight: bool = True,
        pause_when_inactive: bool = True,
    ):
        super().__init__(window)
        self._window = window
        self._container = container
        self._bg = bg_widget
        self._enable_click_sparkles = enable_click_sparkles
        self._enable_card_spotlight = enable_card_spotlight
        self._pause_when_inactive = pause_when_inactive
        self._last_click_ts = 0.0
        self._last_paused = None
        self._disposed = False
        self._spotlights = []
        self._pausables = [bg_widget]
        self._refs = []
        self.status_card = None

        container.installEventFilter(self)
        window.installEventFilter(self)
        self._bg.setGeometry(container.rect())
        self._bg.lower()

        self._sparkles = ClickSparkleOverlay(container)
        self._sparkles.setGeometry(container.rect())
        self._sparkles.show()
        self._sparkles.raise_()

        self.toast = FloatingToast(container)
        self._refs.extend([self._sparkles, self.toast])

        # 1) 按钮动效
        for btn in window.findChildren(QPushButton):
            name = btn.objectName()
            if name == "pushButton_start":
                fx = ButtonFXOverlay(btn, QColor(16, 185, 129, 130), breathing=True)
            elif name == "pushButton_stop":
                fx = ButtonFXOverlay(btn, QColor(244, 63, 94, 125), breathing=False)
            elif name == "pushButton_logout":
                fx = ButtonFXOverlay(btn, QColor(148, 163, 184, 95), breathing=False)
            else:
                fx = ButtonFXOverlay(btn, QColor(56, 189, 248, 125), breathing=False)
            self._pausables.append(fx)
            self._refs.append(fx)

        # 2) 组合框全面接管
        for cb in window.findChildren(QComboBox):
            list_view = _upgrade_combobox(cb)
            self._refs.append(list_view)
            self._refs.append(ComboArrowOverlay(cb))

        # 3) 输入框聚焦中心展开流光条
        for le in window.findChildren(QLineEdit):
            self._refs.append(LineEditFocusFX(le))

        # 4) 卡片流体微光追踪
        if enable_card_spotlight:
            for gb in window.findChildren(QGroupBox):
                sp = CardSpotlightOverlay(gb)
                self._spotlights.append(sp)
                self._refs.append(sp)

        # 5) 左侧栏深度美化
        self._polish_sidebar(window)

        # 6) 表格隔行微弱变色
        for tbl in window.findChildren(QTableWidget):
            tbl.setAlternatingRowColors(True)

        # 7) 转账金额暖橙醒目色
        zhuanzhang = window.findChild(QLineEdit, "lineEdit_zhuanzhang_value")
        if zhuanzhang:
            zhuanzhang.setStyleSheet("color: #ea580c; font-weight: bold;")

        # 8) Tab 切换：弹性流光滑动条 + 页面淡入过渡
        for tab_widget in window.findChildren(QTabWidget):
            self._refs.append(SlidingTabBarFX(tab_widget))
            tab_widget.currentChanged.connect(
                lambda idx, tw=tab_widget: self._fade_in_tab(tw, idx)
            )

        # 9) 全局轻量指针监听 + 应用前后台休眠联动
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)
            app.applicationStateChanged.connect(self._sync_animation_state)
            window.destroyed.connect(self._cleanup_app_filter)

    def dispose(self):
        if self._disposed:
            return
        self._disposed = True
        for item in getattr(self, "_pausables", []):
            try:
                item.set_paused(True)
            except (RuntimeError, AttributeError):
                pass
        if getattr(self, "status_card", None) is not None and hasattr(self.status_card, "dispose"):
            try:
                self.status_card.dispose()
            except (RuntimeError, AttributeError):
                pass
        app = QApplication.instance()
        if app is not None:
            try:
                app.removeEventFilter(self)
                app.applicationStateChanged.disconnect(self._sync_animation_state)
            except (RuntimeError, TypeError):
                pass
        for target in (getattr(self, "_window", None), getattr(self, "_container", None)):
            if target is not None and _qt_is_valid(target):
                try:
                    target.removeEventFilter(self)
                except (RuntimeError, TypeError):
                    pass
        if getattr(self, "_window", None) is not None and _qt_is_valid(self._window):
            try:
                self._window.destroyed.disconnect(self._cleanup_app_filter)
            except (RuntimeError, TypeError):
                pass

    def _cleanup_app_filter(self):
        self.dispose()

    def _sync_animation_state(self, *_args):
        if self._disposed or not _qt_is_valid(self._window):
            return
        app = QApplication.instance()
        app_inactive = (
            self._pause_when_inactive
            and app is not None
            and app.applicationState() != Qt.ApplicationState.ApplicationActive
        )
        should_pause = (
            not self._window.isVisible()
            or self._window.isMinimized()
            or app_inactive
        )
        if should_pause == self._last_paused:
            return
        self._last_paused = should_pause
        for item in self._pausables:
            item.set_paused(should_pause)

    def _polish_sidebar(self, window):
        avatar = window.findChild(QWidget, "userQWidget")
        if avatar:
            pm = _load_avatar_pixmap(avatar.styleSheet())
            if not pm.isNull():
                av_fx = CircularAvatarFX(avatar, size=120, pixmap=pm, breathing=True)
                self._pausables.append(av_fx)
                self._refs.append(av_fx)

        v_top = window.findChild(QVBoxLayout, "verticalLayout_2")
        if v_top:
            v_top.setContentsMargins(6, 10, 6, 8)
            v_top.setSpacing(10)
            if avatar:
                v_top.setAlignment(avatar, Qt.AlignmentFlag.AlignHCenter)

            existing = window.findChild(QFrame, "sidebarStatusCard")
            if existing is None:
                status_card = _SidebarStatusCard(window, toast=self.toast)
                insert_idx = min(2, v_top.count())
                v_top.insertWidget(insert_idx, status_card)
                self.status_card = status_card
                self._pausables.append(status_card)
                self._refs.append(status_card)
            else:
                self.status_card = existing

            for i in range(v_top.count()):
                v_top.setStretch(i, 1 if i == v_top.count() - 1 else 0)

        v_outer = window.findChild(QVBoxLayout, "verticalLayout_3")
        if v_outer and v_outer.count() >= 2:
            v_outer.setContentsMargins(10, 14, 10, 12)
            v_outer.setSpacing(12)
            v_outer.setStretch(0, 1)
            v_outer.setStretch(1, 0)

        service_frame = window.findChild(QFrame, "cusomerService")
        if service_frame and service_frame.layout():
            service_frame.layout().setContentsMargins(12, 12, 12, 12)
            service_frame.layout().setSpacing(6)

        cust_icon = window.findChild(QWidget, "customerQWidget")
        if cust_icon:
            pm = _load_avatar_pixmap(cust_icon.styleSheet())
            if not pm.isNull():
                cust_fx = CircularAvatarFX(cust_icon, size=64, pixmap=pm, breathing=False)
                self._pausables.append(cust_fx)
                self._refs.append(cust_fx)
            if service_frame and service_frame.layout():
                service_frame.layout().setAlignment(cust_icon, Qt.AlignmentFlag.AlignHCenter)

        for lbl_name in ("label_2", "label_3"):
            lbl = window.findChild(QLabel, lbl_name)
            if lbl:
                lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                if lbl_name == "label_3":
                    self._refs.append(_CopyQQFilter(lbl, toast=self.toast))

    def _fade_in_tab(self, tab_widget: QTabWidget, index: int):
        page = tab_widget.widget(index)
        if not page:
            return
        overlay = getattr(page, "_tab_fade_overlay", None)
        if overlay is None:
            overlay = _TabFadeOverlay(page)
            page._tab_fade_overlay = overlay
        overlay.trigger()

    def eventFilter(self, obj, event):
        if self._disposed or not _qt_is_valid(self._window) or not _qt_is_valid(self._container):
            return False
        etype = event.type()

        if obj is self._window and etype in (
            QEvent.Type.WindowStateChange,
            QEvent.Type.Hide,
            QEvent.Type.Show,
            QEvent.Type.WindowActivate,
            QEvent.Type.WindowDeactivate,
        ):
            self._sync_animation_state()
            return super().eventFilter(obj, event)

        if obj is self._container and etype == QEvent.Type.Resize:
            self._bg.setGeometry(obj.rect())
            self._bg.lower()
            self._sparkles.setGeometry(obj.rect())
            self._sparkles.raise_()
            return super().eventFilter(obj, event)

        if isinstance(obj, QWidget) and obj.window() is self._window:
            if etype == QEvent.Type.MouseMove and self._enable_card_spotlight:
                gpos = QPointF(QCursor.pos())
                for sp in self._spotlights:
                    sp.update_from_global(gpos)
            elif etype == QEvent.Type.MouseButtonPress and self._enable_click_sparkles:
                now = time.monotonic()
                if now - self._last_click_ts > 0.05:
                    self._last_click_ts = now
                    local_pt = self._container.mapFromGlobal(QCursor.pos())
                    self._sparkles.burst(QPointF(float(local_pt.x()), float(local_pt.y())))

        return super().eventFilter(obj, event)


# =========================================================
# 16. 对外入口与状态控制函数
# =========================================================
def apply_starry_theme(
    window,
    star_count=55,
    meteor_count=5,
    fps=24,
    enable_click_sparkles=True,
    enable_card_spotlight=True,
    pause_when_inactive=True,
):
    """
    在主窗口加载 UI 后调用：
        from gui.ui_effects import apply_starry_theme
        apply_starry_theme(self.ui)
    """
    if window is not None and getattr(window, "_is_studio_window", False):
        if hasattr(window, "refresh_dynamic_controls"):
            window.refresh_dynamic_controls()
        return window
    window.setStyleSheet(LIGHT_AURORA_QSS)
    container = (
        window.centralWidget()
        if hasattr(window, "centralWidget") and window.centralWidget() is not None
        else window
    )

    bg = StarryMeteorBackground(
        container, star_count=star_count, meteor_count=meteor_count, fps=fps
    )
    bg.show()
    bg.lower()

    manager = _StarryThemeManager(
        window,
        container,
        bg,
        enable_click_sparkles=enable_click_sparkles,
        enable_card_spotlight=enable_card_spotlight,
        pause_when_inactive=pause_when_inactive,
    )
    setattr(window, "_starry_bg", bg)
    setattr(window, "_starry_manager", manager)


def cleanup_starry_theme(window):
    """Dispose theme event filters, timers, and global signal bindings on teardown."""
    if window is not None and hasattr(window, "dispose_studio"):
        window.dispose_studio()
        return
    mgr = getattr(window, "_starry_manager", None)
    if mgr is not None and hasattr(mgr, "dispose"):
        mgr.dispose()


def set_theme_status(window, status: str, text: str = None, show_toast: bool = True):
    """
    在业务控制器中主动更新左侧状态卡片：
        status 可选: "idle" | "running" | "paused" | "stopped" | "done"
    """
    if window is not None and hasattr(window, "set_studio_status"):
        window.set_studio_status(status, text=text, show_toast=show_toast)
        return
    mgr = getattr(window, "_starry_manager", None)
    if mgr and mgr.status_card:
        mgr.status_card.set_status(status, text=text, show_toast=show_toast)


def show_theme_toast(window, text: str, level: str = "info"):
    """
    在业务控制器中主动弹出顶部毛玻璃 Toast：
        level 可选: "info" | "success" | "warning" | "error"
    """
    if window is not None and hasattr(window, "show_studio_toast"):
        window.show_studio_toast(text, level=level)
        return
    colors = {
        "info":    QColor(14, 165, 233),
        "success": QColor(16, 185, 129),
        "warning": QColor(245, 158, 11),
        "error":   QColor(244, 63, 94),
    }
    mgr = getattr(window, "_starry_manager", None)
    if mgr and mgr.toast:
        mgr.toast.show_message(text, colors.get(level, colors["info"]))