"""
Sections - the "account settings" layout shared by the Profile and Settings screens:

    Title           |  content (fields, chips ...)            <- new_section(title, description)
    description     |                  [Button] [Button]    <- right_aligned(button, ...)
    ─────────────────────────────────────────────────────    <- add_divider(layout)
"""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

INFO_WIDTH = 230   # width of the left column (title + description)
BUTTON_WIDTH = 190  # width of a section's main button


def add_divider(layout, gap=26):
    """A thin line between two sections (#Divider in styles.py), with `gap` pixels above and below."""
    layout.addSpacing(gap)
    line = QFrame(objectName="Divider")
    line.setFixedHeight(1)
    layout.addWidget(line)
    layout.addSpacing(gap)


def new_section(title, description):
    """[title + description on the left | content on the right].
    Returns (section_layout, content_layout, banner) - the banner (for messages) starts hidden."""
    info = QVBoxLayout()
    info.setContentsMargins(0, 0, 0, 0)
    info.setSpacing(4)
    info.addWidget(QLabel(title, objectName="PanelTitle"))
    info.addWidget(QLabel(description, objectName="PanelSubtitle", wordWrap=True))
    info.addStretch()
    info_widget = QWidget()
    info_widget.setLayout(info)
    info_widget.setFixedWidth(INFO_WIDTH)

    content = QVBoxLayout()
    content.setSpacing(12)
    banner = QLabel(objectName="Banner", wordWrap=True)
    banner.hide()
    content.addWidget(banner)

    section = QHBoxLayout()
    section.setSpacing(36)
    section.addWidget(info_widget, 0, Qt.AlignTop)
    section.addLayout(content, 1)
    return section, content, banner


def right_aligned(*buttons):
    """Put a section's button(s) on the right side of their own row."""
    row = QHBoxLayout()
    row.setSpacing(12)
    row.addStretch()
    for button in buttons:
        button.setCursor(Qt.PointingHandCursor)
        button.setFixedWidth(BUTTON_WIDTH)
        row.addWidget(button)
    return row


def show_banner(banner, text, kind):
    """Show a message in a section's banner. kind: "success" (green) or "error" (red)."""
    banner.setText(text)
    banner.setProperty("kind", kind)
    banner.style().unpolish(banner)   # re-apply the style for the new "kind"
    banner.style().polish(banner)
    banner.show()
