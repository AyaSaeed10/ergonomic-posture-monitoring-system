"""
BrandLogo - the ErgoMon illustration (person, chair, camera) for the Login / Register screens.

There are two versions: logo_light.png (dark navy lines) and logo_dark.png (light lines),
so it is clear in both themes. It switches by itself when the theme changes.
"""

from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QLabel

from user_app.ui import styles

BRAND_DIR = Path(__file__).resolve().parents[2] / "assets" / "brand"


class BrandLogo(QLabel):
    def __init__(self, width=300):
        super().__init__()
        self.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.logo_width = width
        self._show()
        # a method of this widget (not a lambda) -> disconnected by itself if the widget is deleted
        styles.theme.changed.connect(self._on_theme_changed)

    def _on_theme_changed(self, _theme_name):
        self._show()

    def _show(self):
        name = "logo_dark.png" if styles.theme.name == "dark" else "logo_light.png"
        ratio = self.devicePixelRatioF()                      # sharp on high-DPI screens
        pixmap = QPixmap(str(BRAND_DIR / name)).scaledToWidth(int(self.logo_width * ratio),
                                                              Qt.SmoothTransformation)
        pixmap.setDevicePixelRatio(ratio)
        self.setPixmap(pixmap)