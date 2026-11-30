"""
Brand panel - the brand message on the left side of the Login and Register
screens. It sits directly on the glowing background (no box around it).
Written once here, used by both screens.
"""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from user_app.ui.widgets.brand_logo import BrandLogo

FEATURES = (
    "Real-time neck & back monitoring",
    "Smart alerts - only when needed",
    "Personal stretching exercises",
    "Track your progress every day",
)


def build_brand_panel():
    panel = QFrame(objectName="BrandPanel")
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(8, 32, 8, 36)
    layout.setSpacing(0)

    # the ErgoMon illustration (person, chair, camera) - switches with Light / Dark
    layout.addWidget(BrandLogo(300))
    layout.addSpacing(24)

    layout.addWidget(QLabel("ErgoMon", objectName="BrandName"))
    layout.addSpacing(8)
    layout.addWidget(QLabel("Your AI posture coach.\nSit better, feel better.", objectName="BrandTagline"))
    layout.addSpacing(32)

    for text in FEATURES:
        layout.addLayout(_feature_row(text))
        layout.addSpacing(16)

    layout.addStretch()
    layout.addWidget(QLabel("Braude College  ·  Final Project 2026", objectName="BrandFooter"))
    return panel


def _feature_row(text):
    row = QHBoxLayout()
    row.setSpacing(12)
    icon = QLabel("✓", objectName="FeatureIcon", alignment=Qt.AlignCenter)
    icon.setFixedSize(24, 24)
    row.addWidget(icon)
    row.addWidget(QLabel(text, objectName="Feature"))
    row.addStretch()
    return row