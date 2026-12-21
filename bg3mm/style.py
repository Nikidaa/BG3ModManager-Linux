"""Palette, vector icons and the mod row renderer."""

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QStyle, QStyledItemDelegate

STYLE = """
QWidget { color: #eeeef4; font-size: 14px; }
QMainWindow, QDialog, QMessageBox { background: #10131b; }
#header { background: #171b26; border-bottom: 1px solid #303441; }
#brand, #heading, #welcome { font-family: "DejaVu Serif", Georgia, serif; }
#brand { font-size: 25px; color: #fff3da; }
#heading { font-size: 20px; }
#welcome { font-size: 34px; color: #fff3da; }
#eyebrow { color: #e8ba72; font-weight: 700; font-size: 11px; letter-spacing: 2px; }
#muted { color: #a4acbf; font-size: 13px; }
#count { background: #303646; color: #ced4e6; border-radius: 10px;
         font-weight: 600; padding: 2px 8px; font-size: 12px; }
#gold, #issues { color: #f0c687; }
QPushButton, QLineEdit, QComboBox {
    background: #212634; border: 1px solid #383f51; border-radius: 7px;
    padding: 8px 14px; font-weight: 600;
}
QPushButton:hover, QComboBox:hover { background: #30374a; border-color: #596173; }
QPushButton:pressed { background: #171d29; }
QPushButton:focus, QLineEdit:focus, QComboBox:focus, QListWidget:focus { border-color: #c89f63; }
QPushButton:disabled { background: #1d222f; border-color: #2e3544; color: #737d92; }
QPushButton#primary { background: #ecc384; border-color: #ecc384; color: #251b0c; }
QPushButton#primary:hover { background: #ffda9d; }
QPushButton#primary:disabled { background: #514638; border-color: #514638; color: #baa688; }
#location { font-size: 13px; background: #141924; border-radius: 6px; padding: 4px; }
#setupBrand { background: #202636; border-top-left-radius: 12px; border-bottom-left-radius: 12px; border-right: 1px solid #353d51; }
QPushButton#link { background: transparent; padding: 3px 0; color: #bfc9df; border: 1px solid transparent; }
QPushButton#link:hover, QPushButton#link:focus { color: #ecc384; border-bottom-color: #ecc384; }
QPushButton#small { padding: 6px; min-width: 20px; }
QLineEdit { background: #171b26; font-weight: 400; selection-background-color: #655039; }
QComboBox QAbstractItemView, QToolTip, QMessageBox QTextEdit {
    background: #222939; color: #eceef6; selection-background-color: #47465a;
}
QToolTip { padding: 6px; border: 1px solid #424958; }
#panel { background: #181d29; border: 1px solid #323949; border-radius: 12px; }
QListWidget { background: #141924; border: 1px solid #2c3240; outline: none; }
QScrollBar:vertical { width: 10px; background: #141924; }
QScrollBar::handle:vertical { background: #454e62; min-height: 24px; border-radius: 5px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
"""

PATHS = {
    "die": "M12 1 22 6.5 22 17.5 12 23 2 17.5 2 6.5Z M12 1V6L5 17 2 6.5 12 6 22 6.5 19 17 12 6 M2 17.5 5 17H19L22 17.5 M5 17 12 23 19 17",
    "open": "M2 19V5H9L11 8H21V11M2 19L5 11H23L20 19Z",
    "reload": "M20 5V11H14 M20 11A8 8 0 1 0 19 17",
    "up": "M12 20V4M5 11L12 4 19 11",
    "down": "M12 4V20M5 13L12 20 19 13",
    "left": "M20 12H4M11 5L4 12 11 19",
    "right": "M4 12H20M13 5L20 12 13 19",
    "search": "M17 10A7 7 0 1 1 3 10A7 7 0 1 1 17 10 M15 15L21 21",
    "shield": "M12 2L21 6V12Q21 18 12 22Q3 18 3 12V6Z M12 7V17 M8 11H16",
}


def icon(key, color="#e1e4ed", size=18):
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
    <path d="{PATHS[key]}" stroke="{color}" stroke-width="{0.9 if key == "die" else 1.8}"
          stroke-linejoin="round" stroke-linecap="round" fill="none"/></svg>'''
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(2)
    return QIcon(pixmap)


class ModRow(QStyledItemDelegate):
    colors = ("#9dc8ec", "#b2a1ed", "#eda988", "#88d3c3", "#e7c780", "#d799bd")

    def sizeHint(self, option, index):
        return QSize(240, 66)

    def paint(self, painter, option, index):
        mod, position = index.data(Qt.UserRole)
        painter.save()
        painter.setClipRect(option.rect)
        painter.setRenderHint(QPainter.Antialiasing)
        r = option.rect
        selected = option.state & QStyle.State_Selected
        hovered = option.state & QStyle.State_MouseOver
        painter.fillRect(r, QColor("#303448" if selected else "#212839" if hovered else "#141924"))
        painter.fillRect(r.left(), r.bottom(), r.width(), 1, QColor("#292f3e"))
        if selected:
            painter.fillRect(r.x(), r.y(), 3, r.height(), QColor("#efc684"))

        def draw(rect, value, color, size=13, bold=False, align=Qt.AlignLeft):
            font = QFont(option.font)
            font.setPixelSize(size)
            font.setBold(bold)
            painter.setFont(font)
            painter.setPen(QColor(color))
            text = painter.fontMetrics().elidedText(value, Qt.ElideRight, rect.width())
            painter.drawText(rect, align | Qt.AlignVCenter, text)

        x, y = r.x() + 16, r.y()
        if position:
            draw(QRect(x, y, 26, 66), f"{position:02}", "#b2bacd", 12)
            x += 32
        color = self.colors[sum(map(ord, mod.name)) % len(self.colors)]
        badge = QRect(x, y + 15, 36, 36)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#26" + color[1:]))
        painter.drawRoundedRect(badge, 9, 9)
        initials = "".join(word[0].upper() for word in mod.name.split()[:2])
        draw(badge, initials, color, 13, True, Qt.AlignCenter)
        x += 48
        width = r.right() - x - 12
        draw(QRect(x, y + 10, width, 22), mod.name, "#f1f1f5", 14, True)
        detail = mod.author or mod.package or "Package not found"
        draw(QRect(x, y + 33, width - 95, 21), detail, "#aab4ca" if mod.package else "#f2b577", 12)
        draw(
            QRect(x + width - 96, y + 33, 92, 21),
            f"v{mod.display_version}",
            "#aab4ca",
            12,
            align=Qt.AlignRight,
        )
        painter.restore()
