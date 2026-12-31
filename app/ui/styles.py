"""
ErgoMon design system - "glass" style, Light / Dark themes for the WHOLE app.

- DARK and LIGHT hold the colors of each theme (the "design tokens").
- build_stylesheet() turns a color set into a stylesheet (QSS = CSS for Qt).
- load_fonts() registers the bundled Sora / Inter fonts with Qt.
- add_glass_shadow() gives a glass panel its soft drop shadow.
- `theme` is ONE object shared by all screens: theme.toggle() switches
  the whole application, and the choice is remembered for next time.
  theme.set_mode("light" / "dark" / "auto", dark_from, dark_to) is used by Settings;
  "auto" is dark between the two times and light the rest of the day.

The glowing background behind the screens is painted by
app/ui/widgets/glow_background.py using the GLOWS colors below.
"""

from pathlib import Path

from PyQt5.QtCore import QByteArray, QObject, QSettings, Qt, QTime, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFontDatabase, QIcon, QPainter, QPixmap
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import QApplication, QGraphicsDropShadowEffect

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
ICONS_DIR = ASSETS_DIR / "icons"


def rgba(r, g, b, opacity):
    """Color with transparency for QSS. opacity is 0..1 (e.g. 0.09 = 9%).
    QSS expects alpha as 0..255, so we convert it here."""
    return f"rgba({r}, {g}, {b}, {round(opacity * 255)})"


# ======================================================================
# 1. Color sets
# ======================================================================
# GLOWS: big soft color spots painted behind everything.
#   (x, y) = center as a fraction of the window (0..1, may be outside),
#   radius = fraction of the window's longer side, color = (r, g, b, opacity).
# SHADOW: color of the glass panels' drop shadow (r, g, b, opacity).
DARK = {
    "BACKGROUND": "#070A12",
    "GLOWS": [
        {"x": 0.05, "y": 0.02, "radius": 0.60, "color": (108, 123, 255, 0.35)},  # indigo, top-left
        {"x": 0.98, "y": 1.00, "radius": 0.60, "color": (25, 195, 181, 0.25)},   # teal, bottom-right
        {"x": 0.62, "y": -0.08, "radius": 0.45, "color": (154, 107, 255, 0.24)}, # violet, top
    ],
    # glass panel
    "GLASS_TOP": rgba(255, 255, 255, 0.09),
    "GLASS_BOTTOM": rgba(255, 255, 255, 0.025),
    "GLASS_BORDER": rgba(255, 255, 255, 0.11),
    "GLASS_HIGHLIGHT": rgba(255, 255, 255, 0.22),   # brighter top edge
    "SHADOW": (0, 0, 0, 0.55),
    # text
    "TEXT": "#E9ECF5",
    "MUTED": "#9AA3B8",
    "LABEL": "#C9CFDD",
    # inputs
    "INPUT_BG": rgba(255, 255, 255, 0.04),
    "INPUT_FOCUS_BG": rgba(255, 255, 255, 0.07),
    "INPUT_BORDER": rgba(255, 255, 255, 0.12),
    "INPUT_BORDER_HOVER": rgba(255, 255, 255, 0.22),
    "BORDER": rgba(255, 255, 255, 0.10),            # thin tracks (e.g. strength bar)
    # primary action (same gradient in both themes)
    "PRIMARY_START": "#6C7BFF",
    "PRIMARY_END": "#9A6BFF",
    "PRIMARY_HOVER_START": "#7E8BFF",
    "PRIMARY_HOVER_END": "#A97FFF",
    "PRIMARY_PRESSED_START": "#5A69EE",
    "PRIMARY_PRESSED_END": "#8758F0",
    "DISABLED_BG": rgba(255, 255, 255, 0.08),
    "DISABLED_TEXT": "#6B7489",
    "LINK": "#8E9AFF",
    "LINK_HOVER": "#B4BCFF",
    "LINK_HOVER_BG": rgba(108, 123, 255, 0.10),
    # colors with meaning
    "SUCCESS": "#34E3A4",   # good
    "WARNING": "#FFB547",
    "ERROR": "#FF7A6B",     # stop / danger
    "ACCENT": "#19C3B5",    # teal
    "SUCCESS_BG": rgba(52, 227, 164, 0.10),
    "SUCCESS_BORDER": rgba(52, 227, 164, 0.30),
    "ERROR_BG": rgba(255, 122, 107, 0.10),
    "ERROR_BORDER": rgba(255, 122, 107, 0.30),
    "WARNING_BG": rgba(255, 181, 71, 0.10),
    "WARNING_BORDER": rgba(255, 181, 71, 0.30),
    # sidebar
    "HOVER_BG": rgba(255, 255, 255, 0.07),
    "ICON": "#9AA3B8",
    "ICON_ACTIVE": "#FFFFFF",
    # camera area
    "CAMERA_BG": "#0B0F1C",
    "POPUP_BG": "#1D2027",   # GLASS_TOP (9% white) over BACKGROUND, pre-mixed (popups are separate windows)
    "TOOLTIP_BG": rgba(10, 14, 28, 0.78),
    "TOOLTIP_BORDER": rgba(255, 255, 255, 0.14),
    "OVERLAY_BG": rgba(3, 5, 12, 0.62),         # dims the screen behind a confirm box
    "DANGER_HOVER": "#FF8E81",                  # delete button under the mouse (a bit lighter)
    "ART_BG": rgba(255, 255, 255, 0.05),
    "EX_CARD_BG": rgba(255, 255, 255, 0.04),   # exercise card in the library
    "PHASE_WORK_BG": rgba(142, 154, 255, 0.14),  # the player's "do this now" card while exercising

}

LIGHT = {
    "BACKGROUND": "#EEF1FA",
    "GLOWS": [
        {"x": 0.05, "y": 0.02, "radius": 0.60, "color": (108, 123, 255, 0.28)},
        {"x": 0.98, "y": 1.00, "radius": 0.60, "color": (25, 195, 181, 0.20)},
        {"x": 0.62, "y": -0.08, "radius": 0.45, "color": (154, 107, 255, 0.20)},
    ],
    "GLASS_TOP": rgba(255, 255, 255, 0.72),
    "GLASS_BOTTOM": rgba(255, 255, 255, 0.45),
    "GLASS_BORDER": rgba(20, 30, 70, 0.08),
    "GLASS_HIGHLIGHT": rgba(255, 255, 255, 1.0),
    "SHADOW": (40, 50, 110, 0.12),
    "TEXT": "#141A2E",
    "MUTED": "#5C6680",
    "LABEL": "#2A3248",
    "INPUT_BG": rgba(255, 255, 255, 0.60),
    "INPUT_FOCUS_BG": rgba(255, 255, 255, 0.95),
    "INPUT_BORDER": rgba(20, 30, 70, 0.12),
    "INPUT_BORDER_HOVER": rgba(20, 30, 70, 0.22),
    "BORDER": rgba(20, 30, 70, 0.10),
    "PRIMARY_START": "#6C7BFF",
    "PRIMARY_END": "#9A6BFF",
    "PRIMARY_HOVER_START": "#7E8BFF",
    "PRIMARY_HOVER_END": "#A97FFF",
    "PRIMARY_PRESSED_START": "#5A69EE",
    "PRIMARY_PRESSED_END": "#8758F0",
    "DISABLED_BG": rgba(20, 30, 70, 0.10),
    "DISABLED_TEXT": "#8A93A8",
    "LINK": "#4F5BE0",
    "LINK_HOVER": "#3A45C2",
    "LINK_HOVER_BG": rgba(79, 91, 224, 0.07),
    "SUCCESS": "#087A54",
    "WARNING": "#955800",
    "ERROR": "#C23A27",
    "ACCENT": "#0B7F77",
    "SUCCESS_BG": rgba(8, 122, 84, 0.08),
    "SUCCESS_BORDER": rgba(8, 122, 84, 0.25),
    "ERROR_BG": rgba(194, 58, 39, 0.08),
    "ERROR_BORDER": rgba(194, 58, 39, 0.25),
    "WARNING_BG": rgba(149, 88, 0, 0.08),
    "WARNING_BORDER": rgba(149, 88, 0, 0.25),
    "HOVER_BG": rgba(20, 30, 70, 0.06),
    "ICON": "#5C6680",
    "ICON_ACTIVE": "#FFFFFF",
    "CAMERA_BG": "#E1E5F2",
    "POPUP_BG": "#FAFBFE",   # GLASS_TOP (72% white) over BACKGROUND, pre-mixed (popups are separate windows)
    "TOOLTIP_BG": rgba(255, 255, 255, 0.88),
    "TOOLTIP_BORDER": rgba(20, 30, 70, 0.10),
    "OVERLAY_BG": rgba(20, 30, 70, 0.28),       # dims the screen behind a confirm box
    "DANGER_HOVER": "#A93220",                  # delete button under the mouse (a bit darker)
    "ART_BG": rgba(79, 70, 229, 0.06),
    "EX_CARD_BG": rgba(255, 255, 255, 0.70),   # exercise card in the library
    "PHASE_WORK_BG": rgba(79, 91, 224, 0.10),    # the player's "do this now" card while exercising
}


# ======================================================================
# 2. Stylesheet built from a color set
# ======================================================================
def build_stylesheet(c):
    return f"""
QWidget {{
    font-family: "Inter", "Segoe UI";
    font-size: 14px;
    color: {c["TEXT"]};
}}
/* screens are see-through: the glow background behind them shows */
QMainWindow, QStackedWidget, #Root {{ background: transparent; }}

/* ---------- glass panel ---------- */
#GlassPanel {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 {c["GLASS_TOP"]}, stop:1 {c["GLASS_BOTTOM"]});
    border: 1px solid {c["GLASS_BORDER"]};
    border-top-color: {c["GLASS_HIGHLIGHT"]};
    border-radius: 26px;
}}

/* ---------- brand message (left side of login / register) ---------- */
#BrandPanel {{ background: transparent; }}
#BrandPanel QLabel {{ background: transparent; }}
#BrandPanel #Logo {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                stop:0 {c["PRIMARY_START"]}, stop:1 {c["PRIMARY_END"]});
    color: white;
    border-radius: 16px;
    font-family: "Sora";
    font-size: 20px;
    font-weight: 700;
}}
#BrandName {{ font-family: "Sora"; font-size: 40px; font-weight: 700; }}
#BrandTagline {{ font-size: 17px; color: {c["MUTED"]}; }}
#Feature {{ font-size: 14px; font-weight: 500; }}
#BrandPanel #FeatureIcon {{
    background: {c["SUCCESS_BG"]};
    border: 1px solid {c["SUCCESS_BORDER"]};
    color: {c["SUCCESS"]};
    border-radius: 12px;
    font-weight: 700;
}}
#BrandFooter {{ font-size: 12px; color: {c["MUTED"]}; }}

/* ---------- form ---------- */
#Title {{ font-family: "Sora"; font-size: 26px; font-weight: 700; }}
#Subtitle {{ font-size: 14px; color: {c["MUTED"]}; }}
#FieldLabel {{ font-size: 13px; font-weight: 600; color: {c["LABEL"]}; }}
#FieldError {{ font-size: 12px; font-weight: 500; color: {c["ERROR"]}; }}
#Hint {{ font-size: 13px; color: {c["MUTED"]}; }}
#FieldHint {{ font-size: 12px; color: {c["MUTED"]}; }}
#LocalNote {{                                  /* Settings: the glowing note above Monitoring */
    font-size: 12px; font-weight: 600; color: {c["LINK"]};
    background: {c["LINK_HOVER_BG"]}; border: 1px solid {c["LINK"]};
    border-radius: 12px; padding: 5px 12px;
}}

QLineEdit {{
    min-height: 44px;
    background: {c["INPUT_BG"]};
    border: 1px solid {c["INPUT_BORDER"]};
    border-radius: 12px;
    padding: 0 14px;
    font-size: 14px;
    color: {c["TEXT"]};
    selection-background-color: {c["PRIMARY_START"]};
    selection-color: white;
}}
QLineEdit:hover {{ border-color: {c["INPUT_BORDER_HOVER"]}; }}
QLineEdit:focus {{ border-color: {c["PRIMARY_START"]}; background: {c["INPUT_FOCUS_BG"]}; }}
QLineEdit[invalid="true"] {{ border-color: {c["ERROR"]}; background: {c["ERROR_BG"]}; }}

/* floating-label field: taller, typed text sits below the floated label */
QLineEdit#FloatingField {{ min-height: 38px; padding: 16px 14px 0 14px; }}   /* 38 + 16 padding + border = 56px box */
#EyeButton {{ background: transparent; border: none; border-radius: 8px; }}
#EyeButton:hover {{ background: {c["HOVER_BG"]}; }}

QCheckBox {{ color: {c["MUTED"]}; font-size: 13px; spacing: 8px; background: transparent; }}
QCheckBox::indicator {{
    width: 16px; height: 16px;
    border: 1px solid {c["INPUT_BORDER_HOVER"]}; border-radius: 5px;
    background: {c["INPUT_BG"]};
}}
QCheckBox::indicator:checked {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                stop:0 {c["PRIMARY_START"]}, stop:1 {c["PRIMARY_END"]});
    border-color: {c["PRIMARY_START"]};
}}

QProgressBar {{
    background: {c["BORDER"]};
    border: none;
    border-radius: 3px;
    max-height: 6px;
}}

#PrimaryButton {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 {c["PRIMARY_START"]}, stop:1 {c["PRIMARY_END"]});
    color: white;
    border: none;
    border-radius: 14px;
    min-height: 48px;
    font-size: 15px;
    font-weight: 600;
}}
#PrimaryButton:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 {c["PRIMARY_HOVER_START"]}, stop:1 {c["PRIMARY_HOVER_END"]});
}}
#PrimaryButton:pressed {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 {c["PRIMARY_PRESSED_START"]}, stop:1 {c["PRIMARY_PRESSED_END"]});
}}
#PrimaryButton:disabled {{ background: {c["DISABLED_BG"]}; color: {c["DISABLED_TEXT"]}; }}

#SecondaryButton {{
    background: transparent;
    color: {c["LINK"]};
    border: 1.5px solid {c["LINK"]};
    border-radius: 14px;
    min-height: 44px;   /* + border (Qt draws 1.5px as 2px per side) = 48px, same as the other buttons */
    font-size: 15px;
    font-weight: 600;
}}
#SecondaryButton:hover {{ background: {c["LINK_HOVER_BG"]}; color: {c["LINK_HOVER"]}; border-color: {c["LINK_HOVER"]}; }}

#SecondaryButton:disabled {{ background: {c["DISABLED_BG"]}; color: {c["DISABLED_TEXT"]}; border-color: transparent; }}

/* plain text button (e.g. "Forgot password?"): soft rounded fill only on hover */
QPushButton:focus {{ outline: none; }}   /* no dotted focus box (e.g. after Log in turns off) */

#TextButton {{
    background: transparent;
    color: {c["MUTED"]};
    border: none;
    border-radius: 14px;
    min-height: 48px;
    font-size: 14px;
    font-weight: 600;
}}
#TextButton:hover {{ background: {c["HOVER_BG"]}; color: {c["TEXT"]}; }}

#LinkButton {{
    background: transparent;
    border: none;
    color: {c["LINK"]};
    font-weight: 600;
    font-size: 13px;
}}
#LinkButton:hover {{ color: {c["LINK_HOVER"]}; text-decoration: underline; }}

#Banner {{ border-radius: 12px; padding: 8px 14px; font-size: 13px; font-weight: 500; }}
#Banner[kind="error"] {{
    background: {c["ERROR_BG"]}; color: {c["ERROR"]}; border: 1px solid {c["ERROR_BORDER"]};
}}
#Banner[kind="success"] {{
    background: {c["SUCCESS_BG"]}; color: {c["SUCCESS"]}; border: 1px solid {c["SUCCESS_BORDER"]};
}}
#HelpBubble {{ background: {c["LINK"]}; color: white; border: none; border-radius: 10px;
               font-size: 12px; font-weight: 700; padding: 0; }}
#HelpBubble:hover {{ background: {c["PRIMARY_START"]}; }}

/* ---------- theme switch button (top-right corner, small glass pill) ---------- */
#ThemeToggle, #BackButton {{          /* small glass pills: light/dark mode, back buttons */
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 {c["GLASS_TOP"]}, stop:1 {c["GLASS_BOTTOM"]});
    color: {c["TEXT"]};
    border: 1px solid {c["GLASS_BORDER"]};
    border-top-color: {c["GLASS_HIGHLIGHT"]};
    border-radius: 18px;
    padding: 0 16px;
    min-height: 36px;
    font-size: 13px;
    font-weight: 600;
}}
#ThemeToggle:hover, #BackButton:hover {{ border-color: {c["PRIMARY_START"]}; }}

/* ---------- sidebar (after login) ---------- */
#SidebarLogo {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                stop:0 {c["PRIMARY_START"]}, stop:1 {c["PRIMARY_END"]});
    color: white;
    border-radius: 12px;
    font-family: "Sora";
    font-size: 14px;
    font-weight: 700;
}}
#SidebarButton {{ background: transparent; border: none; border-radius: 14px; }}
#SidebarButton:hover {{ background: {c["HOVER_BG"]}; }}
#SidebarButton[active="true"] {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                stop:0 {c["PRIMARY_START"]}, stop:1 {c["PRIMARY_END"]});
}}
QToolTip {{
    background: {c["TOOLTIP_BG"]};
    color: {c["TEXT"]};
    border: 1px solid {c["TOOLTIP_BORDER"]};
    padding: 6px 10px;
    font-size: 12px;
}}

/* ---------- setup screen ---------- */
#PanelTitle {{ font-family: "Sora"; font-size: 18px; font-weight: 700; }}
#PanelSubtitle {{ font-size: 13px; color: {c["MUTED"]}; }}
#CheckTitle {{ font-size: 14px; font-weight: 600; }}
#CheckDetail {{ font-size: 12px; color: {c["MUTED"]}; }}
#CheckIcon {{ border-radius: 13px; font-size: 13px; font-weight: 700; }}
#CheckIcon[state="ok"] {{
    background: {c["SUCCESS_BG"]}; border: 1px solid {c["SUCCESS_BORDER"]}; color: {c["SUCCESS"]};
}}
#CheckIcon[state="fail"] {{
    background: {c["WARNING_BG"]}; border: 1px solid {c["WARNING_BORDER"]}; color: {c["WARNING"]};
}}
#CheckIcon[state="wait"] {{
    background: {c["BORDER"]}; border: 1px solid {c["BORDER"]}; color: {c["MUTED"]};
}}
#CameraPlaceholder {{
    background: {c["CAMERA_BG"]};
    border-radius: 18px;
    color: {c["MUTED"]};
    font-size: 14px;
}}
#Dropdown {{
    background: {c["INPUT_BG"]};
    border: 1px solid {c["INPUT_BORDER"]};
    border-radius: 12px;
    padding: 0 12px;
    color: {c["TEXT"]};
    font-size: 13px;
    font-weight: 600;
}}
#Dropdown:hover {{ border-color: {c["INPUT_BORDER_HOVER"]}; }}
#Dropdown:focus, #Dropdown:on {{ border-color: {c["PRIMARY_START"]}; background: {c["INPUT_FOCUS_BG"]}; }}
#Dropdown:disabled {{ color: {c["MUTED"]}; border-color: {c["BORDER"]}; }}
/* "Rotate" next to the camera box: same look and height (36px) as the box */
#RotateButton {{
    background: {c["INPUT_BG"]};
    border: 1px solid {c["INPUT_BORDER"]};
    border-radius: 12px;
    padding: 0 14px;
    color: {c["TEXT"]};
    font-size: 13px;
    font-weight: 600;
}}
#RotateButton:hover {{ border-color: {c["INPUT_BORDER_HOVER"]}; background: {c["HOVER_BG"]}; }}
#RotateButton:disabled {{ color: {c["MUTED"]}; border-color: {c["BORDER"]}; }}
/* camera error inside the video box: message + "Try again" pill */
/* monitoring screen */
#LiveBadge {{ color: {c["ERROR"]}; font-size: 12px; font-weight: 700; letter-spacing: 1px; }}
#StatusCard {{ border-radius: 16px; background: {c["BORDER"]}; border: 1px solid {c["BORDER"]}; }}
#StatusCard[state="good"] {{ background: {c["SUCCESS_BG"]}; border-color: {c["SUCCESS_BORDER"]}; }}
#StatusCard[state="bad"] {{ background: {c["WARNING_BG"]}; border-color: {c["WARNING_BORDER"]}; }}
#StatusCaption {{ background: transparent; font-size: 12px; font-weight: 600; color: {c["MUTED"]}; }}
#StatusText {{ background: transparent; font-family: "Sora"; font-size: 22px; font-weight: 700; color: {c["MUTED"]}; }}
#StatusCard[state="good"] #StatusText {{ color: {c["SUCCESS"]}; }}
#StatusCard[state="bad"] #StatusText {{ color: {c["WARNING"]}; }}
#SessionTimer {{ font-family: "Sora"; font-size: 28px; font-weight: 700; color: {c["TEXT"]}; }}
#CameraMessage {{ background: transparent; color: {c["MUTED"]}; font-size: 14px; }}
#RetryButton {{
    background: {c["LINK_HOVER_BG"]};
    color: {c["LINK"]};
    border: 1px solid transparent;
    border-radius: 20px;
    min-height: 38px;   /* + border = 40px */
    padding: 0 22px;
    font-size: 14px;
    font-weight: 600;
}}
#RetryButton:hover {{ border-color: {c["LINK"]}; color: {c["LINK_HOVER"]}; }}
#Dropdown::drop-down {{ border: none; width: 24px; }}
#Dropdown::down-arrow {{ image: none; }}   /* the arrow is drawn in dropdown.py, in the theme's color */
#Dropdown QAbstractItemView {{
    background: {c["POPUP_BG"]};
    border: 1px solid {c["GLASS_BORDER"]};
    border-radius: 12px;
    padding: 4px;
    outline: none;
    color: {c["TEXT"]};
}}
#Dropdown QAbstractItemView::item {{ min-height: 32px; padding: 0 8px; border-radius: 8px; }}
#Dropdown QAbstractItemView::item:hover {{ background: {c["HOVER_BG"]}; }}
#Dropdown QAbstractItemView::item:selected {{ background: {c["PRIMARY_START"]}; color: white; }}
#EmailList {{                       /* saved emails under the Login Email box */
    background: {c["POPUP_BG"]};
    border: 1px solid {c["GLASS_BORDER"]};
    outline: none;
    color: {c["TEXT"]};
    font-size: 14px;
}}
#EmailList::item {{ padding: 0 36px 0 10px; border-radius: 8px; }}
#EmailList::item:hover, #EmailList::item:selected {{ background: {c["HOVER_BG"]}; color: {c["TEXT"]}; }}

/* right-click menu of text fields (Copy, Paste, ...) - same look as the dropdown list */
QMenu {{
    background: {c["POPUP_BG"]};
    border: 1px solid {c["GLASS_BORDER"]};
    padding: 4px;
    color: {c["TEXT"]};
    font-size: 13px;
}}
QMenu::item {{ min-height: 28px; padding: 0 24px 0 12px; border-radius: 6px; }}
QMenu::item:selected {{ background: {c["HOVER_BG"]}; }}
QMenu::item:disabled {{ color: {c["DISABLED_TEXT"]}; }}
QMenu::separator {{ height: 1px; background: {c["GLASS_BORDER"]}; margin: 4px 6px; }}

/* ---------- danger button (delete) - ERROR used only for its meaning ---------- */
#DangerButton {{
    background: {c["ERROR"]};
    border: none;
    color: {c["ICON_ACTIVE"]};
    border-radius: 14px;
    min-height: 48px;
    font-size: 15px;
    font-weight: 600;
}}
#DangerButton:hover {{ background: {c["DANGER_HOVER"]}; }}
#DangerButton:disabled {{
    background: {c["DISABLED_BG"]};
    color: {c["DISABLED_TEXT"]};
}}

/* ---------- avatar circle with initials (profile page) ---------- */
#Avatar {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 {c["PRIMARY_START"]}, stop:1 {c["PRIMARY_END"]});
    color: {c["ICON_ACTIVE"]};
    border-radius: 32px;
    font-family: "Sora";
    font-size: 22px;
    font-weight: 700;
}}
#Avatar[small="true"] {{ border-radius: 22px; font-size: 15px; }}   /* in the users list */
/* ---------- thin line between sections ---------- */
#Divider {{
    background: {c["BORDER"]};
    border: none;
}}
/* ---------- confirm overlay: dim layer + solid card in the middle ---------- */
#Overlay {{
    background: {c["OVERLAY_BG"]};
}}
#OverlayCard {{
    background: {c["POPUP_BG"]};
    border: 1px solid {c["GLASS_BORDER"]};
    border-radius: 26px;
}}
/* the zoom slider of the photo cropper */
#ZoomSlider::groove:horizontal {{ height: 4px; background: {c["BORDER"]}; border-radius: 2px; }}
#ZoomSlider::sub-page:horizontal {{ background: {c["LINK"]}; border-radius: 2px; }}
#ZoomSlider::handle:horizontal {{
    background: {c["LINK"]};
    width: 16px; height: 16px; margin: -6px 0;
    border-radius: 8px;
}}

/* ---------- help screen ---------- */
#HelpNavButton {{
    text-align: left;
    padding: 0 14px;
    min-height: 44px;
    border: none;
    border-radius: 12px;
    background: transparent;
    color: {c["MUTED"]};
    font-size: 14px;
    font-weight: 600;
}}
#HelpNavButton:hover {{ background: {c["HOVER_BG"]}; color: {c["TEXT"]}; }}
#HelpNavButton[active="true"] {{ background: {c["LINK_HOVER_BG"]}; color: {c["LINK"]}; }}

/* scroll area inside a card - Help and Settings use the same look */
#HelpScroll, #HelpPage, #SettingsScroll, #SettingsPage {{ background: transparent; border: none; }}
#HelpScroll QScrollBar:vertical, #SettingsScroll QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
#HelpScroll QScrollBar::handle:vertical, #SettingsScroll QScrollBar::handle:vertical {{
    background: {c["BORDER"]}; border-radius: 4px; min-height: 40px;
}}
#HelpScroll QScrollBar::handle:vertical:hover, #SettingsScroll QScrollBar::handle:vertical:hover {{
    background: {c["INPUT_BORDER_HOVER"]};
}}
#HelpScroll QScrollBar::add-line:vertical, #HelpScroll QScrollBar::sub-line:vertical,
#SettingsScroll QScrollBar::add-line:vertical, #SettingsScroll QScrollBar::sub-line:vertical {{ height: 0; }}
#HelpScroll QScrollBar::add-page:vertical, #HelpScroll QScrollBar::sub-page:vertical,
#SettingsScroll QScrollBar::add-page:vertical, #SettingsScroll QScrollBar::sub-page:vertical {{ background: transparent; }}

#HelpItemTitle {{ font-size: 15px; font-weight: 600; color: {c["TEXT"]}; }}
#HelpText {{ font-size: 14px; color: {c["MUTED"]}; }}
#HelpBullet {{ font-size: 14px; font-weight: 700; color: {c["LINK"]}; }}
#StepNumber {{
    background: {c["LINK_HOVER_BG"]};
    color: {c["LINK"]};
    border-radius: 14px;
    font-size: 13px;
    font-weight: 700;
}}
#HelpChip {{
    background: {c["HOVER_BG"]};
    color: {c["LABEL"]};
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 12px;
    font-weight: 600;
}}

#FaqItem {{
    background: {c["INPUT_BG"]};
    border: 1px solid {c["BORDER"]};
    border-radius: 12px;
}}
#FaqItem:hover {{ border-color: {c["INPUT_BORDER_HOVER"]}; }}
#FaqItem[open="true"] {{ border-color: {c["PRIMARY_START"]}; }}
#FaqQuestion {{ font-size: 14px; font-weight: 600; color: {c["TEXT"]}; background: transparent; }}
#ArtTile {{ background: {c["ART_BG"]}; border-radius: 16px; }}
#ExerciseCard, #UserCard {{
    background: {c["EX_CARD_BG"]};
    border: 1px solid {c["GLASS_BORDER"]};
    border-radius: 20px;
}}
#ExerciseCard:hover, #UserCard:hover {{ border-color: {c["LINK"]}; }}
#UserCard[open="true"] {{ border-color: {c["PRIMARY_START"]}; }}
/* the admins' message at the top of the camera page (AnnouncementBar) */
#AnnouncementBar {{
    background: {c["LINK_HOVER_BG"]};
    border: 1px solid {c["LINK"]};
    border-radius: 14px;
}}
#AnnouncementText {{ background: transparent; font-size: 14px; font-weight: 500; color: {c["TEXT"]}; }}
#AnnouncementBy {{ background: transparent; font-size: 12px; color: {c["MUTED"]}; }}
#AnnouncementBar[tone="orange"] {{ background: {c["WARNING_BG"]}; border-color: {c["WARNING"]}; }}
#AnnouncementBar[tone="red"] {{ background: {c["ERROR_BG"]}; border-color: {c["ERROR"]}; }}
#AnnouncementDetails {{ background: transparent; font-size: 13px; color: {c["MUTED"]}; }}
#AnnouncementMore {{ background: transparent; border: none; font-size: 12px; font-weight: 600; color: {c["LINK"]}; padding: 4px 6px; }}
#AnnouncementMore:hover {{ text-decoration: underline; }}
/* Admin page: the icon button, the icon menu and the 3 color dots of the announcement */
#IconPick {{ background: {c["INPUT_BG"]}; border: 1px solid {c["INPUT_BORDER"]}; border-radius: 12px; }}
#IconPick:hover, #IconPick[active="true"] {{ border-color: {c["LINK"]}; background: {c["LINK_HOVER_BG"]}; }}
#IconMenu {{ background: {c["POPUP_BG"]}; border: 1px solid {c["GLASS_BORDER"]}; border-radius: 14px; }}
#ColorDot {{ border: 2px solid transparent; border-radius: 13px; }}
#ColorDot:checked {{ border-color: {c["TEXT"]}; }}
#ColorDot {{ background: {c["LINK"]}; }}
#ColorDot[tone="orange"] {{ background: {c["WARNING"]}; }}
#ColorDot[tone="red"] {{ background: {c["ERROR"]}; }}
#AnnouncementClose {{ background: transparent; border: none; border-radius: 8px; }}
#AnnouncementClose:hover {{ background: {c["LINK_HOVER_BG"]}; }}
/* one line in the Activity part of the Admin page */
#LogRow {{
    background: {c["EX_CARD_BG"]};
    border: 1px solid {c["GLASS_BORDER"]};
    border-radius: 12px;
}}
#LogTime {{ background: transparent; font-size: 12px; color: {c["MUTED"]}; }}
#LogWho {{ background: transparent; font-size: 13px; font-weight: 600; color: {c["TEXT"]}; }}
#LogWhat {{ background: transparent; font-size: 13px; color: {c["TEXT"]}; }}
/* the summary tiles above the users list (Admin page) - a click filters the list */
#StatTile {{
    background: {c["EX_CARD_BG"]};
    border: 1px solid {c["GLASS_BORDER"]};
    border-radius: 14px;
}}
#StatTile:hover {{ border-color: {c["LINK"]}; }}
#StatTile[active="true"] {{ background: {c["LINK_HOVER_BG"]}; border-color: {c["PRIMARY_START"]}; }}
#StatValue {{ background: transparent; font-family: "Sora"; font-size: 22px; font-weight: 700; color: {c["TEXT"]}; }}
#StatLabel {{ background: transparent; font-size: 12px; color: {c["MUTED"]}; }}
/* the buttons in an open user card: the same as everywhere, only smaller */
#UserCard #PrimaryButton, #UserCard #DangerButton, #UserCard #TextButton {{
    min-height: 36px; border-radius: 11px; padding: 0 16px; font-size: 13px;
}}
#UserCard #SecondaryButton, #BlockButton {{
    min-height: 32px; border-radius: 11px; padding: 0 14px; font-size: 13px;   /* + border = 36px */
}}
#BlockButton {{
    background: transparent; color: {c["ERROR"]}; border: 1.5px solid {c["ERROR"]}; font-weight: 600;
}}
#BlockButton:hover {{ background: {c["ERROR_BG"]}; }}
#BlockButton[blocked="true"] {{ color: {c["LINK"]}; border-color: {c["LINK"]}; }}
#BlockButton[blocked="true"]:hover {{ background: {c["LINK_HOVER_BG"]}; }}
#BlockButton:disabled {{ background: {c["DISABLED_BG"]}; color: {c["DISABLED_TEXT"]}; border-color: transparent; }}
#TwoWaySwitch {{ background: {c["INPUT_BG"]}; border: 1px solid {c["INPUT_BORDER"]}; border-radius: 14px; }}
#TwoWaySwitch:hover {{ border-color: {c["INPUT_BORDER_HOVER"]}; }}
#SwitchSide {{ background: transparent; border-radius: 10px; font-size: 13px; font-weight: 600; color: {c["MUTED"]}; }}
#SwitchSide[active="true"] {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 {c["PRIMARY_START"]}, stop:1 {c["PRIMARY_END"]});
    color: white;
}}
#SwitchSide:disabled {{ color: {c["DISABLED_TEXT"]}; }}
#SwitchSide[active="true"]:disabled {{ background: {c["DISABLED_BG"]}; }}
#Tag {{
    background: {c["ART_BG"]}; color: {c["LINK"]};
    border-radius: 9px; padding: 3px 10px; font-size: 12px; font-weight: 600;
}}
#TagMuted {{
    background: {c["ART_BG"]}; color: {c["MUTED"]};
    border-radius: 9px; padding: 3px 10px; font-size: 12px;
}}
#TagBlocked {{
    background: {c["ERROR_BG"]}; color: {c["ERROR"]};
    border-radius: 9px; padding: 3px 10px; font-size: 12px; font-weight: 600;
}}
#VisibilityButton {{
    border-radius: 9px; padding: 3px 10px; font-size: 12px; font-weight: 600;
    background: {c["SUCCESS_BG"]}; border: 1px solid {c["SUCCESS_BORDER"]}; color: {c["SUCCESS"]};
}}
#VisibilityButton[active="false"] {{
    background: {c["ERROR_BG"]}; border-color: {c["ERROR_BORDER"]}; color: {c["ERROR"]};
}}
#VisibilityButton:hover {{ border-color: {c["LINK"]}; }}
#VisibilityHint {{ font-size: 10px; color: {c["MUTED"]}; }}
#PageTab {{
    background: {c["EX_CARD_BG"]};
    border: 1px solid {c["GLASS_BORDER"]};
    border-radius: 20px;
}}
#PageTab:hover {{ border-color: {c["LINK"]}; }}
#PageTab[active="true"] {{ background: {c["LINK_HOVER_BG"]}; border-color: {c["PRIMARY_START"]}; }}
#PageTabIcon {{ background: {c["ART_BG"]}; border-radius: 14px; }}
#PageTabIcon[active="true"] {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                stop:0 {c["PRIMARY_START"]}, stop:1 {c["PRIMARY_END"]});
}}
#PageTabTitle {{ font-size: 16px; font-weight: 700; color: {c["MUTED"]}; }}
#PageTabTitle[active="true"] {{ color: {c["TEXT"]}; }}
#ExerciseTitle {{ font-size: 15px; font-weight: 700; color: {c["TEXT"]}; }}
#ExerciseText {{ font-size: 13px; color: {c["MUTED"]}; }}
#ExerciseScroll, #ExercisePage {{ background: transparent; border: none; }}
#ExerciseScroll QScrollBar:vertical {{ background: transparent; width: 8px; margin: 4px 0; }}
#ExerciseScroll QScrollBar::handle:vertical {{
    background: {c["GLASS_BORDER"]}; border-radius: 4px; min-height: 40px;
}}
#ExerciseScroll QScrollBar::add-line:vertical, #ExerciseScroll QScrollBar::sub-line:vertical {{ height: 0; }}
#Chip {{
    background: {c["EX_CARD_BG"]}; color: {c["MUTED"]};
    border: 1px solid {c["GLASS_BORDER"]}; border-radius: 16px;
    padding: 6px 14px; font-size: 13px; font-weight: 600;
}}
#Chip:hover {{ color: {c["TEXT"]}; }}
#Chip[active="true"] {{ background: {c["LINK"]}; border-color: {c["LINK"]}; color: {c["ICON_ACTIVE"]}; }}
#ExerciseStep {{ font-size: 14px; color: {c["TEXT"]}; }}
#PhaseCard {{
    background: {c["ART_BG"]};
    border: 1px solid {c["GLASS_BORDER"]};
    border-radius: 16px;
}}
#PhaseCard[kind="work"] {{ background: {c["PHASE_WORK_BG"]}; border: 1.5px solid {c["LINK"]}; }}
#PhaseEyebrow {{
    font-size: 11px; font-weight: 700; letter-spacing: 1.5px;
    color: {c["MUTED"]}; background: transparent;
}}
#PhaseEyebrow[kind="work"] {{ color: {c["LINK"]}; }}
#PhaseTitle {{ font-size: 20px; font-weight: 700; color: {c["TEXT"]}; background: transparent; }}
#PhaseHint {{ font-size: 13px; color: {c["MUTED"]}; background: transparent; }}
#PhaseNext {{ font-size: 12px; color: {c["MUTED"]}; }}
#TextBox, #TextBoxTitle {{
    background: {c["INPUT_BG"]}; color: {c["TEXT"]};
    border: 1px solid {c["INPUT_BORDER"]}; border-radius: 12px;
    padding: 4px 8px; font-size: 14px;
}}
#TextBoxTitle {{ font-family: "Sora"; font-size: 26px; font-weight: 700; }}
#StepButton, #PlayButton {{
    background: {c["INPUT_BG"]}; color: {c["LINK"]};
    border: 1px solid {c["INPUT_BORDER"]}; border-radius: 12px; font-size: 18px; font-weight: 600;
}}
#PlayButton {{ border-radius: 17px; }}
#StepButton:hover, #PlayButton:hover {{ border-color: {c["LINK"]}; }}
#TextBox:hover, #TextBoxTitle:hover {{ border-color: {c["INPUT_BORDER_HOVER"]}; }}
#TextBox:focus, #TextBoxTitle:focus {{ border-color: {c["PRIMARY_START"]}; background: {c["INPUT_FOCUS_BG"]}; }}
#TextBox[invalid="true"], #TextBoxTitle[invalid="true"] {{ border-color: {c["ERROR"]}; background: {c["ERROR_BG"]}; }}


/* ---------- number and time inputs (same look as QLineEdit) ---------- */
QSpinBox, QTimeEdit {{
    min-height: 36px;
    background: {c["INPUT_BG"]};
    border: 1.5px solid {c["INPUT_BORDER"]};
    border-radius: 12px;
    padding: 0 10px;
    color: {c["TEXT"]};
}}
QSpinBox:hover, QTimeEdit:hover {{ border-color: {c["INPUT_BORDER_HOVER"]}; }}
QSpinBox:focus, QTimeEdit:focus {{ border-color: {c["PRIMARY_START"]}; background: {c["INPUT_FOCUS_BG"]}; }}
"""


# ======================================================================
# 3. Fonts and shadow helpers
# ======================================================================
_fonts_loaded = False


def load_fonts():
    """Register the bundled Sora / Inter .ttf files with Qt (only once).
    After this, QSS can use font-family: "Sora" / "Inter"."""
    global _fonts_loaded
    if _fonts_loaded:
        return
    for path in sorted(FONTS_DIR.glob("*.ttf")):
        if QFontDatabase.addApplicationFont(str(path)) == -1:
            print(f"Warning: could not load font {path.name}")
    _fonts_loaded = True


def load_icon(name, color, size=22):
    """Load a Lucide icon from assets/icons/<name>.svg in the given color.
    Lucide icons are drawn with the color "currentColor", so we replace that
    word with our color and draw the SVG into a picture (at 2x for sharp edges)."""
    svg = (ICONS_DIR / f"{name}.svg").read_text(encoding="utf-8").replace("currentColor", color)
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(QByteArray(svg.encode("utf-8"))).render(painter)
    painter.end()
    return QIcon(pixmap)


def add_glass_shadow(widget):
    """Give a glass panel a large soft drop shadow in the current theme's color."""
    shadow = QGraphicsDropShadowEffect(blurRadius=70, xOffset=0, yOffset=24)

    def update_color(_theme_name=None):
        r, g, b, opacity = theme.colors["SHADOW"]
        shadow.setColor(QColor(r, g, b, round(opacity * 255)))

    update_color()
    widget.setGraphicsEffect(shadow)
    theme.changed.connect(update_color)
    # the widget is deleted (its shadow too) -> stop updating the shadow's color
    widget.destroyed.connect(lambda: theme.changed.disconnect(update_color)) # new theme -> new shadow color


def add_glow(widget):
    """A soft glow around a small widget, in the current theme's LINK color (e.g. #LocalNote)."""
    glow = QGraphicsDropShadowEffect(blurRadius=22, xOffset=0, yOffset=0)

    def update_color(_theme_name=None):
        color = QColor(theme.colors["LINK"])
        color.setAlpha(150)
        glow.setColor(color)

    update_color()
    widget.setGraphicsEffect(glow)
    theme.changed.connect(update_color)
    widget.destroyed.connect(lambda: theme.changed.disconnect(update_color))


# ======================================================================
# 4. Theme manager - ONE object for the whole app
# ======================================================================
class ThemeManager(QObject):
    changed = pyqtSignal(str)   # sends "light" or "dark" after every change
    CLOCK_CHECK_MS = 60_000     # auto: look at the clock once a minute

    def __init__(self):
        super().__init__()
        # QSettings saves small values on the computer (remembered after closing).
        # The theme choice is kept there so the app opens in the right theme before login;
        # after login, Settings (Firestore) sets it with set_mode().
        self.settings = QSettings("ErgoMon", "UserApp")
        self._read_saved_choice()
        self.name = self._theme_now()                  # what is shown now: "light" or "dark"
        self.clock = QTimer(self)                      # started in apply() (needs the running app)
        self.clock.timeout.connect(lambda: self._show(self._theme_now()))

    def _read_saved_choice(self):
        self.mode = self.settings.value("theme", "light")          # "light", "dark" or "auto"
        self.dark_from = self.settings.value("dark_from", "20:00")  # auto: dark from ...
        self.dark_to = self.settings.value("dark_to", "07:00")      # ... until

    @property
    def colors(self):
        return DARK if self.name == "dark" else LIGHT

    def apply(self):
        """Apply the current theme to the whole application."""
        load_fonts()
        QApplication.instance().setStyleSheet(build_stylesheet(self.colors))
        if not self.clock.isActive():
            self.clock.start(self.CLOCK_CHECK_MS)
        self.changed.emit(self.name)

    def toggle(self):
        """Switch light <-> dark (the theme buttons) and remember the choice."""
        self.set_mode("dark" if self.name == "light" else "light")

    def set_mode(self, mode, dark_from=None, dark_to=None, remember=True):
        """Choose "light", "dark" or "auto" (+ the auto times, "HH:mm").
        remember=False -> only a preview (Settings before Save); restore() undoes it."""
        self.mode = mode
        self.dark_from = dark_from or self.dark_from
        self.dark_to = dark_to or self.dark_to
        if remember:
            self.settings.setValue("theme", self.mode)
            self.settings.setValue("dark_from", self.dark_from)
            self.settings.setValue("dark_to", self.dark_to)
        self._show(self._theme_now())

    def restore(self):
        """Back to the remembered choice (ends a preview)."""
        self._read_saved_choice()
        self._show(self._theme_now())

    def _theme_now(self):
        """"light" or "dark" for the current mode - for auto, by the clock."""
        if self.mode != "auto":
            return self.mode
        now = QTime.currentTime().toString("HH:mm")   # "HH:mm" text compares like the time
        if self.dark_from <= self.dark_to:             # e.g. 13:00 -> 18:00
            dark = self.dark_from <= now < self.dark_to
        else:                                          # over midnight, e.g. 20:00 -> 07:00
            dark = now >= self.dark_from or now < self.dark_to
        return "dark" if dark else "light"

    def _show(self, name):
        """Re-color the app only if the theme really changes."""
        if name != self.name:
            self.name = name
            self.apply()


theme = ThemeManager()
