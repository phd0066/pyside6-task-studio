# -*- coding: utf-8 -*-
"""
TaskStudio — Aurora VisionOS 桌面工作台
特性：
- 定制极光丝绸壁纸 + 动态散景光球 + 流星雨 + 全局点击星芒粒子（后台/最小化自动休眠）
- 3D 棱镜晶体徽标 + 空队列悬浮引导卡 + 全窗口拖拽 .txt 导入
- 磨砂玻璃卡片（光标追踪虹彩高光）+ 按钮悬停扫光/点击涟漪 + 导航弹性滑块 + 输入框聚焦光束
- 环形进度仪表盘 + 数字滚动动画 + 队列搜索/状态过滤 + 终端语法高亮 + 三套主题热切
"""
from __future__ import annotations

import math
import os
import random
import re

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QObject,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    Qt,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QConicalGradient,
    QCursor,
    QDesktopServices,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
    QRadialGradient,
    QSyntaxHighlighter,
    QTextCharFormat,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QStyleFactory,
    QTableWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid as _qt_is_valid

from utils.tools import get_resource_path


# =========================================================
# 1. 三套极光主题调色板 & 别名映射
# =========================================================
THEME_ALIASES = {
    "nebula": "aurora",
    "frost": "aurora",
    "cyber": "prism",
}

STUDIO_THEMES: dict[str, dict] = {
    "aurora": {
        "name": "晴空极光",
        "is_dark": False,
        "wallpaper": "resources/images/aurora_bg_light.png",
        "bg_fallback_1": "#EBF3FF",
        "bg_fallback_2": "#F7FAFF",
        "orb1": "#38BDF8",
        "orb2": "#818CF8",
        "orb3": "#34D399",
        "meteor_color": "#0EA5E9",
        "sidebar_bg": "rgba(255, 255, 255, 0.88)",
        "topbar_bg": "rgba(255, 255, 255, 0.86)",
        "card_bg": "rgba(255, 255, 255, 0.86)",
        "card_border": "rgba(148, 163, 184, 0.42)",
        "input_bg": "rgba(255, 255, 255, 0.94)",
        "input_border": "#CBD5E1",
        "text_primary": "#0F172A",
        "text_secondary": "#334155",
        "text_muted": "#64748B",
        "accent": "#0284C7",
        "accent_2": "#6366F1",
        "accent_3": "#10B981",
        "accent_soft": "rgba(14, 165, 233, 0.14)",
        "table_bg": "rgba(255, 255, 255, 0.92)",
        "table_alt": "rgba(241, 246, 255, 0.88)",
        "table_hdr": "#EEF5FF",
        "term_bg": "rgba(250, 252, 255, 0.93)",
        "btn_bg": "#FFFFFF",
        "btn_hover": "#E0F2FE",
        "btn_border": "#CBD5E1",
        "menu_bg": "#FFFFFF",
    },
    "twilight": {
        "name": "暮光星海",
        "is_dark": True,
        "wallpaper": "resources/images/aurora_bg_twilight.png",
        "bg_fallback_1": "#0D1B3E",
        "bg_fallback_2": "#182958",
        "orb1": "#38BDF8",
        "orb2": "#818CF8",
        "orb3": "#F472B6",
        "meteor_color": "#7DD3FC",
        "sidebar_bg": "rgba(16, 26, 54, 0.80)",
        "topbar_bg": "rgba(16, 26, 54, 0.76)",
        "card_bg": "rgba(20, 34, 68, 0.72)",
        "card_border": "rgba(147, 197, 253, 0.25)",
        "input_bg": "rgba(12, 22, 46, 0.85)",
        "input_border": "rgba(96, 165, 250, 0.38)",
        "text_primary": "#F8FAFC",
        "text_secondary": "#DBEAFE",
        "text_muted": "#93C5FD",
        "accent": "#38BDF8",
        "accent_2": "#A78BFA",
        "accent_3": "#34D399",
        "accent_soft": "rgba(56, 189, 248, 0.18)",
        "table_bg": "rgba(14, 24, 52, 0.78)",
        "table_alt": "rgba(24, 40, 82, 0.58)",
        "table_hdr": "rgba(22, 37, 74, 0.90)",
        "term_bg": "rgba(10, 18, 40, 0.88)",
        "btn_bg": "rgba(28, 46, 88, 0.82)",
        "btn_hover": "rgba(39, 63, 118, 0.92)",
        "btn_border": "rgba(96, 165, 250, 0.42)",
        "menu_bg": "#132146",
    },
    "prism": {
        "name": "赛博棱镜",
        "is_dark": True,
        "wallpaper": "resources/images/aurora_bg_twilight.png",
        "bg_fallback_1": "#150A2E",
        "bg_fallback_2": "#25114A",
        "orb1": "#EC4899",
        "orb2": "#8B5CF6",
        "orb3": "#22D3EE",
        "meteor_color": "#F472B6",
        "sidebar_bg": "rgba(20, 12, 42, 0.82)",
        "topbar_bg": "rgba(20, 12, 42, 0.78)",
        "card_bg": "rgba(30, 18, 60, 0.72)",
        "card_border": "rgba(216, 180, 254, 0.26)",
        "input_bg": "rgba(14, 8, 32, 0.86)",
        "input_border": "rgba(167, 139, 250, 0.44)",
        "text_primary": "#FAF5FF",
        "text_secondary": "#EDE9FE",
        "text_muted": "#C4B5FD",
        "accent": "#22D3EE",
        "accent_2": "#EC4899",
        "accent_3": "#34D399",
        "accent_soft": "rgba(236, 72, 153, 0.18)",
        "table_bg": "rgba(17, 10, 36, 0.78)",
        "table_alt": "rgba(34, 20, 68, 0.58)",
        "table_hdr": "rgba(36, 22, 72, 0.90)",
        "term_bg": "rgba(12, 7, 26, 0.88)",
        "btn_bg": "rgba(42, 24, 78, 0.84)",
        "btn_hover": "rgba(58, 34, 106, 0.92)",
        "btn_border": "rgba(192, 132, 252, 0.44)",
        "menu_bg": "#1B1038",
    },
}


def resolve_theme_id(theme_id: str) -> str:
    tid = THEME_ALIASES.get(str(theme_id or "").lower(), str(theme_id or "").lower())
    return tid if tid in STUDIO_THEMES else "aurora"


def build_studio_qss(theme_id: str) -> str:
    t = STUDIO_THEMES[resolve_theme_id(theme_id)]
    is_dark = t["is_dark"]
    dis_bg = "rgba(15, 23, 42, 130)" if is_dark else "rgba(226, 232, 240, 170)"
    dis_fg = "#64748B" if is_dark else "#94A3B8"
    return f"""
QMainWindow, QWidget#centralwidget {{
    background: transparent;
    color: {t["text_primary"]};
    font-family: "PingFang SC", "SF Pro Text", "Microsoft YaHei", "Segoe UI", sans-serif;
    font-size: 13px;
}}
QLabel {{
    color: {t["text_secondary"]};
    background: transparent;
}}

/* ===== 菜单栏 & 状态栏 ===== */
QMenuBar {{
    background-color: {t["topbar_bg"]};
    color: {t["text_secondary"]};
    border-bottom: 1px solid {t["card_border"]};
    padding: 4px 10px;
}}
QMenuBar::item {{
    background: transparent;
    padding: 5px 12px;
    border-radius: 6px;
}}
QMenuBar::item:selected {{
    background-color: {t["accent_soft"]};
    color: {t["accent"]};
}}
QMenu {{
    background-color: {t["menu_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 10px;
    padding: 6px;
    color: {t["text_primary"]};
}}
QMenu::item {{
    padding: 7px 22px;
    border-radius: 6px;
}}
QMenu::item:selected {{
    background-color: {t["accent_soft"]};
    color: {t["accent"]};
}}
QMenu::separator {{
    height: 1px;
    background: {t["card_border"]};
    margin: 4px 8px;
}}
QStatusBar {{
    background-color: {t["topbar_bg"]};
    color: {t["text_muted"]};
    border-top: 1px solid {t["card_border"]};
}}

/* ===== 左侧玻璃导航栏 ===== */
QFrame#studioSidebar {{
    background-color: {t["sidebar_bg"]};
    border-right: 1px solid {t["card_border"]};
}}
QLabel#lblBrandTitle {{
    color: {t["text_primary"]};
    font-size: 15px;
    font-weight: 800;
    letter-spacing: 0.3px;
}}
QLabel#lblBrandBadgePill {{
    background-color: {t["accent_soft"]};
    color: {t["accent"]};
    border: 1px solid {t["accent"]};
    border-radius: 5px;
    padding: 1px 6px;
    font-size: 9px;
    font-weight: 800;
    letter-spacing: 0.6px;
}}
QLabel#lblSidebarSection {{
    color: {t["text_muted"]};
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.7px;
    padding: 4px 4px 2px 4px;
}}
QPushButton#navBtn {{
    text-align: left;
    background-color: transparent;
    color: {t["text_muted"]};
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 9px 12px 9px 16px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#navBtn:hover {{
    background-color: {t["accent_soft"]};
    color: {t["text_primary"]};
}}
QPushButton#navBtn:checked {{
    background-color: {t["accent_soft"]};
    color: {t["accent"]};
    border: 1px solid {t["card_border"]};
    font-weight: 700;
}}
QPushButton#sidebarToolBtn {{
    text-align: left;
    background-color: {t["btn_bg"]};
    color: {t["text_secondary"]};
    border: 1px solid {t["btn_border"]};
    border-radius: 9px;
    padding: 7px 11px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#sidebarToolBtn:hover {{
    background-color: {t["btn_hover"]};
    border-color: {t["accent"]};
    color: {t["accent"]};
}}
QPushButton#sidebarToolBtn:disabled {{
    background-color: {dis_bg};
    color: {dis_fg};
}}

/* 主题切换分段按钮 */
QPushButton#themePillBtn {{
    background-color: {t["btn_bg"]};
    color: {t["text_muted"]};
    border: 1px solid {t["btn_border"]};
    border-radius: 8px;
    padding: 5px 6px;
    font-size: 11px;
    font-weight: 600;
}}
QPushButton#themePillBtn:hover {{
    color: {t["text_primary"]};
    border-color: {t["accent"]};
}}
QPushButton#themePillBtn:checked {{
    background-color: {t["accent_soft"]};
    color: {t["accent"]};
    border: 1.5px solid {t["accent"]};
    font-weight: 700;
}}

/* 左侧状态遥测卡 */
QFrame#studioStatusCard {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 12px;
}}
QLabel#lblStatusValue {{
    color: {t["text_primary"]};
    font-size: 12px;
    font-weight: 700;
}}
QLabel#lblStatusMeta {{
    color: {t["text_muted"]};
    font-size: 11px;
}}
QLabel#lblElapsedTime {{
    color: {t["accent"]};
    font-family: "Menlo", "SF Mono", "Consolas", monospace;
    font-size: 11px;
    font-weight: 700;
}}

/* ===== 顶部指令栏 ===== */
QFrame#studioTopBar {{
    background-color: {t["topbar_bg"]};
    border-bottom: 1px solid {t["card_border"]};
}}
QLabel#lbl_project_title {{
    color: {t["text_primary"]};
    font-size: 16px;
    font-weight: 800;
}}
QLabel#lblPillTag {{
    background-color: {t["btn_bg"]};
    color: {t["text_muted"]};
    border: 1px solid {t["card_border"]};
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 11px;
    font-weight: 600;
}}

/* ===== Hero KPI 卡片 ===== */
QFrame#kpiCard {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 13px;
}}
QLabel#kpiTitle {{
    color: {t["text_muted"]};
    font-size: 11px;
    font-weight: 700;
}}
QLabel#kpiSub {{
    color: {t["text_muted"]};
    font-size: 10px;
}}
QLabel#lbl_stat_total {{
    color: {t["text_primary"]};
    font-size: 22px;
    font-weight: 800;
}}
QLabel#lbl_stat_done {{
    color: #10B981;
    font-size: 22px;
    font-weight: 800;
}}
QLabel#lbl_stat_fail {{
    color: #F43F5E;
    font-size: 22px;
    font-weight: 800;
}}
QLabel#lbl_stat_remain {{
    color: {t["accent"]};
    font-size: 22px;
    font-weight: 800;
}}

/* ===== 玻璃卡片 & GroupBox ===== */
QFrame#surfaceCard {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 14px;
}}
QLabel#cardHeaderTitle {{
    color: {t["text_primary"]};
    font-size: 13px;
    font-weight: 700;
}}
QLabel#cardHeaderHint {{
    color: {t["text_muted"]};
    font-size: 11px;
}}
QGroupBox {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 14px;
    margin-top: 14px;
    padding: 16px 14px 14px 14px;
    color: {t["text_primary"]};
    font-weight: 700;
    font-size: 13px;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 14px;
    top: 2px;
    padding: 2px 10px;
    color: {t["accent"]};
    background-color: {t["menu_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 7px;
}}

/* ===== 输入控件 ===== */
QLineEdit, QSpinBox, QComboBox {{
    background-color: {t["input_bg"]};
    color: {t["text_primary"]};
    border: 1px solid {t["input_border"]};
    border-radius: 9px;
    padding: 6px 10px;
    min-height: 20px;
    selection-background-color: {t["accent"]};
    selection-color: #FFFFFF;
}}
QLineEdit#edit_table_search {{
    border-radius: 15px;
    padding: 4px 12px;
    font-size: 12px;
}}
QComboBox {{
    combobox-popup: 0;
    padding: 6px 30px 6px 10px;
}}
QLineEdit:hover, QSpinBox:hover, QComboBox:hover {{
    border-color: {t["accent"]};
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QComboBox:on {{
    border: 1.5px solid {t["accent"]};
}}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{
    background-color: {dis_bg};
    color: {dis_fg};
    border-color: {t["card_border"]};
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 26px;
    border: none;
    background: transparent;
}}
QComboBox::down-arrow {{
    image: none;
    width: 0px;
    height: 0px;
}}
QComboBox QAbstractItemView {{
    background-color: {t["menu_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 9px;
    color: {t["text_primary"]};
    outline: none;
    padding: 4px;
}}
QComboBox QAbstractItemView::item {{
    padding: 7px 10px;
    border-radius: 6px;
}}
QComboBox QAbstractItemView::item:hover,
QComboBox QAbstractItemView::item:selected {{
    background-color: {t["accent_soft"]};
    color: {t["accent"]};
}}

/* ===== 按钮与过滤胶囊 ===== */
QPushButton {{
    background-color: {t["btn_bg"]};
    color: {t["text_primary"]};
    border: 1px solid {t["btn_border"]};
    border-radius: 9px;
    padding: 6px 12px;
    font-weight: 600;
}}
QPushButton:hover {{
    background-color: {t["btn_hover"]};
    border-color: {t["accent"]};
}}
QPushButton:disabled {{
    background-color: {dis_bg};
    color: {dis_fg};
    border-color: {t["card_border"]};
}}
QPushButton#filterPillBtn {{
    background-color: transparent;
    color: {t["text_muted"]};
    border: 1px solid {t["card_border"]};
    border-radius: 12px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 600;
}}
QPushButton#filterPillBtn:hover {{
    color: {t["text_primary"]};
    border-color: {t["accent"]};
}}
QPushButton#filterPillBtn:checked {{
    background-color: {t["accent_soft"]};
    color: {t["accent"]};
    border-color: {t["accent"]};
    font-weight: 700;
}}

/* ===== 单选框 & 复选框 ===== */
QRadioButton, QCheckBox {{
    color: {t["text_secondary"]};
    spacing: 7px;
}}
QRadioButton:checked, QCheckBox:checked {{
    color: {t["accent"]};
    font-weight: 600;
}}
QRadioButton::indicator {{
    width: 14px;
    height: 14px;
    border-radius: 7px;
    border: 1.5px solid {t["text_muted"]};
    background-color: {t["input_bg"]};
}}
QRadioButton::indicator:checked {{
    border: 4px solid {t["accent"]};
    border-radius: 7px;
    background-color: {t["menu_bg"]};
}}
QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1.5px solid {t["text_muted"]};
    background-color: {t["input_bg"]};
}}
QCheckBox::indicator:checked {{
    border: 1.5px solid {t["accent"]};
    background-color: {t["accent"]};
}}

/* ===== 表格 & 终端 ===== */
QTableWidget {{
    background-color: {t["table_bg"]};
    alternate-background-color: {t["table_alt"]};
    border: 1px solid {t["card_border"]};
    border-radius: 10px;
    gridline-color: {t["card_border"]};
    color: {t["text_primary"]};
    selection-background-color: {t["accent_soft"]};
    selection-color: {t["accent"]};
}}
QTableWidget::item {{
    padding: 4px 8px;
}}
QTableWidget::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1.5px solid {t["text_muted"]};
    background-color: {t["input_bg"]};
}}
QTableWidget::indicator:hover {{
    border-color: {t["accent"]};
}}
QTableWidget::indicator:unchecked {{
    border: 1.5px solid {t["text_muted"]};
    background-color: {t["input_bg"]};
}}
QTableWidget::indicator:checked {{
    border: 1.5px solid #10B981;
    background-color: #10B981;
}}
QHeaderView::section {{
    background-color: {t["table_hdr"]};
    color: {t["text_muted"]};
    padding: 7px 8px;
    border: none;
    border-bottom: 1px solid {t["card_border"]};
    border-right: 1px solid {t["card_border"]};
    font-weight: 700;
    font-size: 12px;
}}
QTableCornerButton::section {{
    background-color: {t["table_hdr"]};
    border: none;
}}
QTextEdit#logtextEdit {{
    background-color: {t["term_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 10px;
    color: {t["text_secondary"]};
    font-family: "Menlo", "SF Mono", "Consolas", monospace;
    font-size: 12px;
    padding: 8px;
}}

/* ===== 分割线 & 滚动条 ===== */
QSplitter::handle {{
    background-color: {t["card_border"]};
    border-radius: 3px;
}}
QSplitter::handle:hover {{
    background-color: {t["accent"]};
}}
QScrollArea {{
    background: transparent;
    border: none;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {t["btn_border"]};
    border-radius: 4px;
    min-height: 28px;
}}
QScrollBar::handle:vertical:hover {{
    background: {t["accent"]};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: none;
    height: 0px;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 8px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {t["btn_border"]};
    border-radius: 4px;
    min-width: 28px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: none;
    width: 0px;
}}
"""


# =========================================================
# 2. 2x Retina 矢量图标工厂
# =========================================================
def _make_icon(name: str, color_hex: str, size: int = 16) -> QIcon:
    dpr = 2.0
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    try:
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(QColor(color_hex), 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        s = float(size)

        if name == "grid":
            for x in (2.5, 9.5):
                for y in (2.5, 9.5):
                    p.drawRoundedRect(QRectF(x, y, 4.2, 4.2), 1.0, 1.0)
        elif name == "sliders":
            for y, kx in ((4.0, 6.0), (8.0, 11.0), (12.0, 5.0)):
                p.drawLine(QPointF(2.5, y), QPointF(13.5, y))
                p.setBrush(QColor(color_hex))
                p.drawEllipse(QPointF(kx, y), 1.6, 1.6)
                p.setBrush(Qt.BrushStyle.NoBrush)
        elif name == "sparkles":
            path = QPainterPath()
            path.moveTo(8, 2)
            path.lineTo(9.5, 6.5)
            path.lineTo(14, 8)
            path.lineTo(9.5, 9.5)
            path.lineTo(8, 14)
            path.lineTo(6.5, 9.5)
            path.lineTo(2, 8)
            path.lineTo(6.5, 6.5)
            path.closeSubpath()
            p.drawPath(path)
        elif name == "shield":
            path = QPainterPath()
            path.moveTo(8, 2.2)
            path.lineTo(13, 4.2)
            path.lineTo(13, 8.2)
            path.quadTo(13, 12.2, 8, 14.0)
            path.quadTo(3, 12.2, 3, 8.2)
            path.lineTo(3, 4.2)
            path.closeSubpath()
            p.drawPath(path)
        elif name == "globe":
            p.drawEllipse(QRectF(2.5, 2.5, 11, 11))
            p.drawEllipse(QRectF(5.5, 2.5, 5, 11))
            p.drawLine(QPointF(2.5, 8), QPointF(13.5, 8))
        elif name == "settings":
            p.drawEllipse(QRectF(5.6, 5.6, 4.8, 4.8))
            for deg in range(0, 360, 45):
                rad = math.radians(deg)
                p.drawLine(
                    QPointF(8 + math.cos(rad) * 4.4, 8 + math.sin(rad) * 4.4),
                    QPointF(8 + math.cos(rad) * 6.2, 8 + math.sin(rad) * 6.2),
                )
        elif name == "window_plus":
            p.drawRoundedRect(QRectF(2.5, 3.0, 11, 10), 2.0, 2.0)
            p.drawLine(QPointF(8, 5.8), QPointF(8, 10.2))
            p.drawLine(QPointF(5.8, 8), QPointF(10.2, 8))
        elif name == "upload":
            p.drawLine(QPointF(8, 10.5), QPointF(8, 3.0))
            p.drawPolyline([QPointF(5.0, 5.8), QPointF(8, 2.8), QPointF(11.0, 5.8)])
            p.drawPolyline([QPointF(3, 11.5), QPointF(3, 13.2), QPointF(13, 13.2), QPointF(13, 11.5)])
        elif name == "download":
            p.drawLine(QPointF(8, 2.8), QPointF(8, 10.5))
            p.drawPolyline([QPointF(5.0, 7.8), QPointF(8, 10.8), QPointF(11.0, 7.8)])
            p.drawPolyline([QPointF(3, 11.5), QPointF(3, 13.2), QPointF(13, 13.2), QPointF(13, 11.5)])
        elif name == "play":
            path = QPainterPath()
            path.moveTo(4.8, 3.2)
            path.lineTo(12.6, 8.0)
            path.lineTo(4.8, 12.8)
            path.closeSubpath()
            p.setBrush(QColor(color_hex))
            p.drawPath(path)
        elif name == "pause":
            p.drawLine(QPointF(5.8, 3.8), QPointF(5.8, 12.2))
            p.drawLine(QPointF(10.2, 3.8), QPointF(10.2, 12.2))
        elif name == "stop":
            p.setBrush(QColor(color_hex))
            p.drawRoundedRect(QRectF(4.2, 4.2, 7.6, 7.6), 1.4, 1.4)
        elif name == "copy":
            p.drawRoundedRect(QRectF(5.5, 5.5, 7.5, 8.0), 1.4, 1.4)
            p.drawPolyline([QPointF(10.2, 5.2), QPointF(10.2, 3.0), QPointF(3.0, 3.0), QPointF(3.0, 10.5), QPointF(5.2, 10.5)])
        elif name == "folder":
            path = QPainterPath()
            path.moveTo(2.5, 4.2)
            path.lineTo(6.2, 4.2)
            path.lineTo(7.6, 5.6)
            path.lineTo(13.5, 5.6)
            path.lineTo(13.5, 12.5)
            path.lineTo(2.5, 12.5)
            path.closeSubpath()
            p.drawPath(path)
        elif name == "trash":
            p.drawLine(QPointF(3.2, 4.4), QPointF(12.8, 4.4))
            p.drawLine(QPointF(6.2, 2.8), QPointF(9.8, 2.8))
            p.drawRoundedRect(QRectF(4.4, 4.4, 7.2, 8.6), 1.2, 1.2)
        elif name == "users":
            p.drawEllipse(QRectF(5.5, 2.8, 5.0, 5.0))
            p.drawArc(QRectF(3.0, 8.8, 10.0, 6.0), 0, 180 * 16)
        elif name == "check":
            p.drawPolyline([QPointF(3.4, 8.2), QPointF(6.6, 11.4), QPointF(12.8, 4.8)])
        elif name == "alert":
            p.drawEllipse(QRectF(2.5, 2.5, s - 5.0, s - 5.0))
            p.drawLine(QPointF(8, 5.2), QPointF(8, 8.6))
            p.drawPoint(QPointF(8, 11.0))
        elif name == "bolt":
            path = QPainterPath()
            path.moveTo(9.0, 2.2)
            path.lineTo(4.2, 8.6)
            path.lineTo(8.0, 8.6)
            path.lineTo(7.0, 13.8)
            path.lineTo(11.8, 7.4)
            path.lineTo(8.0, 7.4)
            path.closeSubpath()
            p.drawPath(path)
    finally:
        p.end()
    return QIcon(pm)


# =========================================================
# 3. 活体极光壁纸画布 & 交互微效组件
# =========================================================
class _AuroraLiveCanvas(QWidget):
    """Cached generated aurora wallpaper + drifting bokeh orbs + twinkling starfield."""

    def __init__(self, parent: QWidget, theme_id: str = "aurora"):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._theme_id = resolve_theme_id(theme_id)
        self._phase = 0.0
        self._raw_bg: QPixmap | None = None
        self._scaled_bg: QPixmap | None = None
        self._scaled_size = (0, 0)
        self._orbs: list[QPixmap] = []
        self._stars: list[dict] = []
        self._paused = False

        self._timer = QTimer(self)
        self._timer.setInterval(42)  # 24 FPS
        self._timer.timeout.connect(self._tick)

        self._rebuild_theme()
        self._init_stars()
        self._timer.start()

    def _init_stars(self):
        self._stars = [
            {
                "x": random.uniform(0.03, 0.97),
                "y": random.uniform(0.03, 0.94),
                "r": random.uniform(1.0, 2.3),
                "phase": random.uniform(0.0, math.tau),
                "speed": random.uniform(0.04, 0.11),
                "cidx": i % 3,
            }
            for i in range(34)
        ]

    def set_theme(self, theme_id: str):
        self._theme_id = resolve_theme_id(theme_id)
        self._rebuild_theme()
        self.update()

    def set_paused(self, paused: bool):
        self._paused = bool(paused)
        if self._paused:
            self._timer.stop()
        elif not self._timer.isActive():
            self._timer.start()

    def dispose(self):
        self._timer.stop()

    def _make_orb(self, color_hex: str, radius: int, alpha: int) -> QPixmap:
        d = radius * 2
        pm = QPixmap(d, d)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        try:
            grad = QRadialGradient(radius, radius, radius)
            c1 = QColor(color_hex)
            c1.setAlpha(alpha)
            c2 = QColor(color_hex)
            c2.setAlpha(alpha // 3)
            c3 = QColor(color_hex)
            c3.setAlpha(0)
            grad.setColorAt(0.0, c1)
            grad.setColorAt(0.5, c2)
            grad.setColorAt(1.0, c3)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(grad)
            p.drawRect(0, 0, d, d)
        finally:
            p.end()
        return pm

    def _rebuild_theme(self):
        t = STUDIO_THEMES[self._theme_id]
        wp_path = get_resource_path(t["wallpaper"])
        pm = QPixmap(wp_path) if os.path.isfile(wp_path) else QPixmap()
        self._raw_bg = pm if not pm.isNull() else None
        self._scaled_bg = None
        self._scaled_size = (0, 0)

        alpha = 65 if t["is_dark"] else 52
        self._orbs = [
            self._make_orb(t["orb1"], 240, alpha),
            self._make_orb(t["orb2"], 220, alpha - 8),
            self._make_orb(t["orb3"], 190, alpha - 12),
        ]

    def _tick(self):
        self._phase += 0.035
        for st in self._stars:
            st["phase"] += st["speed"]
        self.update()

    def paintEvent(self, _event):
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return
        t = STUDIO_THEMES[self._theme_id]
        p = QPainter(self)
        try:
            if self._raw_bg is not None:
                if self._scaled_size != (w, h) or self._scaled_bg is None:
                    self._scaled_bg = self._raw_bg.scaled(
                        w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation
                    )
                    self._scaled_size = (w, h)
                sx = max(0, (self._scaled_bg.width() - w) // 2)
                sy = max(0, (self._scaled_bg.height() - h) // 2)
                p.drawPixmap(0, 0, self._scaled_bg, sx, sy, w, h)
            else:
                bg = QLinearGradient(0, 0, w, h)
                bg.setColorAt(0.0, QColor(t["bg_fallback_1"]))
                bg.setColorAt(1.0, QColor(t["bg_fallback_2"]))
                p.fillRect(0, 0, w, h, bg)

            # 柔和动态散景光球
            if len(self._orbs) == 3:
                p.drawPixmap(int(w * 0.16 + math.sin(self._phase) * 65 - 240), int(h * 0.18 + math.cos(self._phase * 0.8) * 40 - 240), self._orbs[0])
                p.drawPixmap(int(w * 0.82 + math.cos(self._phase * 0.9) * 58 - 220), int(h * 0.26 + math.sin(self._phase * 0.7) * 48 - 220), self._orbs[1])
                p.drawPixmap(int(w * 0.50 + math.sin(self._phase * 1.1 + 1.2) * 72 - 190), int(h * 0.86 + math.cos(self._phase * 0.6) * 32 - 190), self._orbs[2])

            # 闪烁星空粒子
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            if self._theme_id == "prism":
                star_colors = ("#22D3EE", "#F472B6", "#EDE9FE")
            elif t["is_dark"]:
                star_colors = ("#FFFFFF", "#BAE6FD", "#FDE68A")
            else:
                star_colors = ("#0284C7", "#6366F1", "#FFFFFF")
            p.setPen(Qt.PenStyle.NoPen)
            for st in self._stars:
                twinkle = 0.28 + 0.72 * (0.5 + 0.5 * math.sin(st["phase"]))
                c = QColor(star_colors[st["cidx"]])
                c.setAlpha(int((195 if t["is_dark"] else 115) * twinkle))
                p.setBrush(c)
                cx, cy = st["x"] * w, st["y"] * h
                r = st["r"] * (0.85 + 0.25 * twinkle)
                p.drawEllipse(QPointF(cx, cy), r, r)
        finally:
            p.end()


_METEOR_PALETTES: dict[str, dict] = {
    "aurora": {
        "streaks": ("#0284C7", "#38BDF8", "#6366F1", "#0EA5E9"),
        "head": "#FFFFFF",
        "halo": "#38BDF8",
        "base_alpha": 0.72,
    },
    "twilight": {
        "streaks": ("#38BDF8", "#E0F2FE", "#A78BFA", "#FDE68A"),
        "head": "#FFFFFF",
        "halo": "#BAE6FD",
        "base_alpha": 0.90,
    },
    "prism": {
        "streaks": ("#22D3EE", "#F472B6", "#C084FC", "#34D399"),
        "head": "#FFFFFF",
        "halo": "#F472B6",
        "base_alpha": 0.92,
    },
}


class _MeteorShowerOverlay(QWidget):
    """Multi-layer diagonal meteor shower overlay with glowing heads, flares, and spark trails."""

    def __init__(self, win: QMainWindow, theme_id: str = "aurora", enabled: bool = True):
        super().__init__(win)
        self._win = win
        self._theme_id = resolve_theme_id(theme_id)
        self._enabled = bool(enabled)
        self._paused = False
        self._meteors: list[dict] = []
        self._sparks: list[dict] = []

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setGeometry(win.rect())

        self._timer = QTimer(self)
        self._timer.setInterval(33)  # ~30 FPS
        self._timer.timeout.connect(self._tick)

        self._init_meteors()
        self.setVisible(self._enabled)
        if self._enabled:
            self._timer.start()

    def _spawn_meteor(self, tier: str, immediate: bool = False, spread_mid_flight: bool = False) -> dict:
        angle_rad = math.radians(random.uniform(28.0, 36.0))
        if tier == "hero":
            length = random.uniform(165.0, 260.0)
            width = random.uniform(2.4, 3.2)
            speed = random.uniform(0.0115, 0.0165)
            halo_r = random.uniform(9.5, 13.0)
        elif tier == "mid":
            length = random.uniform(95.0, 155.0)
            width = random.uniform(1.6, 2.3)
            speed = random.uniform(0.0095, 0.0145)
            halo_r = random.uniform(6.5, 9.5)
        else:
            length = random.uniform(45.0, 85.0)
            width = random.uniform(1.1, 1.5)
            speed = random.uniform(0.0075, 0.0120)
            halo_r = random.uniform(4.2, 6.2)

        dx = math.cos(angle_rad) * speed
        dy = math.sin(angle_rad) * speed * 1.15
        if spread_mid_flight:
            x = random.uniform(0.08, 0.88)
            y = random.uniform(0.04, 0.62)
            life = random.uniform(0.20, 0.72)
            wait = 0
        else:
            x = random.uniform(-0.08, 0.82)
            y = random.uniform(-0.18, 0.22)
            life = 0.0
            wait = 0 if immediate else random.randint(8, 55)

        return {
            "tier": tier,
            "x": x,
            "y": y,
            "dx": dx,
            "dy": dy,
            "angle": angle_rad,
            "len": length,
            "width": width,
            "halo_r": halo_r,
            "life": life,
            "life_speed": random.uniform(0.011, 0.019),
            "cidx": random.randint(0, 3),
            "wait": wait,
        }

    def _init_meteors(self):
        tiers = (
            ["hero"] * 3
            + ["mid"] * 6
            + ["micro"] * 5
        )
        random.shuffle(tiers)
        self._meteors = []
        for idx, tier in enumerate(tiers):
            self._meteors.append(self._spawn_meteor(tier, immediate=(idx < 5), spread_mid_flight=(idx < 5)))

    def is_enabled(self) -> bool:
        return self._enabled

    def set_theme(self, theme_id: str):
        self._theme_id = resolve_theme_id(theme_id)
        self.update()

    def set_enabled(self, enabled: bool):
        self._enabled = bool(enabled)
        self.setVisible(self._enabled)
        self._sync_timer()
        if self._enabled:
            self.raise_()
            self.trigger_burst(6)
        else:
            self._sparks.clear()
        self.update()

    def set_paused(self, paused: bool):
        self._paused = bool(paused)
        self._sync_timer()

    def _sync_timer(self):
        if self._enabled and not self._paused:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()

    def trigger_burst(self, count: int = 6):
        if not self._enabled:
            return
        candidates = sorted(self._meteors, key=lambda m: 0 if m["tier"] == "hero" else (1 if m["tier"] == "mid" else 2))
        launched = 0
        for i, m in enumerate(self._meteors):
            if m in candidates[:count]:
                tier = "hero" if launched < 2 else "mid"
                fresh = self._spawn_meteor(tier, immediate=True, spread_mid_flight=False)
                fresh["x"] = random.uniform(0.02, 0.78)
                fresh["y"] = random.uniform(-0.08, 0.24)
                fresh["wait"] = launched * 4
                fresh["life"] = 0.08
                self._meteors[i] = fresh
                launched += 1
        self._sync_timer()
        self.update()

    def dispose(self):
        self._timer.stop()
        self._sparks.clear()

    def _tick(self):
        if not self._enabled:
            self._timer.stop()
            return
        for i, m in enumerate(self._meteors):
            if m["wait"] > 0:
                m["wait"] -= 1
                continue
            m["x"] += m["dx"]
            m["y"] += m["dy"]
            m["life"] += m["life_speed"]
            if m["tier"] in ("hero", "mid") and len(self._sparks) < 65 and random.random() < (0.45 if m["tier"] == "hero" else 0.22):
                self._sparks.append({
                    "x": m["x"] - math.cos(m["angle"]) * random.uniform(0.004, 0.028),
                    "y": m["y"] - math.sin(m["angle"]) * random.uniform(0.004, 0.028),
                    "vx": random.uniform(-0.0012, 0.0008),
                    "vy": random.uniform(-0.0008, 0.0016),
                    "r": random.uniform(1.0, 2.3),
                    "alpha": random.uniform(0.55, 0.92),
                    "cidx": m["cidx"],
                })
            if m["life"] >= 1.0 or m["x"] > 1.18 or m["y"] > 1.18:
                self._meteors[i] = self._spawn_meteor(m["tier"], immediate=False, spread_mid_flight=False)

        alive_sparks = []
        for sp in self._sparks:
            sp["x"] += sp["vx"]
            sp["y"] += sp["vy"]
            sp["alpha"] -= 0.032
            if sp["alpha"] > 0.04:
                alive_sparks.append(sp)
        self._sparks = alive_sparks
        self.update()

    def paintEvent(self, _event):
        if not self._enabled:
            return
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return
        pal = _METEOR_PALETTES.get(self._theme_id, _METEOR_PALETTES["aurora"])
        streaks = pal["streaks"]
        base_a = pal["base_alpha"]

        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

            # 拖尾余烬星尘
            p.setPen(Qt.PenStyle.NoPen)
            for sp in self._sparks:
                sc = QColor(streaks[sp["cidx"] % len(streaks)])
                sc.setAlpha(int(210 * sp["alpha"] * base_a))
                p.setBrush(sc)
                p.drawEllipse(QPointF(sp["x"] * w, sp["y"] * h), sp["r"], sp["r"])

            for m in self._meteors:
                if m["wait"] > 0:
                    continue
                life = m["life"]
                if life < 0.16:
                    fade = life / 0.16
                elif life > 0.72:
                    fade = max(0.0, (1.0 - life) / 0.28)
                else:
                    fade = 1.0
                alpha = fade * base_a
                if alpha <= 0.02:
                    continue

                x2 = m["x"] * w
                y2 = m["y"] * h
                x1 = x2 - math.cos(m["angle"]) * m["len"]
                y1 = y2 - math.sin(m["angle"]) * m["len"]
                col = QColor(streaks[m["cidx"] % len(streaks)])
                head_col = QColor(pal["head"])
                halo_col = QColor(pal["halo"])

                # 1. 外层柔光尾迹
                g_bloom = QLinearGradient(x1, y1, x2, y2)
                c_b0 = QColor(col); c_b0.setAlpha(0)
                c_b1 = QColor(col); c_b1.setAlpha(int(68 * alpha))
                g_bloom.setColorAt(0.0, c_b0)
                g_bloom.setColorAt(1.0, c_b1)
                p.setPen(QPen(QBrush(g_bloom), m["width"] * 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

                # 2. 多段锐利核心光尾
                g_core = QLinearGradient(x1, y1, x2, y2)
                c0 = QColor(col); c0.setAlpha(0)
                c1 = QColor(col); c1.setAlpha(int(120 * alpha))
                c2 = QColor(col).lighter(128); c2.setAlpha(int(215 * alpha))
                c3 = QColor(head_col); c3.setAlpha(int(245 * alpha))
                g_core.setColorAt(0.0, c0)
                g_core.setColorAt(0.55, c1)
                g_core.setColorAt(0.88, c2)
                g_core.setColorAt(1.0, c3)
                p.setPen(QPen(QBrush(g_core), m["width"], Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

                # 3. 头部径向光晕
                hr = m["halo_r"]
                hg = QRadialGradient(QPointF(x2, y2), hr)
                hc0 = QColor(head_col); hc0.setAlpha(int(245 * alpha))
                hc1 = QColor(halo_col); hc1.setAlpha(int(150 * alpha))
                hc2 = QColor(halo_col); hc2.setAlpha(0)
                hg.setColorAt(0.0, hc0)
                hg.setColorAt(0.42, hc1)
                hg.setColorAt(1.0, hc2)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(hg)
                p.drawEllipse(QPointF(x2, y2), hr, hr)

                # 4. hero / mid 流星十字星芒
                if m["tier"] in ("hero", "mid"):
                    flare = hr * (1.28 if m["tier"] == "hero" else 0.92)
                    fc = QColor(head_col)
                    fc.setAlpha(int(220 * alpha))
                    p.setPen(QPen(fc, 1.35 if m["tier"] == "hero" else 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    p.drawLine(QPointF(x2 - flare, y2), QPointF(x2 + flare, y2))
                    p.drawLine(QPointF(x2, y2 - flare), QPointF(x2, y2 + flare))
        finally:
            p.end()


class _ClickSparkleOverlay(QWidget):
    """Global crystalline starlight burst on mouse clicks inside window."""

    def __init__(self, win: QMainWindow):
        super().__init__(win)
        self._win = win
        self._bursts: list[dict] = []
        self._accent = QColor("#0EA5E9")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setGeometry(win.rect())

        self._timer = QTimer(self)
        self._timer.setInterval(25)
        self._timer.timeout.connect(self._tick)

        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    def set_accent(self, color_hex: str):
        self._accent = QColor(color_hex)

    def dispose(self):
        self._timer.stop()
        app = QApplication.instance()
        if app is not None:
            try:
                app.removeEventFilter(self)
            except (RuntimeError, TypeError):
                pass

    def eventFilter(self, obj, event):
        try:
            if event.type() == QEvent.Type.MouseButtonPress and isinstance(obj, QWidget):
                if obj.window() is self._win and self._win.isVisible():
                    pos = self._win.mapFromGlobal(QCursor.pos())
                    self._bursts.append({"x": pos.x(), "y": pos.y(), "r": 3.0, "alpha": 190})
                    if len(self._bursts) > 6:
                        self._bursts.pop(0)
                    if not self._timer.isActive():
                        self.raise_()
                        self._timer.start()
        except RuntimeError:
            return False
        return False

    def _tick(self):
        alive = []
        for b in self._bursts:
            b["r"] += 3.2
            b["alpha"] -= 14
            if b["alpha"] > 0:
                alive.append(b)
        self._bursts = alive
        if not self._bursts:
            self._timer.stop()
        self.update()

    def paintEvent(self, _event):
        if not self._bursts:
            return
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            for b in self._bursts:
                cx, cy, r, alpha = b["x"], b["y"], b["r"], b["alpha"]
                c = QColor(self._accent)
                c.setAlpha(alpha)
                p.setPen(QPen(c, 1.5))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QPointF(cx, cy), r, r)
                for deg in range(0, 360, 45):
                    rad = math.radians(deg)
                    p.drawLine(
                        QPointF(cx + math.cos(rad) * (r * 0.55), cy + math.sin(rad) * (r * 0.55)),
                        QPointF(cx + math.cos(rad) * (r * 1.15), cy + math.sin(rad) * (r * 1.15)),
                    )
        finally:
            p.end()


class _FloatingEmblemWidget(QWidget):
    """Renders generated 3D crystal prism emblem with gentle hover float."""

    def __init__(self, size: int = 40, floating: bool = False, parent=None):
        super().__init__(parent)
        self._size = size
        self._floating = floating
        self._phase = 0.0
        self.setFixedSize(size, size + (8 if floating else 0))

        path = get_resource_path("resources/images/studio_emblem_3d.png")
        pm = QPixmap(path) if os.path.isfile(path) else QPixmap()
        self._pixmap = (
            pm.scaled(size * 2, size * 2, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            if not pm.isNull()
            else None
        )
        if self._pixmap is not None:
            self._pixmap.setDevicePixelRatio(2.0)

        self._timer = QTimer(self)
        self._timer.setInterval(45)
        self._timer.timeout.connect(self._tick)
        if self._floating:
            self._timer.start()

    def set_paused(self, paused: bool):
        if not self._floating:
            return
        if paused:
            self._timer.stop()
        elif not self._timer.isActive():
            self._timer.start()

    def dispose(self):
        self._timer.stop()

    def _tick(self):
        self._phase += 0.09
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            dy = math.sin(self._phase) * 3.2 if self._floating else 0.0
            if self._pixmap is not None:
                p.drawPixmap(QPointF(0.0, 4.0 + dy if self._floating else 0.0), self._pixmap)
            else:
                grad = QLinearGradient(0, 0, self._size, self._size)
                grad.setColorAt(0.0, QColor("#38BDF8"))
                grad.setColorAt(1.0, QColor("#6366F1"))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(grad)
                p.drawRoundedRect(QRectF(2, 2 + dy, self._size - 4, self._size - 4), 10, 10)
        finally:
            p.end()


class _GlassCardFX(QWidget):
    """Frosted glass fill + specular top rim + iridescent cursor-tracking border spotlight."""

    def __init__(self, card: QWidget, accent1: str = "#38BDF8", accent2: str = "#818CF8", with_shadow: bool = True):
        super().__init__(card)
        self._card = card
        self._is_groupbox = isinstance(card, QGroupBox)
        self._c1 = QColor(accent1)
        self._c2 = QColor(accent2)
        self._fill = QColor(255, 255, 255, 214)
        self._rim = QColor(148, 163, 184, 90)
        self._pos: QPointF | None = None
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setGeometry(card.rect())
        self.lower()
        card.setMouseTracking(True)
        card.installEventFilter(self)

    def set_colors(self, c1: str, c2: str, is_dark: bool):
        self._c1 = QColor(c1)
        self._c2 = QColor(c2)
        self._fill = QColor(18, 28, 56, 184) if is_dark else QColor(255, 255, 255, 216)
        self._rim = QColor(147, 197, 253, 68) if is_dark else QColor(148, 163, 184, 95)
        self.update()

    def eventFilter(self, obj, event):
        if obj is self._card:
            et = event.type()
            if et in (QEvent.Type.Resize, QEvent.Type.Show):
                self.setGeometry(self._card.rect())
                self.lower()
            elif et in (QEvent.Type.Enter, QEvent.Type.MouseMove):
                self._pos = self._card.mapFromGlobal(QCursor.pos())
                self.update()
            elif et == QEvent.Type.Leave:
                self._pos = None
                self.update()
        return super().eventFilter(obj, event)

    def paintEvent(self, _event):
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            top = 14.8 if self._is_groupbox else 0.8
            rect = QRectF(0.8, top, self.width() - 1.6, max(4.0, self.height() - top - 0.8))
            if not self._is_groupbox:
                p.setPen(QPen(self._rim, 1.1))
                p.setBrush(self._fill)
                p.drawRoundedRect(rect, 13.0, 13.0)

                # 顶部玻璃高光棱线
                rim = QLinearGradient(12, 1, self.width() - 12, 1)
                rim.setColorAt(0.0, QColor(255, 255, 255, 0))
                rim.setColorAt(0.5, QColor(255, 255, 255, 160))
                rim.setColorAt(1.0, QColor(255, 255, 255, 0))
                p.setPen(QPen(QBrush(rim), 1.3))
                p.drawLine(QPointF(14, 1.2), QPointF(self.width() - 14, 1.2))

            if self._pos is not None:
                grad = QRadialGradient(self._pos, 175.0)
                cin = QColor(self._c1)
                cin.setAlpha(145)
                cmid = QColor(self._c2)
                cmid.setAlpha(80)
                cout = QColor(self._c2)
                cout.setAlpha(0)
                grad.setColorAt(0.0, cin)
                grad.setColorAt(0.5, cmid)
                grad.setColorAt(1.0, cout)
                p.setPen(QPen(QBrush(grad), 1.8))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(rect, 13.0, 13.0)
        finally:
            p.end()


class _LiquidButtonFX(QWidget):
    """Hover light-sweep sheen + liquid click ripple + optional breathing halo."""

    def __init__(self, btn: QPushButton, color_hex: str, breathing: bool = False):
        super().__init__(btn)
        self._btn = btn
        self._color = QColor(color_hex)
        self._breathing = breathing
        self._sheen = -0.4
        self._hovered = False
        self._ripple_r = 0.0
        self._ripple_alpha = 0
        self._ripple_center = QPointF(0, 0)
        self._breath = 0

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setGeometry(btn.rect())
        btn.installEventFilter(self)

        self._timer = QTimer(self)
        self._timer.setInterval(28)
        self._timer.timeout.connect(self._tick)
        if self._breathing:
            self._timer.start()

    def set_paused(self, paused: bool):
        if paused:
            self._timer.stop()
        elif self._breathing or self._hovered or self._ripple_alpha > 0:
            self._timer.start()

    def dispose(self):
        self._timer.stop()

    def eventFilter(self, obj, event):
        if obj is self._btn:
            et = event.type()
            if et == QEvent.Type.Resize:
                self.setGeometry(self._btn.rect())
            elif et == QEvent.Type.Enter and self._btn.isEnabled():
                self._hovered = True
                self._sheen = -0.3
                if not self._timer.isActive():
                    self._timer.start()
            elif et == QEvent.Type.Leave:
                self._hovered = False
            elif et == QEvent.Type.MouseButtonPress and self._btn.isEnabled():
                self._ripple_center = event.position()
                self._ripple_r = 4.0
                self._ripple_alpha = 145
                if not self._timer.isActive():
                    self._timer.start()
        return super().eventFilter(obj, event)

    def _tick(self):
        need = False
        if self._hovered and self._sheen < 1.35:
            self._sheen += 0.075
            need = True
        if self._ripple_alpha > 0:
            self._ripple_r += max(5.5, self.width() * 0.065)
            self._ripple_alpha = max(0, self._ripple_alpha - 10)
            need = True
        if self._breathing and self._btn.isEnabled():
            self._breath = (self._breath + 1) % 60
            need = True
        if need:
            self.update()
        else:
            self._timer.stop()

    def paintEvent(self, _event):
        w, h = float(self.width()), float(self.height())
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(0, 0, w, h), 9.0, 9.0)
            p.setClipPath(clip)

            if self._breathing and self._btn.isEnabled():
                ratio = 0.5 + 0.5 * math.sin(self._breath * math.pi / 30.0)
                c = QColor(self._color)
                c.setAlpha(int(55 + 125 * ratio))
                p.setPen(QPen(c, 2.2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 9.0, 9.0)

            if -0.25 < self._sheen < 1.3:
                sx = self._sheen * w
                sg = QLinearGradient(sx - 28, 0, sx + 28, h)
                sg.setColorAt(0.0, QColor(255, 255, 255, 0))
                sg.setColorAt(0.5, QColor(255, 255, 255, 95))
                sg.setColorAt(1.0, QColor(255, 255, 255, 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(sg)
                p.drawRect(QRectF(0, 0, w, h))

            if self._ripple_alpha > 0:
                rc = QColor(255, 255, 255, self._ripple_alpha)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(rc)
                p.drawEllipse(self._ripple_center, self._ripple_r, self._ripple_r)
        finally:
            p.end()


class _FocusGlowLineFX(QWidget):
    """Expanding center-out gradient beam on focused QLineEdit / QComboBox."""

    def __init__(self, target: QWidget, c1: str = "#38BDF8", c2: str = "#6366F1"):
        super().__init__(target)
        self._target = target
        self._c1 = QColor(c1)
        self._c2 = QColor(c2)
        self._progress = 0.0
        self._focused = False

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setGeometry(target.rect())
        target.installEventFilter(self)

        self._timer = QTimer(self)
        self._timer.setInterval(24)
        self._timer.timeout.connect(self._tick)

    def set_colors(self, c1: str, c2: str):
        self._c1 = QColor(c1)
        self._c2 = QColor(c2)
        self.update()

    def dispose(self):
        self._timer.stop()

    def eventFilter(self, obj, event):
        if obj is self._target:
            et = event.type()
            if et == QEvent.Type.Resize:
                self.setGeometry(self._target.rect())
            elif et == QEvent.Type.FocusIn:
                self._focused = True
                if not self._timer.isActive():
                    self._timer.start()
            elif et == QEvent.Type.FocusOut:
                self._focused = False
                if not self._timer.isActive():
                    self._timer.start()
        return super().eventFilter(obj, event)

    def _tick(self):
        if self._focused:
            self._progress = min(1.0, self._progress + 0.14)
            if self._progress >= 1.0:
                self._timer.stop()
        else:
            self._progress = max(0.0, self._progress - 0.14)
            if self._progress <= 0.0:
                self._timer.stop()
        self.update()

    def paintEvent(self, _event):
        if self._progress <= 0.01:
            return
        w, h = float(self.width()), float(self.height())
        half = (w - 16.0) * 0.5 * self._progress
        cx = w * 0.5
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            grad = QLinearGradient(cx - half, 0, cx + half, 0)
            grad.setColorAt(0.0, self._c1)
            grad.setColorAt(1.0, self._c2)
            p.setPen(QPen(QBrush(grad), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(cx - half, h - 1.6), QPointF(cx + half, h - 1.6))
        finally:
            p.end()


class _CircularProgressRing(QWidget):
    """56x56 luminous conical progress gauge."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(56, 56)
        self._ratio = 0.0
        self._c1 = QColor("#0EA5E9")
        self._c2 = QColor("#10B981")
        self._track = QColor(148, 163, 184, 52)
        self._text_col = QColor("#0F172A")

    def set_theme(self, c1: str, c2: str, text_hex: str, is_dark: bool):
        self._c1 = QColor(c1)
        self._c2 = QColor(c2)
        self._text_col = QColor(text_hex)
        self._track = QColor(148, 163, 184, 42 if is_dark else 65)
        self.update()

    def set_ratio(self, ratio: float):
        self._ratio = max(0.0, min(1.0, float(ratio)))
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            r = QRectF(5.5, 5.5, self.width() - 11.0, self.height() - 11.0)
            p.setPen(QPen(self._track, 4.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(r, 0, 360 * 16)

            if self._ratio > 0.005:
                grad = QConicalGradient(r.center(), 90.0)
                grad.setColorAt(0.0, self._c2)
                grad.setColorAt(1.0, self._c1)
                p.setPen(QPen(QBrush(grad), 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawArc(r, 90 * 16, int(-self._ratio * 360 * 16))

            p.setPen(self._text_col)
            font = QFont(self.font())
            font.setPointSize(10)
            font.setBold(True)
            p.setFont(font)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, f"{int(round(self._ratio * 100))}%")
        finally:
            p.end()


class _AnimatedCounterLabel(QLabel):
    """Smooth rolling counter for KPI integers."""

    def __init__(self, text: str = "0", parent=None):
        super().__init__(text, parent)
        self._current = 0
        self._target = 0
        self._timer = QTimer(self)
        self._timer.setInterval(24)
        self._timer.timeout.connect(self._tick)

    def animate_to(self, target: int):
        target = max(0, int(target))
        if target == self._target and self._current == target:
            self.setText(str(target))
            return
        self._target = target
        if abs(target - self._current) <= 1:
            self._current = target
            self.setText(str(target))
            self._timer.stop()
            return
        if not self._timer.isActive():
            self._timer.start()

    def dispose(self):
        self._timer.stop()

    def _tick(self):
        diff = self._target - self._current
        if abs(diff) <= 1:
            self._current = self._target
            self.setText(str(self._current))
            self._timer.stop()
            return
        step = max(1, abs(diff) // 4)
        self._current += step if diff > 0 else -step
        self.setText(str(self._current))


class _NeonProgressBar(QWidget):
    """Sleek animated neon progress bar."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(8)
        self._ratio = 0.0
        self._running = False
        self._shimmer = 0.0
        self._c1 = QColor("#0EA5E9")
        self._c2 = QColor("#10B981")
        self._track = QColor(148, 163, 184, 52)

        self._timer = QTimer(self)
        self._timer.setInterval(38)
        self._timer.timeout.connect(self._tick)

    def set_theme_colors(self, c1: str, c2: str, is_dark: bool):
        self._c1 = QColor(c1)
        self._c2 = QColor(c2)
        self._track = QColor(148, 163, 184, 42 if is_dark else 65)
        self.update()

    def set_progress(self, ratio: float, running: bool):
        self._ratio = max(0.0, min(1.0, float(ratio)))
        self._running = bool(running)
        if self._running and self._ratio > 0.0:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def dispose(self):
        self._timer.stop()

    def _tick(self):
        self._shimmer = (self._shimmer + 0.035) % 1.4
        self.update()

    def paintEvent(self, _event):
        w, h = float(self.width()), float(self.height())
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self._track)
            p.drawRoundedRect(QRectF(0, 0, w, h), h / 2.0, h / 2.0)

            fw = w * self._ratio
            if fw >= 3.0:
                grad = QLinearGradient(0, 0, fw, 0)
                grad.setColorAt(0.0, self._c1)
                grad.setColorAt(1.0, self._c2)
                p.setBrush(grad)
                p.drawRoundedRect(QRectF(0, 0, fw, h), h / 2.0, h / 2.0)

                if self._running:
                    sx = (self._shimmer - 0.2) * fw
                    sh = QLinearGradient(sx - 35, 0, sx + 35, 0)
                    sh.setColorAt(0.0, QColor(255, 255, 255, 0))
                    sh.setColorAt(0.5, QColor(255, 255, 255, 145))
                    sh.setColorAt(1.0, QColor(255, 255, 255, 0))
                    p.setBrush(sh)
                    p.drawRoundedRect(QRectF(0, 0, fw, h), h / 2.0, h / 2.0)
        finally:
            p.end()


class _TerminalLogHighlighter(QSyntaxHighlighter):
    """Syntax highlighting for terminal logs across light & dark themes."""

    def __init__(self, doc, is_dark: bool = False):
        super().__init__(doc)
        self._is_dark = is_dark
        self._build_rules()

    def set_dark(self, is_dark: bool):
        self._is_dark = is_dark
        self._build_rules()
        self.rehighlight()

    def _fmt(self, color_hex: str, bold: bool = False) -> QTextCharFormat:
        f = QTextCharFormat()
        f.setForeground(QColor(color_hex))
        if bold:
            f.setFontWeight(QFont.Weight.Bold)
        return f

    def _build_rules(self):
        d = self._is_dark
        self._fmt_time = self._fmt("#94A3B8" if d else "#64748B")
        self._fmt_acc = self._fmt("#38BDF8" if d else "#0284C7", bold=True)
        self._fmt_ok = self._fmt("#34D399" if d else "#059669", bold=True)
        self._fmt_err = self._fmt("#FB7185" if d else "#E11D48", bold=True)
        self._fmt_warn = self._fmt("#FBBF24" if d else "#D97706")
        self._fmt_addr = self._fmt("#C084FC" if d else "#6366F1")

        self._re_time = re.compile(r"\[\d{2}:\d{2}:\d{2}\]")
        self._re_acc = re.compile(r"账号\[\d+\]:")
        self._re_addr = re.compile(r"\b0x[0-9a-fA-F]{4,}[^\s]*|\b[1-9A-HJ-NP-Za-km-z]{32,44}\b")

    def highlightBlock(self, text: str):
        if any(k in text for k in ("❌", "错误", "失败", "异常", "崩溃", "HTTP 4", "HTTP 5", "HTTP错误")):
            self.setFormat(0, len(text), self._fmt_err)
        elif any(k in text for k in ("✅", "🎉", "成功", "完成")):
            self.setFormat(0, len(text), self._fmt_ok)
        elif any(k in text for k in ("⚠️", "🛡️", "🔄", "代理", "重试")):
            self.setFormat(0, len(text), self._fmt_warn)

        for rx, fmt in (
            (self._re_time, self._fmt_time),
            (self._re_acc, self._fmt_acc),
            (self._re_addr, self._fmt_addr),
        ):
            for m in rx.finditer(text):
                self.setFormat(m.start(), m.end() - m.start(), fmt)


class _PulsingDotWidget(QWidget):
    """Lightweight animated status LED."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(12, 12)
        self._color = QColor("#64748B")
        self._pulsing = False
        self._phase = 0
        self._timer = QTimer(self)
        self._timer.setInterval(90)
        self._timer.timeout.connect(self._tick)

    def set_state(self, color_hex: str, pulsing: bool):
        self._color = QColor(color_hex)
        self._pulsing = bool(pulsing)
        if self._pulsing:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
            self._phase = 0
        self.update()

    def stop(self):
        self._timer.stop()

    def _tick(self):
        self._phase = (self._phase + 1) % 20
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            cx, cy = self.width() / 2.0, self.height() / 2.0
            if self._pulsing:
                ratio = abs(10 - self._phase) / 10.0
                halo = QColor(self._color)
                halo.setAlpha(int(45 + 90 * ratio))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(halo)
                p.drawEllipse(QPointF(cx, cy), 5.6, 5.6)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self._color)
            p.drawEllipse(QPointF(cx, cy), 3.4, 3.4)
        finally:
            p.end()


class _StudioComboArrowOverlay(QWidget):
    """Crisp vector chevron overlay for QComboBox."""

    def __init__(self, combo: QComboBox, color_hex: str = "#64748B"):
        super().__init__(combo)
        self._combo = combo
        self._color = QColor(color_hex)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setGeometry(combo.rect())
        self.raise_()
        combo.installEventFilter(self)

    def set_color(self, color_hex: str):
        self._color = QColor(color_hex)
        self.update()

    def eventFilter(self, obj, event):
        if obj is self._combo and event.type() == QEvent.Type.Resize:
            self.setGeometry(self._combo.rect())
        return super().eventFilter(obj, event)

    def paintEvent(self, _event):
        w, h = float(self.width()), float(self.height())
        if w < 24 or h < 14:
            return
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            col = QColor(self._color) if self._combo.isEnabled() else QColor("#94A3B8")
            pen = QPen(col, 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            cx = w - 14.0
            cy = h / 2.0
            p.drawPolyline([QPointF(cx - 4.0, cy - 2.0), QPointF(cx, cy + 2.2), QPointF(cx + 4.0, cy - 2.0)])
        finally:
            p.end()


class _StudioToastOverlay(QFrame):
    """Floating frosted-glass toast pill."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("studioToast")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.hide()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 9, 16, 9)
        layout.setSpacing(10)

        self._accent = QFrame()
        self._accent.setFixedSize(4, 18)
        layout.addWidget(self._accent)

        self._lbl = QLabel("")
        self._lbl.setStyleSheet("color: #F8FAFC; font-size: 12px; font-weight: 600;")
        layout.addWidget(self._lbl)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_message(self, text: str, level: str = "info"):
        palette = {
            "info": ("#38BDF8", "rgba(15, 23, 42, 232)"),
            "success": ("#10B981", "rgba(12, 30, 26, 232)"),
            "warning": ("#F59E0B", "rgba(32, 24, 12, 232)"),
            "error": ("#F43F5E", "rgba(34, 14, 22, 232)"),
        }
        accent_hex, bg = palette.get(level, palette["info"])
        self.setStyleSheet(
            f"QFrame#studioToast {{ background-color: {bg}; border: 1px solid {accent_hex}; border-radius: 10px; }}"
        )
        self._accent.setStyleSheet(f"background-color: {accent_hex}; border-radius: 2px;")
        self._lbl.setText(str(text))
        self.adjustSize()

        pw = self.parentWidget().width() if self.parentWidget() else 1300
        x = max(16, (pw - self.width()) // 2)
        self.move(x, 68)
        self.raise_()
        self.show()
        self._timer.start(2600)

    def stop(self):
        self._timer.stop()


# =========================================================
# 4. 主工作台窗口 StudioMainWindow
# =========================================================
class StudioMainWindow(QMainWindow):
    """Aurora VisionOS workspace compatible with MainController."""

    themeChanged = Signal(str)
    fileDropped = Signal(str)
    meteorShowerToggled = Signal(bool)
    _is_studio_window = True

    def __init__(self, project_name: str = "TaskStudio", theme_id: str = "aurora", meteor_enabled: bool = True):
        super().__init__()
        self._theme_id = resolve_theme_id(theme_id)
        self._meteor_enabled = bool(meteor_enabled)
        self._overlay_refs: list[QObject] = []
        self._card_fx_refs: list[_GlassCardFX] = []
        self._button_fx_refs: list[_LiquidButtonFX] = []
        self._focus_fx_refs: list[_FocusGlowLineFX] = []
        self._counter_labels: list[_AnimatedCounterLabel] = []
        self._disposed = False
        self._output_dir_path = ""
        self._filter_mode = "all"
        self._search_text = ""
        self._last_status = "idle"
        self._page_fade_anim: QPropertyAnimation | None = None
        self._page_fade_target: QWidget | None = None

        self._elapsed_secs = 0
        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.setInterval(1000)
        self._elapsed_timer.timeout.connect(self._tick_elapsed)

        self.setWindowTitle(project_name)
        self.resize(1300, 830)
        self.setMinimumSize(1060, 680)
        self.setAcceptDrops(True)
        app_inst = QApplication.instance()
        if app_inst is not None:
            app_inst.setStyle("Fusion")

        self._build_actions()
        self._build_ui(project_name)
        self._meteor_overlay = _MeteorShowerOverlay(self, theme_id=self._theme_id, enabled=self._meteor_enabled)
        self._toast = _StudioToastOverlay(self)
        self._sparkle_overlay = _ClickSparkleOverlay(self)
        if self._meteor_enabled:
            self._meteor_overlay.raise_()
        self._sparkle_overlay.raise_()

        # 拖拽文件遮罩层
        self._drop_overlay = QFrame(self)
        self._drop_overlay.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._drop_overlay.hide()
        do_l = QVBoxLayout(self._drop_overlay)
        lbl_drop = QLabel("松开鼠标立即导入账号文件 (.txt)")
        lbl_drop.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_drop.setStyleSheet("color: #38BDF8; font-size: 20px; font-weight: 800;")
        do_l.addWidget(lbl_drop)

        app = QApplication.instance()
        if app is not None:
            app.applicationStateChanged.connect(self._sync_fx_pause)

        self.apply_studio_theme(self._theme_id, emit_signal=False)
        self.refresh_dynamic_controls()

        # 避免搜索框在启动时抢焦点
        QTimer.singleShot(0, lambda: self.btn_yanghao_start.setFocus() if _qt_is_valid(self) else None)

    @property
    def _is_studio_dark(self) -> bool:
        return bool(STUDIO_THEMES[self._theme_id]["is_dark"])

    def get_studio_theme(self) -> str:
        return self._theme_id

    def _build_actions(self):
        menubar = self.menuBar()
        self.menu = menubar.addMenu("操作")
        self.menu.setObjectName("menu")

        defs = [
            ("yanghao_start", "开始"),
            ("yanghao_stop", "结束"),
            ("yanghao_wait", "暂停"),
            ("yanghao_recover", "恢复"),
            ("import_file", "导入文件"),
            ("daochuwenben", "导出文件"),
            ("actionVPN", "VPN / 本地代理配置"),
            ("actionEmail", "配置邮箱"),
        ]
        for obj_name, text in defs:
            act = QAction(text, self)
            act.setObjectName(obj_name)
            setattr(self, obj_name, act)
            self.menu.addAction(act)

    def _build_ui(self, project_name: str):
        central = QWidget(self)
        central.setObjectName("centralwidget")
        self.setCentralWidget(central)

        self._backdrop = _AuroraLiveCanvas(central, theme_id=self._theme_id)
        self._backdrop.lower()

        root_h = QHBoxLayout(central)
        root_h.setContentsMargins(0, 0, 0, 0)
        root_h.setSpacing(0)

        # ================= 左侧玻璃导航栏 =================
        sidebar = QFrame()
        sidebar.setObjectName("studioSidebar")
        sidebar.setFixedWidth(244)
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(14, 16, 14, 14)
        sb_layout.setSpacing(9)

        # 品牌头部（3D 水晶徽标）
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        self._brand_emblem = _FloatingEmblemWidget(size=40, floating=False)
        brand_row.addWidget(self._brand_emblem)
        brand_txt = QVBoxLayout()
        brand_txt.setSpacing(2)
        lbl_b = QLabel("TaskStudio")
        lbl_b.setObjectName("lblBrandTitle")
        pill_row = QHBoxLayout()
        pill_row.setContentsMargins(0, 0, 0, 0)
        lbl_badge = QLabel("AURORA PRO")
        lbl_badge.setObjectName("lblBrandBadgePill")
        pill_row.addWidget(lbl_badge)
        pill_row.addStretch(1)
        brand_txt.addWidget(lbl_b)
        brand_txt.addLayout(pill_row)
        brand_row.addLayout(brand_txt, 1)
        sb_layout.addLayout(brand_row)

        # 项目快速切换
        lbl_proj_sec = QLabel("当前项目")
        lbl_proj_sec.setObjectName("lblSidebarSection")
        sb_layout.addWidget(lbl_proj_sec)

        self.combo_project_switcher = QComboBox()
        self.combo_project_switcher.setObjectName("combo_project_switcher")
        sb_layout.addWidget(self.combo_project_switcher)

        # 工作区导航 + 滑动指示条
        lbl_nav_sec = QLabel("工作区")
        lbl_nav_sec.setObjectName("lblSidebarSection")
        sb_layout.addWidget(lbl_nav_sec)

        self._nav_container = QWidget()
        self._nav_container.setStyleSheet("background: transparent;")
        nav_v = QVBoxLayout(self._nav_container)
        nav_v.setContentsMargins(0, 0, 0, 0)
        nav_v.setSpacing(4)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_defs = [
            ("工作台", 0, "grid"),
            ("参数配置", 1, "sliders"),
            ("批量生成", 2, "sparkles"),
        ]
        self._nav_buttons: list[QPushButton] = []
        for idx, (label, page_idx, _icon) in enumerate(self._nav_defs):
            btn = QPushButton(f"  {label}")
            btn.setObjectName("navBtn")
            btn.setCheckable(True)
            btn.setChecked(idx == 0)
            self._nav_group.addButton(btn, page_idx)
            nav_v.addWidget(btn)
            self._nav_buttons.append(btn)

        self._nav_indicator = QFrame(self._nav_container)
        self._nav_indicator.setFixedSize(4, 20)
        self._nav_indicator.move(5, 8)
        self._nav_indicator.raise_()
        self._nav_anim = QPropertyAnimation(self._nav_indicator, b"geometry", self)
        self._nav_anim.setDuration(210)
        self._nav_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._nav_group.idClicked.connect(self._on_nav_clicked)
        sb_layout.addWidget(self._nav_container)

        # 系统工具
        lbl_sys_sec = QLabel("网络与系统")
        lbl_sys_sec.setObjectName("lblSidebarSection")
        sb_layout.addWidget(lbl_sys_sec)

        self._tool_defs = [
            ("btn_open_vpn", "VPN / 本地代理", "shield"),
            ("btn_open_proxy", "动态代理 / IP 池", "globe"),
            ("btn_open_system", "系统与输出目录", "settings"),
            ("btn_open_new_instance", "多开新窗口", "window_plus"),
        ]
        for obj_name, text, _icon in self._tool_defs:
            b = QPushButton(f"  {text}")
            b.setObjectName("sidebarToolBtn")
            setattr(self, obj_name, b)
            sb_layout.addWidget(b)

        # 皮肤切换
        lbl_theme_sec = QLabel("界面主题")
        lbl_theme_sec.setObjectName("lblSidebarSection")
        sb_layout.addWidget(lbl_theme_sec)

        theme_row = QHBoxLayout()
        theme_row.setSpacing(5)
        self._theme_group = QButtonGroup(self)
        self._theme_group.setExclusive(True)
        self._theme_btns: dict[str, QPushButton] = {}
        for tid, short_name in (("aurora", "晴空"), ("twilight", "暮光"), ("prism", "棱镜")):
            tb = QPushButton(short_name)
            tb.setObjectName("themePillBtn")
            tb.setCheckable(True)
            tb.setChecked(tid == self._theme_id)
            tb.clicked.connect(lambda _c=False, t_id=tid: self.apply_studio_theme(t_id, emit_signal=True))
            self._theme_group.addButton(tb)
            theme_row.addWidget(tb, 1)
            self._theme_btns[tid] = tb
        sb_layout.addLayout(theme_row)

        self.btn_toggle_meteor = QPushButton("✦ 流星雨特效：已开启" if self._meteor_enabled else "✦ 流星雨特效：已关闭")
        self.btn_toggle_meteor.setObjectName("themePillBtn")
        self.btn_toggle_meteor.setCheckable(True)
        self.btn_toggle_meteor.setChecked(self._meteor_enabled)
        self.btn_toggle_meteor.clicked.connect(self._on_meteor_toggle_clicked)
        sb_layout.addWidget(self.btn_toggle_meteor)

        sb_layout.addStretch(1)

        # 底部状态遥测卡
        status_card = QFrame()
        status_card.setObjectName("studioStatusCard")
        self._attach_card_fx(status_card, with_shadow=False)
        sc_layout = QVBoxLayout(status_card)
        sc_layout.setContentsMargins(12, 10, 12, 10)
        sc_layout.setSpacing(5)

        st_top = QHBoxLayout()
        st_top.setSpacing(8)
        self._dot = _PulsingDotWidget()
        self._dot.set_state("#64748B", False)
        self._lbl_status_val = QLabel("待命中")
        self._lbl_status_val.setObjectName("lblStatusValue")
        self._lbl_elapsed = QLabel("00:00:00")
        self._lbl_elapsed.setObjectName("lblElapsedTime")
        st_top.addWidget(self._dot)
        st_top.addWidget(self._lbl_status_val, 1)
        st_top.addWidget(self._lbl_elapsed)
        sc_layout.addLayout(st_top)

        self._lbl_status_meta = QLabel("模式: -  |  并发: 5")
        self._lbl_status_meta.setObjectName("lblStatusMeta")
        sc_layout.addWidget(self._lbl_status_meta)
        sb_layout.addWidget(status_card)

        root_h.addWidget(sidebar)

        # ================= 右侧主区 =================
        right_w = QWidget()
        right_w.setStyleSheet("background: transparent;")
        right_v = QVBoxLayout(right_w)
        right_v.setContentsMargins(0, 0, 0, 0)
        right_v.setSpacing(0)

        top_bar = QFrame()
        top_bar.setObjectName("studioTopBar")
        top_bar.setFixedHeight(60)
        tb_layout = QHBoxLayout(top_bar)
        tb_layout.setContentsMargins(18, 8, 18, 8)
        tb_layout.setSpacing(9)

        self.lbl_project_title = QLabel(project_name)
        self.lbl_project_title.setObjectName("lbl_project_title")
        tb_layout.addWidget(self.lbl_project_title)

        lbl_mode_tag = QLabel("执行模式")
        lbl_mode_tag.setObjectName("lblPillTag")
        tb_layout.addWidget(lbl_mode_tag)

        self.comboBox_workerType = QComboBox()
        self.comboBox_workerType.setObjectName("comboBox_workerType")
        self.comboBox_workerType.setMinimumWidth(155)
        tb_layout.addWidget(self.comboBox_workerType)

        tb_layout.addStretch(1)

        self.btn_import_file = QPushButton(" 导入账号")
        self.btn_import_file.setObjectName("btn_import_file")
        self.btn_import_file.clicked.connect(self.import_file.trigger)

        self.btn_export_file = QPushButton(" 导出未完成")
        self.btn_export_file.setObjectName("btn_export_file")
        self.btn_export_file.clicked.connect(self.daochuwenben.trigger)

        self.btn_yanghao_start = QPushButton(" 开始运行")
        self.btn_yanghao_start.setObjectName("btn_yanghao_start")
        self.btn_yanghao_start.clicked.connect(self.yanghao_start.trigger)

        self.btn_yanghao_pause = QPushButton(" 暂停")
        self.btn_yanghao_pause.setObjectName("btn_yanghao_pause")
        self.btn_yanghao_pause.clicked.connect(self.yanghao_wait.trigger)

        self.btn_yanghao_resume = QPushButton(" 恢复")
        self.btn_yanghao_resume.setObjectName("btn_yanghao_resume")
        self.btn_yanghao_resume.clicked.connect(self.yanghao_recover.trigger)

        self.btn_yanghao_stop = QPushButton(" 停止")
        self.btn_yanghao_stop.setObjectName("btn_yanghao_stop")
        self.btn_yanghao_stop.clicked.connect(self.yanghao_stop.trigger)

        for b in (
            self.btn_import_file,
            self.btn_export_file,
            self.btn_yanghao_start,
            self.btn_yanghao_pause,
            self.btn_yanghao_resume,
            self.btn_yanghao_stop,
        ):
            tb_layout.addWidget(b)

        self._button_fx_refs.append(_LiquidButtonFX(self.btn_import_file, "#38BDF8", breathing=False))
        self._button_fx_refs.append(_LiquidButtonFX(self.btn_export_file, "#818CF8", breathing=False))
        self._button_fx_refs.append(_LiquidButtonFX(self.btn_yanghao_start, "#10B981", breathing=True))
        self._button_fx_refs.append(_LiquidButtonFX(self.btn_yanghao_stop, "#F43F5E", breathing=False))

        right_v.addWidget(top_bar)

        self.stackedMain = QStackedWidget()
        self.stackedMain.setObjectName("stackedMain")
        self.stackedMain.addWidget(self._build_workspace_page())
        self.stackedMain.addWidget(self._build_settings_page())
        self.stackedMain.addWidget(self._build_batch_page())
        right_v.addWidget(self.stackedMain, 1)

        root_h.addWidget(right_w, 1)
        self.statusBar()

        self.comboBox_workerType.currentTextChanged.connect(lambda _t: self._refresh_status_meta())
        self.lineEdit_register_thread.textChanged.connect(lambda _t: self._refresh_status_meta())
        self._refresh_status_meta()

    def _attach_card_fx(self, widget: QWidget, with_shadow: bool = True):
        widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._card_fx_refs.append(_GlassCardFX(widget, with_shadow=with_shadow))

    def _build_workspace_page(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 12, 16, 14)
        layout.setSpacing(10)

        # KPI 卡片 + 环形进度仪表盘
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self._kpi_icon_labels: list[tuple[QLabel, str, str]] = []
        kpi_defs = [
            ("总账号数", "lbl_stat_total", "lbl_sub_total", "已导入队列", "users", "#64748B"),
            ("已完成", "lbl_stat_done", "lbl_sub_done", "成功率 0%", "check", "#10B981"),
            ("异常失败", "lbl_stat_fail", "lbl_sub_fail", "支持一键导出", "alert", "#F43F5E"),
            ("剩余待跑", "lbl_stat_remain", "lbl_sub_remain", "等待调度", "bolt", "#0EA5E9"),
        ]
        for title, val_attr, sub_attr, sub_txt, icon_name, accent_hex in kpi_defs:
            card = QFrame()
            card.setObjectName("kpiCard")
            self._attach_card_fx(card)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(14, 10, 14, 10)
            cl.setSpacing(3)

            hdr = QHBoxLayout()
            t = QLabel(title)
            t.setObjectName("kpiTitle")
            icon_lbl = QLabel()
            icon_lbl.setFixedSize(22, 22)
            icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon_lbl.setStyleSheet("background-color: rgba(148, 163, 184, 30); border-radius: 6px;")
            self._kpi_icon_labels.append((icon_lbl, icon_name, accent_hex))
            hdr.addWidget(t)
            hdr.addStretch(1)
            hdr.addWidget(icon_lbl)
            cl.addLayout(hdr)

            v = _AnimatedCounterLabel("0")
            v.setObjectName(val_attr)
            setattr(self, val_attr, v)
            self._counter_labels.append(v)
            cl.addWidget(v)

            s = QLabel(sub_txt)
            s.setObjectName("kpiSub")
            setattr(self, sub_attr, s)
            cl.addWidget(s)
            kpi_row.addWidget(card, 1)

        # 第 5 格：环形完成度仪表盘
        ring_card = QFrame()
        ring_card.setObjectName("kpiCard")
        ring_card.setFixedWidth(132)
        self._attach_card_fx(ring_card)
        rl = QHBoxLayout(ring_card)
        rl.setContentsMargins(10, 8, 10, 8)
        rl.setSpacing(8)
        self._ring_gauge = _CircularProgressRing()
        rl.addWidget(self._ring_gauge)
        r_txt = QVBoxLayout()
        r_txt.setSpacing(2)
        lbl_rt = QLabel("完成度")
        lbl_rt.setObjectName("kpiTitle")
        self._lbl_ring_sub = QLabel("待启动")
        self._lbl_ring_sub.setObjectName("kpiSub")
        r_txt.addStretch(1)
        r_txt.addWidget(lbl_rt)
        r_txt.addWidget(self._lbl_ring_sub)
        r_txt.addStretch(1)
        rl.addLayout(r_txt)
        kpi_row.addWidget(ring_card)
        layout.addLayout(kpi_row)

        # 霓虹任务进度条
        prog_row = QHBoxLayout()
        prog_row.setContentsMargins(2, 0, 2, 0)
        prog_row.setSpacing(10)
        lbl_p = QLabel("任务进度")
        lbl_p.setObjectName("kpiTitle")
        self._progress_bar = _NeonProgressBar()
        self._lbl_progress_pct = QLabel("0%")
        self._lbl_progress_pct.setObjectName("lblElapsedTime")
        prog_row.addWidget(lbl_p)
        prog_row.addWidget(self._progress_bar, 1)
        prog_row.addWidget(self._lbl_progress_pct)
        layout.addLayout(prog_row)

        # 队列 + 终端分割器
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setHandleWidth(6)

        tbl_card = QFrame()
        tbl_card.setObjectName("surfaceCard")
        self._attach_card_fx(tbl_card)
        tc_l = QVBoxLayout(tbl_card)
        tc_l.setContentsMargins(12, 10, 12, 12)
        tc_l.setSpacing(8)

        tc_hdr = QHBoxLayout()
        tc_hdr.setSpacing(8)
        lbl_th = QLabel("账号执行队列")
        lbl_th.setObjectName("cardHeaderTitle")
        tc_hdr.addWidget(lbl_th)

        self.edit_table_search = QLineEdit()
        self.edit_table_search.setObjectName("edit_table_search")
        self.edit_table_search.setPlaceholderText("搜索任务 / 标识 / 状态...")
        self.edit_table_search.setFixedWidth(220)
        self.edit_table_search.textChanged.connect(self._on_search_changed)
        tc_hdr.addWidget(self.edit_table_search)

        self._filter_group = QButtonGroup(self)
        self._filter_group.setExclusive(True)
        for mode, label in (("all", "全部"), ("done", "已完成"), ("fail", "失败"), ("pending", "待跑")):
            fb = QPushButton(label)
            fb.setObjectName("filterPillBtn")
            fb.setCheckable(True)
            fb.setChecked(mode == "all")
            fb.clicked.connect(lambda _c=False, m=mode: self._on_filter_changed(m))
            self._filter_group.addButton(fb)
            tc_hdr.addWidget(fb)

        tc_hdr.addStretch(1)
        lbl_hint = QLabel("支持直接拖拽 .txt 到窗口导入  |  右键行可重置 / 重跑")
        lbl_hint.setObjectName("cardHeaderHint")
        tc_hdr.addWidget(lbl_hint)
        tc_l.addLayout(tc_hdr)

        # 表格容器 + 空状态引导卡
        self._tbl_host = QWidget()
        self._tbl_host.setStyleSheet("background: transparent;")
        th_grid = QGridLayout(self._tbl_host)
        th_grid.setContentsMargins(0, 0, 0, 0)

        self.tableWidget_yanghao = QTableWidget()
        self.tableWidget_yanghao.setObjectName("tableWidget_yanghao")
        self.tableWidget_yanghao.setColumnCount(5)
        self.tableWidget_yanghao.setHorizontalHeaderLabels(["序号", "信息一", "信息二", "信息三", "状态"])
        self.tableWidget_yanghao.setAlternatingRowColors(True)
        self.tableWidget_yanghao.verticalHeader().setVisible(False)
        self.tableWidget_yanghao.verticalHeader().setDefaultSectionSize(35)
        th_grid.addWidget(self.tableWidget_yanghao, 0, 0)

        self._empty_overlay = QWidget(self._tbl_host)
        self._empty_overlay.setStyleSheet("background: transparent;")
        eo_l = QVBoxLayout(self._empty_overlay)
        eo_l.setAlignment(Qt.AlignmentFlag.AlignCenter)
        eo_l.setSpacing(6)
        self._empty_emblem = _FloatingEmblemWidget(size=60, floating=True)
        eo_l.addWidget(self._empty_emblem, 0, Qt.AlignmentFlag.AlignHCenter)
        lbl_eo_title = QLabel("账号队列为空")
        lbl_eo_title.setObjectName("cardHeaderTitle")
        lbl_eo_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_eo_sub = QLabel("将 .txt 账号文件直接拖进窗口，或点击下方按钮快速导入")
        lbl_eo_sub.setObjectName("cardHeaderHint")
        lbl_eo_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.btn_empty_import = QPushButton(" 立即导入账号")
        self.btn_empty_import.setFixedWidth(150)
        self.btn_empty_import.clicked.connect(self.import_file.trigger)
        self._button_fx_refs.append(_LiquidButtonFX(self.btn_empty_import, "#0EA5E9", breathing=False))
        eo_l.addWidget(lbl_eo_title)
        eo_l.addWidget(lbl_eo_sub)
        eo_l.addWidget(self.btn_empty_import, 0, Qt.AlignmentFlag.AlignHCenter)
        th_grid.addWidget(self._empty_overlay, 0, 0)

        tc_l.addWidget(self._tbl_host, 1)
        splitter.addWidget(tbl_card)

        # 实时终端卡
        log_card = QFrame()
        log_card.setObjectName("surfaceCard")
        self._attach_card_fx(log_card)
        lc_l = QVBoxLayout(log_card)
        lc_l.setContentsMargins(12, 10, 12, 12)
        lc_l.setSpacing(8)

        lc_hdr = QHBoxLayout()
        lc_hdr.setSpacing(8)
        lbl_lh = QLabel("实时运行终端")
        lbl_lh.setObjectName("cardHeaderTitle")
        lc_hdr.addWidget(lbl_lh)
        lc_hdr.addStretch(1)

        self.btn_open_output_dir = QPushButton(" 打开输出目录")
        self.btn_open_output_dir.setFixedHeight(26)
        self.btn_open_output_dir.clicked.connect(self._open_output_dir)

        self.btn_copy_log = QPushButton(" 复制日志")
        self.btn_copy_log.setFixedHeight(26)
        self.btn_copy_log.clicked.connect(self._copy_logs)

        self.btn_clear_log = QPushButton(" 清空")
        self.btn_clear_log.setFixedHeight(26)

        for b in (self.btn_open_output_dir, self.btn_copy_log, self.btn_clear_log):
            lc_hdr.addWidget(b)
        lc_l.addLayout(lc_hdr)

        self.logtextEdit = QTextEdit()
        self.logtextEdit.setObjectName("logtextEdit")
        self.logtextEdit.setReadOnly(True)
        self._log_highlighter = _TerminalLogHighlighter(self.logtextEdit.document(), is_dark=self._is_studio_dark)
        self.btn_clear_log.clicked.connect(self.logtextEdit.clear)
        lc_l.addWidget(self.logtextEdit, 1)
        splitter.addWidget(log_card)

        splitter.setStretchFactor(0, 6)
        splitter.setStretchFactor(1, 4)
        layout.addWidget(splitter, 1)
        return page

    def _build_settings_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        body = QWidget()
        body.setStyleSheet("background: transparent;")
        grid = QGridLayout(body)
        grid.setContentsMargins(18, 16, 18, 18)
        grid.setSpacing(14)

        gb_extra = QGroupBox("项目专属参数")
        gb_extra.setObjectName("groupBox_project_fields")
        self._attach_card_fx(gb_extra)
        form_extra = QFormLayout(gb_extra)
        form_extra.setObjectName("projectFieldsLayout")
        form_extra.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form_extra.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form_extra.setHorizontalSpacing(12)
        form_extra.setVerticalSpacing(10)
        self.projectFieldsLayout = form_extra

        self.label_no_extra_fields = QLabel("当前项目无额外专属参数")
        self.label_no_extra_fields.setObjectName("label_no_extra_fields")
        self.label_no_extra_fields.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_no_extra_fields.setStyleSheet("padding: 14px 4px;")
        form_extra.addRow(self.label_no_extra_fields)
        grid.addWidget(gb_extra, 0, 0)

        gb_net = QGroupBox("网络与代理模式")
        gb_net.setObjectName("groupBox_3")
        self._attach_card_fx(gb_net)
        net_v = QVBoxLayout(gb_net)
        net_v.setSpacing(12)

        radio_row = QHBoxLayout()
        self.radioButton_noproxy = QRadioButton("不切换代理")
        self.radioButton_noproxy.setObjectName("radioButton_noproxy")
        self.radioButton_Virtual_proxy = QRadioButton("虚拟代理")
        self.radioButton_Virtual_proxy.setObjectName("radioButton_Virtual_proxy")
        self.radioButton_proxy = QRadioButton("动态代理")
        self.radioButton_proxy.setObjectName("radioButton_proxy")
        self.radioButton_proxy.setChecked(True)
        radio_row.addWidget(self.radioButton_noproxy)
        radio_row.addWidget(self.radioButton_Virtual_proxy)
        radio_row.addWidget(self.radioButton_proxy)
        radio_row.addStretch(1)
        net_v.addLayout(radio_row)

        f_net = QFormLayout()
        f_net.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        f_net.setHorizontalSpacing(12)
        self.lineEdit_proxy = QLineEdit()
        self.lineEdit_proxy.setObjectName("lineEdit_proxy")
        f_net.addRow(QLabel("覆盖代理"), self.lineEdit_proxy)
        net_v.addLayout(f_net)

        proxy_btn_row = QHBoxLayout()
        self.btn_proxy_dialog_inline = QPushButton("配置全局隧道 / IP 池...")
        self.btn_proxy_dialog_inline.setObjectName("btn_proxy_dialog_inline")
        proxy_btn_row.addStretch(1)
        proxy_btn_row.addWidget(self.btn_proxy_dialog_inline)
        net_v.addLayout(proxy_btn_row)
        net_v.addStretch(1)
        grid.addWidget(gb_net, 0, 1)

        gb_common = QGroupBox("通用参数")
        gb_common.setObjectName("groupBox_4")
        self._attach_card_fx(gb_common)
        common_v = QVBoxLayout(gb_common)
        common_v.setSpacing(10)

        self.widget_invite_row = QWidget()
        self.widget_invite_row.setObjectName("widget_invite_row")
        inv_l = QHBoxLayout(self.widget_invite_row)
        inv_l.setContentsMargins(0, 0, 0, 0)
        inv_l.setSpacing(10)
        lbl_inv = QLabel("邀请内容")
        lbl_inv.setFixedWidth(72)
        self.lineEdit_invatecode = QLineEdit()
        self.lineEdit_invatecode.setObjectName("lineEdit_invatecode")
        self.lineEdit_invatecode.setPlaceholderText("邀请码 / 邀请链接")
        inv_l.addWidget(lbl_inv)
        inv_l.addWidget(self.lineEdit_invatecode, 1)
        common_v.addWidget(self.widget_invite_row)

        self.widget_apikey_row = QWidget()
        self.widget_apikey_row.setObjectName("widget_apikey_row")
        ak_l = QHBoxLayout(self.widget_apikey_row)
        ak_l.setContentsMargins(0, 0, 0, 0)
        ak_l.setSpacing(10)
        lbl_ak = QLabel("API_KEY")
        lbl_ak.setFixedWidth(72)
        self.lineEdit_dama_apikey = QLineEdit()
        self.lineEdit_dama_apikey.setObjectName("lineEdit_dama_apikey")
        self.lineEdit_dama_apikey.setPlaceholderText("第三方接口 Key（可选）")
        ak_l.addWidget(lbl_ak)
        ak_l.addWidget(self.lineEdit_dama_apikey, 1)
        common_v.addWidget(self.widget_apikey_row)
        common_v.addStretch(1)
        grid.addWidget(gb_common, 1, 0)

        gb_run = QGroupBox("运行与输出")
        gb_run.setObjectName("groupBox_5")
        self._attach_card_fx(gb_run)
        run_v = QVBoxLayout(gb_run)
        run_v.setSpacing(12)

        f_run = QFormLayout()
        f_run.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        f_run.setHorizontalSpacing(12)
        self.lineEdit_register_thread = QLineEdit("5")
        self.lineEdit_register_thread.setObjectName("lineEdit_register_thread")
        self.lineEdit_register_thread.setAlignment(Qt.AlignmentFlag.AlignCenter)
        f_run.addRow(QLabel("并发线程数"), self.lineEdit_register_thread)

        self.lbl_output_dir = QLineEdit("-")
        self.lbl_output_dir.setReadOnly(True)
        self.lbl_output_dir.setStyleSheet("font-size: 12px;")
        f_run.addRow(QLabel("输出目录"), self.lbl_output_dir)
        run_v.addLayout(f_run)

        sys_btn_row = QHBoxLayout()
        self.btn_system_dialog_inline = QPushButton("修改输出目录与系统参数...")
        self.btn_system_dialog_inline.setObjectName("btn_system_dialog_inline")
        sys_btn_row.addStretch(1)
        sys_btn_row.addWidget(self.btn_system_dialog_inline)
        run_v.addLayout(sys_btn_row)
        run_v.addStretch(1)
        grid.addWidget(gb_run, 1, 1)

        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(2, 1)

        scroll.setWidget(body)
        return scroll

    def _build_batch_page(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)

        top_card = QFrame()
        top_card.setObjectName("surfaceCard")
        self._attach_card_fx(top_card)
        tc_l = QVBoxLayout(top_card)
        tc_l.setContentsMargins(16, 14, 16, 14)
        tc_l.setSpacing(10)

        self.widget_batch_settings = QWidget()
        self.widget_batch_settings.setObjectName("widget_batch_settings")
        bs_l = QGridLayout(self.widget_batch_settings)
        bs_l.setContentsMargins(0, 0, 0, 0)
        bs_l.setHorizontalSpacing(12)
        bs_l.setVerticalSpacing(10)

        self.lineEdit_register_num = QLineEdit("100")
        self.lineEdit_register_num.setObjectName("lineEdit_register_num")
        self.lineEdit_register_num.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.checkBox_password = QCheckBox("随机密码")
        self.checkBox_password.setObjectName("checkBox_password")
        self.checkBox_password.setChecked(True)

        self.lineEdit_register_jiemanum = QLineEdit("20")
        self.lineEdit_register_jiemanum.setObjectName("lineEdit_register_jiemanum")
        self.lineEdit_register_jiemanum.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.checkBox_neizhi_info = QCheckBox("内置信息")
        self.checkBox_neizhi_info.setObjectName("checkBox_neizhi_info")
        self.checkBox_neizhi_info.setChecked(True)

        self.lineEdit_register_password = QLineEdit("Qq123456@")
        self.lineEdit_register_password.setObjectName("lineEdit_register_password")
        self.lineEdit_register_password.setAlignment(Qt.AlignmentFlag.AlignCenter)

        bs_l.addWidget(QLabel("生成数量"), 0, 0)
        bs_l.addWidget(self.lineEdit_register_num, 0, 1)
        bs_l.addWidget(self.checkBox_password, 0, 2)
        bs_l.addWidget(QLabel("重试次数"), 0, 3)
        bs_l.addWidget(self.lineEdit_register_jiemanum, 0, 4)
        bs_l.addWidget(self.checkBox_neizhi_info, 0, 5)
        bs_l.addWidget(QLabel("固定密码"), 1, 0)
        bs_l.addWidget(self.lineEdit_register_password, 1, 1, 1, 2)

        self.pushButton_start = QPushButton(" 开始生成")
        self.pushButton_start.setObjectName("pushButton_start")
        self.pushButton_start.setMinimumWidth(116)
        self.pushButton_stop = QPushButton(" 停止生成")
        self.pushButton_stop.setObjectName("pushButton_stop")
        self.pushButton_stop.setMinimumWidth(116)
        self._button_fx_refs.append(_LiquidButtonFX(self.pushButton_start, "#10B981", breathing=False))
        self._button_fx_refs.append(_LiquidButtonFX(self.pushButton_stop, "#F43F5E", breathing=False))

        bs_l.addWidget(self.pushButton_start, 1, 4)
        bs_l.addWidget(self.pushButton_stop, 1, 5)
        tc_l.addWidget(self.widget_batch_settings)
        layout.addWidget(top_card)

        tbl_card = QFrame()
        tbl_card.setObjectName("surfaceCard")
        self._attach_card_fx(tbl_card)
        tb_l = QVBoxLayout(tbl_card)
        tb_l.setContentsMargins(12, 10, 12, 12)
        tb_l.setSpacing(8)
        hdr = QLabel("批量生成结果")
        hdr.setObjectName("cardHeaderTitle")
        tb_l.addWidget(hdr)

        self.tableWidget = QTableWidget()
        self.tableWidget.setObjectName("tableWidget")
        self.tableWidget.setColumnCount(3)
        self.tableWidget.setHorizontalHeaderLabels(["账号", "密码", "状态"])
        self.tableWidget.setAlternatingRowColors(True)
        self.tableWidget.verticalHeader().setVisible(False)
        self.tableWidget.verticalHeader().setDefaultSectionSize(34)
        tb_l.addWidget(self.tableWidget, 1)
        layout.addWidget(tbl_card, 1)
        return page

    # =========================================================
    # 5. 主题切换 & 图标/特效同步
    # =========================================================
    def apply_studio_theme(self, theme_id: str, emit_signal: bool = True):
        tid = resolve_theme_id(theme_id)
        self._theme_id = tid
        t = STUDIO_THEMES[tid]

        for k, tb in self._theme_btns.items():
            tb.blockSignals(True)
            tb.setChecked(k == tid)
            tb.blockSignals(False)

        self.setStyleSheet(build_studio_qss(tid))
        pal = QPalette()
        pal.setColor(QPalette.ColorRole.WindowText, QColor(t["text_primary"]))
        pal.setColor(QPalette.ColorRole.Text, QColor(t["text_primary"]))
        pal.setColor(QPalette.ColorRole.ButtonText, QColor(t["text_primary"]))
        pal.setColor(QPalette.ColorRole.Button, QColor(t["menu_bg"]))
        pal.setColor(QPalette.ColorRole.Base, QColor(t["menu_bg"]))
        pal.setColor(QPalette.ColorRole.Window, QColor(t["menu_bg"]))
        pal.setColor(QPalette.ColorRole.Highlight, QColor(t["accent"]))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
        self.setPalette(pal)
        start_css = (
            "QPushButton { background-color: #10B981; border: 1px solid #059669; "
            "border-radius: 9px; color: #FFFFFF; font-weight: 700; padding: 6px 14px; }"
            "QPushButton:hover { background-color: #059669; border-color: #34D399; }"
            "QPushButton:disabled { background-color: rgba(16, 185, 129, 75); color: rgba(255,255,255,160); }"
        )
        stop_css = (
            "QPushButton { background-color: #F43F5E; border: 1px solid #E11D48; "
            "border-radius: 9px; color: #FFFFFF; font-weight: 700; padding: 6px 14px; }"
            "QPushButton:hover { background-color: #E11D48; border-color: #FB7185; }"
        )
        for b in (self.btn_yanghao_start, self.pushButton_start):
            b.setStyleSheet(start_css)
        for b in (self.btn_yanghao_stop, self.pushButton_stop):
            b.setStyleSheet(stop_css)

        self.btn_empty_import.setStyleSheet(
            f"QPushButton {{ background-color: {t['accent']}; border: none; border-radius: 9px; "
            f"color: #FFFFFF; font-weight: 700; padding: 8px 16px; }}"
            f"QPushButton:hover {{ background-color: {t['accent_2']}; }}"
        )

        self._backdrop.set_theme(tid)
        if hasattr(self, "_meteor_overlay"):
            self._meteor_overlay.set_theme(tid)
            if emit_signal and self._meteor_enabled:
                self._meteor_overlay.trigger_burst(5)
        self._sparkle_overlay.set_accent(t["accent"])
        self._progress_bar.set_theme_colors(t["accent"], t["accent_3"], t["is_dark"])
        self._ring_gauge.set_theme(t["accent"], t["accent_3"], t["text_primary"], t["is_dark"])
        self._log_highlighter.set_dark(t["is_dark"])
        self._nav_indicator.setStyleSheet(f"background-color: {t['accent']}; border-radius: 2px;")

        for fx in self._card_fx_refs:
            fx.set_colors(t["accent"], t["accent_2"], t["is_dark"])
        for fx in self._focus_fx_refs:
            fx.set_colors(t["accent"], t["accent_2"])

        fg_nav = t["accent"] if t["is_dark"] else t["text_secondary"]
        for btn, (_lbl, _idx, icon_name) in zip(self._nav_buttons, self._nav_defs):
            btn.setIcon(_make_icon(icon_name, fg_nav, 15))

        for obj_name, _text, icon_name in self._tool_defs:
            btn = getattr(self, obj_name, None)
            if btn is not None:
                btn.setIcon(_make_icon(icon_name, t["text_secondary"], 14))

        for btn, icon_name, col in (
            (self.btn_import_file, "upload", t["accent"]),
            (self.btn_export_file, "download", t["text_secondary"]),
            (self.btn_yanghao_start, "play", "#FFFFFF"),
            (self.btn_yanghao_pause, "pause", t["text_secondary"]),
            (self.btn_yanghao_resume, "play", t["text_secondary"]),
            (self.btn_yanghao_stop, "stop", "#FFFFFF"),
            (self.pushButton_start, "play", "#FFFFFF"),
            (self.pushButton_stop, "stop", "#FFFFFF"),
            (self.btn_open_output_dir, "folder", t["accent"]),
            (self.btn_copy_log, "copy", t["text_secondary"]),
            (self.btn_clear_log, "trash", "#F43F5E"),
            (self.btn_empty_import, "upload", "#FFFFFF"),
        ):
            btn.setIcon(_make_icon(icon_name, col, 14))

        for lbl, icon_name, accent_hex in self._kpi_icon_labels:
            lbl.setPixmap(_make_icon(icon_name, accent_hex, 14).pixmap(14, 14))

        for ov in self._overlay_refs:
            if hasattr(ov, "set_color"):
                ov.set_color(t["text_muted"])

        if emit_signal:
            self.themeChanged.emit(tid)

    # =========================================================
    # 6. 交互、拖拽导入、统计与兼容 API
    # =========================================================
    def _on_meteor_toggle_clicked(self, checked: bool):
        self._meteor_enabled = bool(checked)
        self.btn_toggle_meteor.setText("✦ 流星雨特效：已开启" if self._meteor_enabled else "✦ 流星雨特效：已关闭")
        if hasattr(self, "_meteor_overlay"):
            self._meteor_overlay.set_enabled(self._meteor_enabled)
            if self._meteor_enabled:
                self._meteor_overlay.raise_()
                self._sparkle_overlay.raise_()
        self.meteorShowerToggled.emit(self._meteor_enabled)

    def _on_nav_clicked(self, page_idx: int):
        if 0 <= page_idx < self.stackedMain.count():
            self.stackedMain.setCurrentIndex(page_idx)
            if 0 <= page_idx < len(self._nav_buttons):
                target_btn = self._nav_buttons[page_idx]
                g = target_btn.geometry()
                if g.height() > 0:
                    start_r = self._nav_indicator.geometry()
                    end_r = QRect(5, g.y() + (g.height() - 20) // 2, 4, 20)
                    self._nav_anim.stop()
                    self._nav_anim.setStartValue(start_r)
                    self._nav_anim.setEndValue(end_r)
                    self._nav_anim.start()
            if self._page_fade_anim is not None:
                try:
                    self._page_fade_anim.stop()
                except RuntimeError:
                    pass
                self._page_fade_anim = None
            if self._page_fade_target is not None and _qt_is_valid(self._page_fade_target):
                self._page_fade_target.setGraphicsEffect(None)
                self._page_fade_target = None
            page = self.stackedMain.widget(page_idx)
            if page is not None:
                eff = QGraphicsOpacityEffect(page)
                page.setGraphicsEffect(eff)
                anim = QPropertyAnimation(eff, b"opacity", page)
                anim.setDuration(180)
                anim.setStartValue(0.35)
                anim.setEndValue(1.0)
                anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                self._page_fade_anim = anim
                self._page_fade_target = page

                def _cleanup_fade(p=page, a=anim):
                    if _qt_is_valid(p):
                        p.setGraphicsEffect(None)
                    if self._page_fade_anim is a:
                        self._page_fade_anim = None
                    if self._page_fade_target is p:
                        self._page_fade_target = None

                anim.finished.connect(_cleanup_fade)
                anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

    def _on_search_changed(self, text: str):
        self._search_text = text.strip().lower()
        self.reapply_table_filter()

    def _on_filter_changed(self, mode: str):
        self._filter_mode = mode
        self.reapply_table_filter()

    def reapply_table_filter(self):
        tbl = self.tableWidget_yanghao
        self._empty_overlay.setVisible(tbl.rowCount() == 0)
        q = self._search_text
        mode = self._filter_mode
        for r in range(tbl.rowCount()):
            chk = tbl.item(r, 0)
            st_item = tbl.item(r, 4)
            st_txt = st_item.text().strip() if st_item else ""
            is_done = chk is not None and chk.checkState() == Qt.CheckState.Checked
            is_fail = any(k in st_txt for k in ("错误", "失败", "崩溃"))

            if mode == "done" and not is_done:
                tbl.setRowHidden(r, True)
                continue
            if mode == "fail" and not is_fail:
                tbl.setRowHidden(r, True)
                continue
            if mode == "pending" and (is_done or is_fail):
                tbl.setRowHidden(r, True)
                continue

            if q:
                matched = any(
                    (it := tbl.item(r, col)) is not None and q in it.text().lower()
                    for col in (1, 2, 3, 4)
                )
                tbl.setRowHidden(r, not matched)
            else:
                tbl.setRowHidden(r, False)

    def _copy_logs(self):
        txt = self.logtextEdit.toPlainText()
        if not txt:
            self.show_studio_toast("当前终端暂无日志可复制", "warning")
            return
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(txt)
        self.show_studio_toast("已复制终端日志到剪贴板", "success")

    def _open_output_dir(self):
        path = self._output_dir_path or os.path.join(os.path.expanduser("~"), "Desktop")
        os.makedirs(path, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def _tick_elapsed(self):
        self._elapsed_secs += 1
        h, rem = divmod(self._elapsed_secs, 3600)
        m, s = divmod(rem, 60)
        self._lbl_elapsed.setText(f"{h:02d}:{m:02d}:{s:02d}")

    def _refresh_status_meta(self):
        mode = self.comboBox_workerType.currentText().strip() or "-"
        threads = self.lineEdit_register_thread.text().strip() or "0"
        self._lbl_status_meta.setText(f"模式: {mode}  |  并发: {threads}")

    def set_project_header(self, name: str, output_dir: str = ""):
        self.setWindowTitle(name)
        self.lbl_project_title.setText(name)
        if output_dir:
            self._output_dir_path = output_dir
            self.lbl_output_dir.setText(output_dir)

    def update_stats(self, total: int, done: int, fail: int, remain: int):
        total = max(0, int(total))
        done = max(0, int(done))
        fail = max(0, int(fail))
        remain = max(0, int(remain))
        self._empty_overlay.setVisible(total == 0)

        self.lbl_stat_total.animate_to(total)
        self.lbl_stat_done.animate_to(done)
        self.lbl_stat_fail.animate_to(fail)
        self.lbl_stat_remain.animate_to(remain)

        finished = done + fail
        ratio = (finished / total) if total > 0 else 0.0
        pct = int(round(ratio * 100))
        self._lbl_progress_pct.setText(f"{pct}%")
        self._progress_bar.set_progress(ratio, running=(remain > 0 and finished > 0))
        self._ring_gauge.set_ratio(ratio)

        rate = int(round((done / finished) * 100)) if finished > 0 else 0
        self.lbl_sub_done.setText(f"成功率 {rate}%")
        self.lbl_sub_total.setText(f"已处理 {finished}/{total}")
        self._lbl_ring_sub.setText("已完成" if (total > 0 and remain == 0) else ("进行中" if finished > 0 else "待启动"))

    def set_studio_status(self, status: str, text: str | None = None, show_toast: bool = True):
        table = {
            "idle": ("#64748B", "待命中", False, "info"),
            "running": ("#0EA5E9", "运行中", True, "info"),
            "paused": ("#F59E0B", "已暂停", False, "warning"),
            "done": ("#10B981", "全部完成", False, "success"),
            "stopped": ("#F43F5E", "已停止", False, "error"),
        }
        color, default_txt, pulsing, level = table.get(status, table["idle"])
        label = text or default_txt
        self._dot.set_state(color, pulsing)
        self._lbl_status_val.setText(label)
        self._refresh_status_meta()

        if status == "running":
            if self._last_status != "paused":
                self._elapsed_secs = 0
                self._lbl_elapsed.setText("00:00:00")
            if not self._elapsed_timer.isActive():
                self._elapsed_timer.start()
        else:
            self._elapsed_timer.stop()
            if status == "done" and hasattr(self, "_meteor_overlay") and self._meteor_enabled:
                self._meteor_overlay.trigger_burst(8)
        self._last_status = status

        if show_toast:
            self.show_studio_toast(label, level=level)

    def show_studio_toast(self, text: str, level: str = "info"):
        if not self._disposed:
            self._toast.show_message(text, level=level)

    def refresh_dynamic_controls(self):
        t = STUDIO_THEMES[self._theme_id]
        existing_cb = {getattr(ov, "_combo", None) for ov in self._overlay_refs}
        for cb in self.findChildren(QComboBox):
            if cb not in existing_cb:
                self._overlay_refs.append(_StudioComboArrowOverlay(cb, color_hex=t["text_muted"]))

        existing_focus = {getattr(fx, "_target", None) for fx in self._focus_fx_refs}
        for w in self.findChildren(QLineEdit) + self.findChildren(QComboBox):
            if w not in existing_focus:
                self._focus_fx_refs.append(_FocusGlowLineFX(w, t["accent"], t["accent_2"]))

        le_val = self.findChild(QLineEdit, "lineEdit_zhuanzhang_value")
        if le_val is not None:
            le_val.setStyleSheet("color: #F59E0B; font-weight: 700;")
        self._refresh_status_meta()

    def _sync_fx_pause(self, *_args):
        if self._disposed or not _qt_is_valid(self):
            return
        app = QApplication.instance()
        app_inactive = app is not None and app.applicationState() != Qt.ApplicationState.ApplicationActive
        paused = (not self.isVisible()) or self.isMinimized() or app_inactive
        self._backdrop.set_paused(paused)
        if hasattr(self, "_meteor_overlay"):
            self._meteor_overlay.set_paused(paused)
        self._empty_emblem.set_paused(paused)
        for fx in self._button_fx_refs:
            fx.set_paused(paused)

    def dispose_studio(self):
        if self._disposed:
            return
        self._disposed = True
        app = QApplication.instance()
        if app is not None:
            try:
                app.applicationStateChanged.disconnect(self._sync_fx_pause)
            except (RuntimeError, TypeError):
                pass
        if self._page_fade_anim is not None:
            try:
                self._page_fade_anim.stop()
            except RuntimeError:
                pass
            self._page_fade_anim = None
        if self._page_fade_target is not None and _qt_is_valid(self._page_fade_target):
            self._page_fade_target.setGraphicsEffect(None)
            self._page_fade_target = None
        self._elapsed_timer.stop()
        self._backdrop.dispose()
        if hasattr(self, "_meteor_overlay"):
            self._meteor_overlay.dispose()
        self._sparkle_overlay.dispose()
        self._empty_emblem.dispose()
        self._progress_bar.dispose()
        self._dot.stop()
        self._toast.stop()
        for c in self._counter_labels:
            c.dispose()
        for fx in self._button_fx_refs:
            fx.dispose()
        for fx in self._focus_fx_refs:
            fx.dispose()
        self._overlay_refs.clear()
        self._card_fx_refs.clear()
        self._button_fx_refs.clear()
        self._focus_fx_refs.clear()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile() and url.toLocalFile().lower().endswith(".txt"):
                    t = STUDIO_THEMES[self._theme_id]
                    bg = "rgba(15, 23, 42, 180)" if t["is_dark"] else "rgba(255, 255, 255, 210)"
                    self._drop_overlay.setStyleSheet(
                        f"background-color: {bg}; border: 2px dashed {t['accent']}; border-radius: 14px;"
                    )
                    self._drop_overlay.setGeometry(14, 14, self.width() - 28, self.height() - 28)
                    self._drop_overlay.raise_()
                    self._drop_overlay.show()
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dragLeaveEvent(self, event):
        self._drop_overlay.hide()
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        self._drop_overlay.hide()
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile() and url.toLocalFile().lower().endswith(".txt"):
                    self.fileDropped.emit(url.toLocalFile())
                    event.acceptProposedAction()
                    return
        event.ignore()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        central = self.centralWidget()
        if central is not None and hasattr(self, "_backdrop"):
            self._backdrop.setGeometry(central.rect())
        if hasattr(self, "_meteor_overlay"):
            self._meteor_overlay.setGeometry(self.rect())
        if hasattr(self, "_sparkle_overlay"):
            self._sparkle_overlay.setGeometry(self.rect())
        if hasattr(self, "_toast") and self._toast.isVisible():
            x = max(16, (self.width() - self._toast.width()) // 2)
            self._toast.move(x, 68)

    def showEvent(self, event):
        super().showEvent(event)
        central = self.centralWidget()
        if central is not None and hasattr(self, "_backdrop"):
            self._backdrop.setGeometry(central.rect())
        if hasattr(self, "_meteor_overlay"):
            self._meteor_overlay.setGeometry(self.rect())
            if self._meteor_enabled:
                self._meteor_overlay.raise_()
        if hasattr(self, "_sparkle_overlay"):
            self._sparkle_overlay.setGeometry(self.rect())
            self._sparkle_overlay.raise_()
        self._sync_fx_pause()

    def hideEvent(self, event):
        super().hideEvent(event)
        self._sync_fx_pause()

    def closeEvent(self, event):
        self.dispose_studio()
        super().closeEvent(event)
