"""Shared Qt controls for the editor and setup pages."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton

from .style import icon


def label(text, style=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setObjectName(style)
    return widget


def button(text, callback=None, symbol=None, style="", tip=""):
    widget = QPushButton(text)
    widget.setObjectName(style)
    widget.setCursor(Qt.PointingHandCursor)
    if callback is not None:
        widget.clicked.connect(callback)
    if symbol:
        widget.setIcon(icon(symbol))
    if tip:
        widget.setToolTip(tip)
        widget.setAccessibleName(text or tip)
    return widget


def row(*items, margins=(0, 0, 0, 0), spacing=10):
    layout = QHBoxLayout()
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    for item in items:
        if item is None:
            layout.addStretch()
        else:
            layout.addWidget(item)
    return layout
