from __future__ import annotations

import base64
import io
import json
import math
import os
import platform
import random
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Optional

import psutil

from PyQt6.QtCore import (
    QByteArray,
    QEasingCurve,
    QEvent,
    QObject,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QUrl,
    pyqtSignal,
    pyqtSlot,
)
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QDragEnterEvent,
    QDropEvent,
    QFont,
    QIcon,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QRadialGradient,
    QShortcut,
)
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTextEdit,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

try:
    from PyQt6.QtWebEngineCore import QWebEnginePage
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    WEBENGINE_AVAILABLE = True
except Exception:
    QWebEnginePage = object  # type: ignore[assignment]
    QWebEngineView = None  # type: ignore[assignment]
    WEBENGINE_AVAILABLE = False


# ---------------------------------------------------------------------------
# Paths and configuration
# ---------------------------------------------------------------------------


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


BASE_DIR = _base_dir()
CONFIG_DIR = BASE_DIR / "config"
API_FILE = CONFIG_DIR / "api_keys.json"
UI_ASSETS = BASE_DIR / "ui_assets"
_OS = platform.system()


def _read_config() -> dict:
    try:
        return json.loads(API_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_config(update: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    data = _read_config()
    data.update(update)
    API_FILE.write_text(json.dumps(data, indent=4), encoding="utf-8")


class Theme:
    BG = "#050507"
    BG_ALT = "#09070d"
    GLASS = "rgba(17, 12, 25, 224)"
    GLASS_SOFT = "rgba(18, 12, 27, 190)"
    GLASS_DARK = "rgba(8, 6, 12, 238)"
    BORDER = "rgba(168, 85, 247, 88)"
    BORDER_SOFT = "rgba(255, 255, 255, 22)"
    ACCENT = "#a855f7"
    ACCENT_2 = "#ec4899"
    CYAN = "#38bdf8"
    GREEN = "#34d399"
    RED = "#fb7185"
    AMBER = "#fbbf24"
    TEXT = "#f5f3ff"
    TEXT_2 = "#c4b5d4"
    TEXT_3 = "#7f718f"

    @classmethod
    def set_accent(cls, value: str) -> None:
        c = QColor(value)
        if c.isValid():
            cls.ACCENT = c.name()
            h, s, v, _ = c.getHsv()
            cls.ACCENT_2 = QColor.fromHsv((h + 326) % 360, min(255, max(120, s)), min(255, v + 22)).name()


_cfg_at_import = _read_config()
if _cfg_at_import.get("ui_color"):
    Theme.set_accent(str(_cfg_at_import["ui_color"]))


# ---------------------------------------------------------------------------
# Shared styles and helpers
# ---------------------------------------------------------------------------


def _glass_style(radius: int = 18, border: str | None = None, background: str | None = None) -> str:
    return f"""
        QFrame {{
            background: {background or Theme.GLASS};
            border: 1px solid {border or Theme.BORDER};
            border-radius: {radius}px;
        }}
    """


def _button_style(active: bool = False, danger: bool = False) -> str:
    color = Theme.RED if danger else Theme.ACCENT
    bg = "rgba(168,85,247,45)" if active else "rgba(255,255,255,9)"
    return f"""
        QPushButton {{
            color: {Theme.TEXT};
            background: {bg};
            border: 1px solid {'rgba(251,113,133,120)' if danger else 'rgba(255,255,255,24)'};
            border-radius: 13px;
            padding: 6px 10px;
            font-family: 'Segoe UI';
            font-size: 12px;
        }}
        QPushButton:hover {{
            color: white;
            background: rgba(168,85,247,54);
            border-color: {color};
        }}
        QPushButton:pressed {{ background: rgba(168,85,247,78); }}
        QPushButton:disabled {{ color: {Theme.TEXT_3}; border-color: rgba(255,255,255,10); }}
    """


def _line_edit_style() -> str:
    return f"""
        QLineEdit, QTextEdit, QComboBox {{
            color: {Theme.TEXT};
            background: rgba(255,255,255,8);
            border: 1px solid rgba(255,255,255,24);
            border-radius: 12px;
            padding: 8px 10px;
            selection-background-color: {Theme.ACCENT};
            font-family: 'Segoe UI';
            font-size: 12px;
        }}
        QLineEdit:focus, QTextEdit:focus, QComboBox:focus {{
            border-color: {Theme.ACCENT};
            background: rgba(168,85,247,16);
        }}
        QComboBox QAbstractItemView {{
            color: {Theme.TEXT};
            background: #120d1b;
            border: 1px solid {Theme.ACCENT};
            selection-background-color: rgba(168,85,247,80);
        }}
    """


def _shadow(widget: QWidget, blur: int = 42, alpha: int = 110, y: int = 10) -> None:
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setColor(QColor(0, 0, 0, alpha))
    effect.setOffset(0, y)
    widget.setGraphicsEffect(effect)


def _label(text: str, size: int = 11, color: str = Theme.TEXT_2, bold: bool = False) -> QLabel:
    w = QLabel(text)
    w.setFont(QFont("Segoe UI", size, QFont.Weight.DemiBold if bold else QFont.Weight.Normal))
    w.setStyleSheet(f"color: {color}; background: transparent; border: none;")
    w.setWordWrap(True)
    return w


def _fmt_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024**2:
        return f"{size / 1024:.1f} KB"
    if size < 1024**3:
        return f"{size / 1024**2:.1f} MB"
    return f"{size / 1024**3:.1f} GB"


# ---------------------------------------------------------------------------
# 3D-ish fallback orb (used when Qt WebEngine is not installed)
# ---------------------------------------------------------------------------


class ParticleOrbFallback(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._state = "INITIALISING"
        self._audio = 0.0
        self._target_audio = 0.0
        self._phase = 0.0
        self._points: list[tuple[float, float, float, float]] = []
        golden = math.pi * (3.0 - math.sqrt(5.0))
        count = 1800
        for i in range(count):
            y = 1.0 - (i / max(1, count - 1)) * 2.0
            radius = math.sqrt(max(0.0, 1.0 - y * y))
            theta = golden * i
            shell = 0.88 + random.random() * 0.14
            self._points.append((
                math.cos(theta) * radius * shell,
                y * shell,
                math.sin(theta) * radius * shell,
                random.random(),
            ))
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    def set_state(self, state: str) -> None:
        self._state = str(state or "IDLE").upper()
        self.update()

    def set_audio_level(self, level: float) -> None:
        self._target_audio = max(0.0, min(1.0, float(level)))

    def set_accent(self, _accent: str) -> None:
        self.update()

    def set_quality(self, _quality: str) -> None:
        pass

    def set_assistant_name(self, _name: str) -> None:
        pass

    def _tick(self) -> None:
        speeds = {
            "SPEAKING": 0.032,
            "THINKING": 0.026,
            "PROCESSING": 0.034,
            "WORKING": 0.034,
            "MUTED": 0.004,
            "SLEEPING": 0.002,
        }
        self._phase += speeds.get(self._state, 0.010)
        procedural = 0.0
        if self._state == "SPEAKING":
            procedural = max(0.0, 0.26 + math.sin(self._phase * 8.0) * 0.18 + math.sin(self._phase * 15.0) * 0.08)
        self._target_audio = max(self._target_audio * 0.90, procedural)
        ease = 0.30 if self._target_audio > self._audio else 0.07
        self._audio += (self._target_audio - self._audio) * ease
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w * 0.50, h * 0.47
        r = min(w, h) * 0.30
        state_scale = 0.80 if self._state in {"MUTED", "SLEEPING"} else 1.0
        r *= state_scale * (1.0 + self._audio * 0.13 + math.sin(self._phase * 1.3) * 0.015)

        glow_strength = 38 if self._state in {"MUTED", "SLEEPING"} else 100
        gradient = QRadialGradient(QPointF(cx, cy), r * 1.7)
        c1 = QColor(Theme.ACCENT); c1.setAlpha(glow_strength)
        c2 = QColor(Theme.ACCENT_2); c2.setAlpha(glow_strength // 3)
        c3 = QColor(0, 0, 0, 0)
        gradient.setColorAt(0.0, c1)
        gradient.setColorAt(0.45, c2)
        gradient.setColorAt(1.0, c3)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(gradient))
        p.drawEllipse(QPointF(cx, cy), r * 1.65, r * 1.65)

        ay = self._phase
        ax = -0.16 + math.sin(self._phase * 0.25) * 0.04
        cyy, syy = math.cos(ay), math.sin(ay)
        cxx, sxx = math.cos(ax), math.sin(ax)
        rendered: list[tuple[float, float, float, float]] = []
        for x, y, z, seed in self._points:
            wave = math.sin(seed * 80 + self._phase * 3 + y * 8)
            noise = 0.08 if self._state in {"THINKING", "PROCESSING", "WORKING", "SPEAKING"} else 0.02
            surface = 1 + wave * noise + self._audio * abs(wave) * 0.08
            x *= surface; y *= surface; z *= surface
            x1 = x * cyy + z * syy
            z1 = -x * syy + z * cyy
            y2 = y * cxx - z1 * sxx
            z2 = y * sxx + z1 * cxx
            depth = 2.55 + z2
            scale = 1.35 / depth
            rendered.append((cx + x1 * r * scale, cy + y2 * r * scale, z2, seed))
        rendered.sort(key=lambda item: item[2])
        for x, y, z, seed in rendered:
            front = max(0.0, min(1.0, (z + 1.05) / 2.1))
            alpha = int((24 + front * 205) * (0.35 if self._state in {"MUTED", "SLEEPING"} else 1.0))
            col = QColor(Theme.ACCENT_2 if seed > 0.86 else Theme.ACCENT)
            col.setAlpha(max(5, min(255, alpha)))
            p.setBrush(col)
            p.setPen(Qt.PenStyle.NoPen)
            size = 0.6 + front * 1.8 + self._audio * 0.8
            p.drawEllipse(QPointF(x, y), size, size)

        p.setPen(QPen(QColor(Theme.ACCENT), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), r * 0.55, r * 0.55)


class OrbHost(QWidget):
    load_status = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._ready = False
        self._pending: list[str] = []
        self._state = "INITIALISING"
        self._fallback: ParticleOrbFallback | None = None
        self._web = None
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        asset = UI_ASSETS / "index.html"
        if WEBENGINE_AVAILABLE and asset.exists() and QWebEngineView is not None:
            try:
                self._web = QWebEngineView(self)
                self._web.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
                self._web.setStyleSheet("background: transparent;")
                self._web.page().setBackgroundColor(QColor(0, 0, 0, 0))
                self._web.loadFinished.connect(self._on_loaded)
                layout.addWidget(self._web)
                self._web.setUrl(QUrl.fromLocalFile(str(asset.resolve())))
            except Exception as exc:
                self._web = None
                self.load_status.emit(f"Web visualizer unavailable: {exc}")

        if self._web is None:
            self._fallback = ParticleOrbFallback(self)
            layout.addWidget(self._fallback)
            QTimer.singleShot(0, lambda: self.load_status.emit(
                "Using built-in particle renderer. Install PyQt6-WebEngine for the enhanced renderer."
            ))

    def _on_loaded(self, ok: bool) -> None:
        self._ready = bool(ok)
        if not ok:
            self.load_status.emit("The enhanced particle page failed to load. Using the built-in renderer.")
            self._activate_fallback()
            return
        self.set_accent(Theme.ACCENT)
        self.set_state(self._state)
        for script in self._pending:
            self._run(script)
        self._pending.clear()
        self.load_status.emit("Enhanced particle renderer online.")


    def _activate_fallback(self) -> None:
        if self._fallback is not None:
            return
        if self._web is not None:
            self._web.hide()
        self._fallback = ParticleOrbFallback(self)
        layout = self.layout()
        if layout is not None:
            layout.addWidget(self._fallback)
        self._fallback.set_state(self._state)
        self._fallback.show()

    def _run(self, script: str) -> None:
        if self._web is None:
            return
        if not self._ready:
            self._pending.append(script)
            return
        try:
            self._web.page().runJavaScript(script)
        except RuntimeError:
            pass

    def set_state(self, state: str) -> None:
        self._state = str(state or "IDLE").upper()
        if self._fallback:
            self._fallback.set_state(self._state)
        self._run(f"window.markLUI && window.markLUI.setState({json.dumps(self._state)});")

    def set_audio_level(self, level: float) -> None:
        level = max(0.0, min(1.0, float(level)))
        if self._fallback:
            self._fallback.set_audio_level(level)
        self._run(f"window.markLUI && window.markLUI.setAudioLevel({level:.4f});")

    def set_accent(self, accent: str) -> None:
        if self._fallback:
            self._fallback.set_accent(accent)
        self._run(f"window.markLUI && window.markLUI.setAccent({json.dumps(accent)});")

    def set_assistant_name(self, name: str) -> None:
        if self._fallback:
            self._fallback.set_assistant_name(name)
        self._run(f"window.markLUI && window.markLUI.setAssistantName({json.dumps(name)});")

    def set_quality(self, quality: str) -> None:
        if self._fallback:
            self._fallback.set_quality(quality)
        self._run(f"window.markLUI && window.markLUI.setQuality({json.dumps(quality)});")


# ---------------------------------------------------------------------------
# Floating controls and panels
# ---------------------------------------------------------------------------


class FloatingButton(QPushButton):
    def __init__(self, icon_text: str, tooltip: str, parent: QWidget | None = None):
        super().__init__(icon_text, parent)
        self.setFixedSize(46, 46)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tooltip)
        self.setFont(QFont("Segoe UI Symbol", 15, QFont.Weight.Medium))
        self.setStyleSheet(f"""
            QPushButton {{
                color: {Theme.TEXT_2};
                background: rgba(14, 10, 21, 205);
                border: 1px solid rgba(255,255,255,22);
                border-radius: 23px;
            }}
            QPushButton:hover {{
                color: white;
                background: rgba(168,85,247,45);
                border: 1px solid {Theme.ACCENT};
            }}
            QPushButton:pressed {{ background: rgba(168,85,247,75); }}
        """)
        _shadow(self, blur=24, alpha=85, y=5)


class ClickScrim(QWidget):
    clicked = pyqtSignal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setStyleSheet("background: rgba(0,0,0,50);")
        self.hide()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class TypewriterLabel(QTextEdit):
    finished = pyqtSignal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setStyleSheet(f"""
            QTextEdit {{
                color: {Theme.TEXT};
                background: transparent;
                border: none;
                padding: 0;
                font-family: 'Segoe UI';
                font-size: 13px;
            }}
            QScrollBar:vertical {{ background: transparent; width: 5px; }}
            QScrollBar::handle:vertical {{ background: rgba(168,85,247,80); border-radius: 2px; }}
        """)
        self._full = ""
        self._pos = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._step)

    def show_text(self, text: str, animate: bool = True) -> None:
        self._timer.stop()
        self._full = text
        self._pos = 0
        self.clear()
        if not animate or len(text) > 1000:
            self.setPlainText(text)
            self.finished.emit()
            return
        self._timer.start(8)

    def _step(self) -> None:
        if self._pos >= len(self._full):
            self._timer.stop()
            self.finished.emit()
            return
        step = 2 if len(self._full) < 400 else 5
        self._pos = min(len(self._full), self._pos + step)
        self.setPlainText(self._full[: self._pos])
        cursor = self.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.setTextCursor(cursor)


class ConversationCard(QFrame):
    close_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("conversationCard")
        self.setStyleSheet(_glass_style(22, "rgba(168,85,247,110)", "rgba(16,11,24,224)"))
        self.setMinimumWidth(320)
        self.setMaximumWidth(420)
        self.setMinimumHeight(150)
        self.setMaximumHeight(340)
        _shadow(self, blur=52, alpha=140, y=12)

        self._hovered = False
        self._speaking = False
        self._role = "assistant"
        self._auto = QTimer(self)
        self._auto.setSingleShot(True)
        self._auto.timeout.connect(self._auto_hide)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 16, 16)
        root.setSpacing(9)

        header = QHBoxLayout()
        self._dot = QLabel("●")
        self._dot.setStyleSheet(f"color: {Theme.ACCENT}; background: transparent; border: none;")
        header.addWidget(self._dot)
        self._name = _label("JARVIS", 10, Theme.TEXT, True)
        header.addWidget(self._name)
        self._role_label = _label("ASSISTANT", 8, Theme.TEXT_3)
        header.addWidget(self._role_label)
        header.addStretch()
        self._time = _label("", 8, Theme.TEXT_3)
        header.addWidget(self._time)
        close = QPushButton("×")
        close.setFixedSize(24, 24)
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.setStyleSheet(_button_style())
        close.clicked.connect(self.close_requested)
        header.addWidget(close)
        root.addLayout(header)

        self._user_bubble = QLabel("")
        self._user_bubble.setWordWrap(True)
        self._user_bubble.setStyleSheet(f"""
            QLabel {{
                color: {Theme.TEXT_2};
                background: rgba(255,255,255,7);
                border: 1px solid rgba(255,255,255,14);
                border-radius: 10px;
                padding: 7px 9px;
                font-family: 'Segoe UI';
                font-size: 11px;
            }}
        """)
        self._user_bubble.hide()
        root.addWidget(self._user_bubble)

        self._message = TypewriterLabel()
        root.addWidget(self._message, 1)

        bottom = QHBoxLayout()
        self._voice = _label("", 8, Theme.ACCENT)
        bottom.addWidget(self._voice)
        bottom.addStretch()
        self._hint = _label("", 8, Theme.TEXT_3)
        bottom.addWidget(self._hint)
        root.addLayout(bottom)

        self.hide()

    def set_assistant_name(self, name: str) -> None:
        self._name.setText(name.upper())

    def set_speaking(self, speaking: bool) -> None:
        self._speaking = speaking
        if speaking:
            self._dot.setText("◉")
            self._voice.setText("▮▮▮  SPEAKING")
            self._auto.stop()
        else:
            self._dot.setText("●")
            self._voice.setText("")
            if self.isVisible():
                self._auto.start(16000)

    def show_message(self, role: str, text: str, assistant_name: str) -> None:
        text = (text or "").strip()
        if not text:
            return
        self._role = role
        self._time.setText(time.strftime("%H:%M"))
        self._name.setText(assistant_name.upper())
        if role == "user":
            self._role_label.setText("YOU")
            self._user_bubble.setText(text)
            self._user_bubble.show()
            self._message.show_text("Listening…", animate=False)
            self._hint.setText("")
            timeout = 9000
        else:
            self._role_label.setText("ASSISTANT")
            self._message.show_text(text, animate=True)
            self._hint.setText("Latest response")
            timeout = 18000
        self.show()
        self.raise_()
        self._auto.start(timeout)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self._auto.stop()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        if not self._speaking:
            self._auto.start(10000)
        super().leaveEvent(event)

    def _auto_hide(self) -> None:
        if not self._hovered and not self._speaking:
            self.hide()


class FileDropZone(QFrame):
    file_selected = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setMinimumHeight(150)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._current_file: str | None = None
        self.setStyleSheet(f"""
            FileDropZone {{
                background: rgba(255,255,255,6);
                border: 1px dashed rgba(168,85,247,120);
                border-radius: 16px;
            }}
            FileDropZone:hover {{ background: rgba(168,85,247,15); border-color: {Theme.ACCENT}; }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(8)
        self._icon = _label("＋", 26, Theme.ACCENT, True)
        self._icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._icon)
        self._title = _label("Drop a file here", 12, Theme.TEXT, True)
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._title)
        self._sub = _label("or click to browse", 9, Theme.TEXT_3)
        self._sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._sub)

    def current_file(self) -> str | None:
        return self._current_file

    def clear_file(self) -> None:
        self._current_file = None
        self._icon.setText("＋")
        self._title.setText("Drop a file here")
        self._sub.setText("or click to browse")

    def _set_file(self, path: str) -> None:
        if not Path(path).is_file():
            return
        self._current_file = path
        p = Path(path)
        size = _fmt_size(p.stat().st_size)
        self._icon.setText("✓")
        self._title.setText(p.name)
        self._sub.setText(f"{p.suffix.upper().lstrip('.') or 'FILE'} · {size} · click to replace")
        self.file_selected.emit(path)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            path, _ = QFileDialog.getOpenFileName(self, "Select a file", str(Path.home()), "All Files (*.*)")
            if path:
                self._set_file(path)
        super().mousePressEvent(event)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        urls = event.mimeData().urls()
        if urls:
            self._set_file(urls[0].toLocalFile())
            event.acceptProposedAction()


class MetricCard(QFrame):
    def __init__(self, name: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setStyleSheet(_glass_style(14, "rgba(255,255,255,18)", "rgba(255,255,255,6)"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(5)
        self._name = _label(name.upper(), 8, Theme.TEXT_3, True)
        layout.addWidget(self._name)
        self._value = _label("--", 16, Theme.TEXT, True)
        layout.addWidget(self._value)
        self._bar = QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setTextVisible(False)
        self._bar.setFixedHeight(5)
        self._bar.setStyleSheet(f"""
            QProgressBar {{ background: rgba(255,255,255,10); border: none; border-radius: 2px; }}
            QProgressBar::chunk {{ background: {Theme.ACCENT}; border-radius: 2px; }}
        """)
        layout.addWidget(self._bar)

    def update_value(self, value: float | None, text: str | None = None) -> None:
        if value is None or value < 0:
            self._value.setText(text or "N/A")
            self._bar.setValue(0)
            return
        self._value.setText(text or f"{value:.0f}%")
        self._bar.setValue(int(max(0, min(100, value))))


class Toast(QFrame):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setStyleSheet(_glass_style(14, "rgba(168,85,247,90)", "rgba(14,10,20,232)"))
        self.setFixedHeight(48)
        _shadow(self, blur=32, alpha=100, y=7)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)
        self._label = _label("", 10, Theme.TEXT)
        layout.addWidget(self._label)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self.hide()

    def show_text(self, text: str, timeout: int = 4200) -> None:
        self._label.setText(text)
        self.adjustSize()
        self.show()
        self.raise_()
        self._timer.start(timeout)


class SetupOverlay(QFrame):
    done = pyqtSignal(str, str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setStyleSheet(_glass_style(24, "rgba(168,85,247,120)", "rgba(10,7,15,248)"))
        self.setFixedSize(480, 420)
        _shadow(self, blur=70, alpha=180, y=18)
        self._os = {"Windows": "windows", "Darwin": "mac", "Linux": "linux"}.get(_OS, "windows")

        root = QVBoxLayout(self)
        root.setContentsMargins(30, 26, 30, 26)
        root.setSpacing(14)
        title = _label("INITIALISE YOUR AI", 19, Theme.TEXT, True)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(title)
        sub = _label("Connect BOB-AI to Gemini and choose the current operating system.", 10, Theme.TEXT_2)
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(sub)
        root.addSpacing(6)
        root.addWidget(_label("GEMINI API KEY", 9, Theme.TEXT_3, True))
        self._key = QLineEdit()
        self._key.setEchoMode(QLineEdit.EchoMode.Password)
        self._key.setPlaceholderText("AIza…")
        self._key.setFixedHeight(44)
        self._key.setStyleSheet(_line_edit_style())
        root.addWidget(self._key)
        root.addWidget(_label("OPERATING SYSTEM", 9, Theme.TEXT_3, True))
        row = QHBoxLayout()
        self._os_buttons: dict[str, QPushButton] = {}
        for key, text in [("windows", "Windows"), ("mac", "macOS"), ("linux", "Linux")]:
            btn = QPushButton(text)
            btn.setFixedHeight(40)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, value=key: self._select_os(value))
            self._os_buttons[key] = btn
            row.addWidget(btn)
        root.addLayout(row)
        self._select_os(self._os)
        root.addStretch()
        start = QPushButton("START ASSISTANT")
        start.setFixedHeight(46)
        start.setCursor(Qt.CursorShape.PointingHandCursor)
        start.setStyleSheet(_button_style(active=True))
        start.clicked.connect(self._submit)
        root.addWidget(start)
        self._error = _label("", 9, Theme.RED)
        self._error.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self._error)

    def _select_os(self, value: str) -> None:
        self._os = value
        for key, btn in self._os_buttons.items():
            btn.setStyleSheet(_button_style(active=key == value))

    def _submit(self) -> None:
        key = self._key.text().strip()
        if len(key) < 16:
            self._error.setText("Enter a valid Gemini API key.")
            return
        self.done.emit(key, self._os)


class FloatingPanel(QFrame):
    close_requested = pyqtSignal()

    def __init__(self, title: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setStyleSheet(_glass_style(24, "rgba(168,85,247,105)", "rgba(12,8,18,244)"))
        _shadow(self, blur=64, alpha=175, y=18)
        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(22, 18, 22, 22)
        self._root.setSpacing(14)
        header = QHBoxLayout()
        self.title_label = _label(title, 15, Theme.TEXT, True)
        header.addWidget(self.title_label)
        header.addStretch()
        close = QPushButton("×")
        close.setFixedSize(28, 28)
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.setStyleSheet(_button_style())
        close.clicked.connect(self.close_requested)
        header.addWidget(close)
        self._root.addLayout(header)
        self.content = QWidget()
        self.content.setStyleSheet("background: transparent; border: none;")
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(12)
        self._root.addWidget(self.content, 1)
        self.hide()


# ---------------------------------------------------------------------------
# Main Window
# ---------------------------------------------------------------------------


class MainWindow(QMainWindow):
    _log_sig = pyqtSignal(str)
    _state_sig = pyqtSignal(str)
    _content_sig = pyqtSignal(str, str)
    _reconfig_sig = pyqtSignal()
    _camera_sig = pyqtSignal(bytes)
    _cam_stream_sig = pyqtSignal(bool)
    _audio_sig = pyqtSignal(float)
    _toast_sig = pyqtSignal(str)

    def __init__(self, face_path: str):
        super().__init__()
        self._face_path = face_path
        cfg = _read_config()
        self._assistant_name = str(cfg.get("assistant_name") or "JARVIS").strip()
        self._user_name = str(cfg.get("user_name") or "").strip()
        self._muted = False
        self._ready = self._check_config()
        self._current_file: str | None = None
        self._camera_streaming = False
        self._last_state = "INITIALISING"
        self._active_panel: str | None = None
        self._log_lines: list[str] = []
        self._panel_map: dict[str, FloatingPanel] = {}
        self._last_net = psutil.net_io_counters()
        self._last_net_time = time.time()

        self.on_text_command: Optional[Callable[[str], None]] = None
        self.on_remote_clicked: Optional[Callable[[], tuple | None]] = None
        self.on_interrupt: Optional[Callable[[], None]] = None

        self.setWindowTitle(f"{self._assistant_name.upper()} — BOB-AI")
        self.setMinimumSize(920, 620)
        self.resize(1280, 760)
        self.setStyleSheet(f"QMainWindow {{ background: {Theme.BG}; }}")
        self._center_window()

        self._central = QWidget()
        self._central.setObjectName("central")
        self._central.setStyleSheet(f"#central {{ background: {Theme.BG}; }}")
        self.setCentralWidget(self._central)

        self._orb = OrbHost(self._central)
        self._orb.load_status.connect(lambda text: self._toast_sig.emit(text))
        self._orb.set_assistant_name(self._assistant_name)
        self._orb.set_accent(Theme.ACCENT)
        self._orb.set_quality(str(cfg.get("animation_quality") or "balanced"))

        self._build_header()
        self._build_status()
        self._build_command_bar()
        self._build_docks()
        self._conversation = ConversationCard(self._central)
        self._conversation.set_assistant_name(self._assistant_name)
        self._conversation.close_requested.connect(self._conversation.hide)
        self._scrim = ClickScrim(self._central)
        self._scrim.clicked.connect(self.close_panel)
        self._toast = Toast(self._central)
        self._camera_preview = self._build_camera_preview()
        self._build_panels()

        self._setup_overlay: SetupOverlay | None = None
        if not self._ready:
            QTimer.singleShot(180, self._show_setup)
        else:
            self._apply_state("LISTENING")

        self._log_sig.connect(self._write_log)
        self._state_sig.connect(self._apply_state)
        self._content_sig.connect(self._show_content)
        self._reconfig_sig.connect(self._show_setup)
        self._camera_sig.connect(self._show_camera_frame)
        self._cam_stream_sig.connect(self._set_camera_stream)
        self._audio_sig.connect(self._orb.set_audio_level)
        self._toast_sig.connect(self._show_toast)

        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(1000)
        self._update_clock()

        self._metric_timer = QTimer(self)
        self._metric_timer.timeout.connect(self._update_metrics)
        self._metric_timer.start(1800)
        self._update_metrics()

        QShortcut(QKeySequence("F4"), self, activated=self._toggle_mute)
        QShortcut(QKeySequence("F11"), self, activated=self._toggle_fullscreen)
        QShortcut(QKeySequence("Escape"), self, activated=self._escape)

    # ----- Build UI ---------------------------------------------------------

    def _build_header(self) -> None:
        self._header = QFrame(self._central)
        self._header.setStyleSheet("background: transparent; border: none;")
        row = QHBoxLayout(self._header)
        row.setContentsMargins(0, 0, 0, 0)
        left = QVBoxLayout()
        self._name_label = _label(self._assistant_name.upper(), 15, Theme.TEXT, True)
        left.addWidget(self._name_label)
        self._sub_label = _label("BOB-AI · LOCAL INTERFACE", 8, Theme.TEXT_3, True)
        left.addWidget(self._sub_label)
        row.addLayout(left)
        row.addStretch()
        self._clock = _label("", 10, Theme.TEXT_2)
        self._clock.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self._clock)

    def _build_status(self) -> None:
        self._status = QFrame(self._central)
        self._status.setStyleSheet(_glass_style(14, "rgba(168,85,247,52)", "rgba(12,8,18,180)"))
        layout = QHBoxLayout(self._status)
        layout.setContentsMargins(13, 6, 13, 6)
        layout.setSpacing(8)
        self._status_dot = QLabel("●")
        self._status_dot.setStyleSheet(f"color: {Theme.AMBER}; background: transparent; border: none;")
        layout.addWidget(self._status_dot)
        self._status_text = _label("INITIALISING", 9, Theme.TEXT_2, True)
        layout.addWidget(self._status_text)
        self._status.adjustSize()

    def _build_command_bar(self) -> None:
        self._command = QFrame(self._central)
        self._command.setStyleSheet(_glass_style(20, "rgba(255,255,255,25)", "rgba(13,9,19,225)"))
        _shadow(self._command, blur=44, alpha=125, y=10)
        row = QHBoxLayout(self._command)
        row.setContentsMargins(11, 9, 10, 9)
        row.setSpacing(8)
        attach = QPushButton("＋")
        attach.setFixedSize(38, 38)
        attach.setToolTip("Open files")
        attach.setCursor(Qt.CursorShape.PointingHandCursor)
        attach.setStyleSheet(_button_style())
        attach.clicked.connect(lambda: self.open_panel("files"))
        row.addWidget(attach)
        self._input = QLineEdit()
        self._input.setPlaceholderText(f"Ask {self._assistant_name}…")
        self._input.setFrame(False)
        self._input.setStyleSheet(f"""
            QLineEdit {{
                color: {Theme.TEXT};
                background: transparent;
                border: none;
                padding: 5px 7px;
                font-family: 'Segoe UI';
                font-size: 13px;
            }}
        """)
        self._input.returnPressed.connect(self._send)
        row.addWidget(self._input, 1)
        self._mic_inline = QPushButton("🎙")
        self._mic_inline.setFixedSize(38, 38)
        self._mic_inline.setToolTip("Mute microphone (F4)")
        self._mic_inline.setCursor(Qt.CursorShape.PointingHandCursor)
        self._mic_inline.setStyleSheet(_button_style())
        self._mic_inline.clicked.connect(self._toggle_mute)
        row.addWidget(self._mic_inline)
        send = QPushButton("➤")
        send.setFixedSize(38, 38)
        send.setToolTip("Send command")
        send.setCursor(Qt.CursorShape.PointingHandCursor)
        send.setStyleSheet(_button_style(active=True))
        send.clicked.connect(self._send)
        row.addWidget(send)

    def _build_docks(self) -> None:
        self._left_dock = QFrame(self._central)
        self._left_dock.setStyleSheet("background: transparent; border: none;")
        left = QVBoxLayout(self._left_dock)
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(10)
        for icon, tip, panel in [
            ("◫", "Conversation history", "history"),
            ("⌁", "Tasks and workflows", "tasks"),
            ("▦", "Calendar and schedules", "calendar"),
            ("⌑", "Files", "files"),
            ("◉", "Camera", "camera"),
            ("⌁", "Remote connection", "remote"),
            ("⌁", "System monitor", "system"),
        ]:
            btn = FloatingButton(icon, tip, self._left_dock)
            btn.clicked.connect(lambda _=False, name=panel: self.open_panel(name))
            left.addWidget(btn)

        self._right_dock = QFrame(self._central)
        self._right_dock.setStyleSheet("background: transparent; border: none;")
        right = QVBoxLayout(self._right_dock)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(10)
        self._interrupt_btn = FloatingButton("■", "Stop assistant speech", self._right_dock)
        self._interrupt_btn.clicked.connect(self._interrupt)
        self._interrupt_btn.hide()
        right.addWidget(self._interrupt_btn)
        self._mute_btn = FloatingButton("🎙", "Mute microphone", self._right_dock)
        self._mute_btn.clicked.connect(self._toggle_mute)
        right.addWidget(self._mute_btn)
        settings = FloatingButton("⚙", "Settings", self._right_dock)
        settings.clicked.connect(lambda: self.open_panel("settings"))
        right.addWidget(settings)
        full = FloatingButton("⛶", "Fullscreen", self._right_dock)
        full.clicked.connect(self._toggle_fullscreen)
        right.addWidget(full)

    def _build_camera_preview(self) -> QFrame:
        frame = QFrame(self._central)
        frame.setStyleSheet(_glass_style(18, "rgba(168,85,247,90)", "rgba(9,6,14,235)"))
        frame.setFixedSize(280, 210)
        _shadow(frame, blur=45, alpha=145, y=10)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(10, 9, 10, 10)
        header = QHBoxLayout()
        header.addWidget(_label("VISUAL INPUT", 9, Theme.TEXT, True))
        header.addStretch()
        close = QPushButton("×")
        close.setFixedSize(24, 24)
        close.setStyleSheet(_button_style())
        close.clicked.connect(frame.hide)
        header.addWidget(close)
        layout.addLayout(header)
        img = QLabel("No frame")
        img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        img.setStyleSheet(f"color: {Theme.TEXT_3}; background: rgba(0,0,0,50); border: none; border-radius: 10px;")
        img.setObjectName("previewImage")
        layout.addWidget(img, 1)
        frame.hide()
        return frame

    def _new_panel(self, key: str, title: str) -> FloatingPanel:
        panel = FloatingPanel(title, self._central)
        panel.close_requested.connect(self.close_panel)
        self._panel_map[key] = panel
        return panel

    def _build_panels(self) -> None:
        # History
        history = self._new_panel("history", "Conversation history")
        self._history_text = QTextEdit()
        self._history_text.setReadOnly(True)
        self._history_text.setPlaceholderText("Conversation and activity will appear here.")
        self._history_text.setStyleSheet(_line_edit_style())
        history.content_layout.addWidget(self._history_text, 1)
        clear = QPushButton("Clear visible history")
        clear.setStyleSheet(_button_style())
        clear.clicked.connect(self._clear_history)
        history.content_layout.addWidget(clear)

        # Tasks
        tasks = self._new_panel("tasks", "Tasks and workflows")
        self._task_state = _label("No active workflow", 14, Theme.TEXT, True)
        tasks.content_layout.addWidget(self._task_state)
        tasks.content_layout.addWidget(_label(
            "Active assistant work will appear here when the backend exposes structured task data.",
            10, Theme.TEXT_2
        ))
        self._recent_activity = QTextEdit()
        self._recent_activity.setReadOnly(True)
        self._recent_activity.setPlaceholderText("Recent tool activity")
        self._recent_activity.setStyleSheet(_line_edit_style())
        tasks.content_layout.addWidget(self._recent_activity, 1)

        # Calendar
        calendar = self._new_panel("calendar", "Calendar and scheduled actions")
        calendar.content_layout.addWidget(_label(time.strftime("%A, %d %B %Y"), 16, Theme.TEXT, True))
        calendar.content_layout.addWidget(_label(
            "No schedule source is connected to this desktop UI yet. Existing reminder actions continue to work through the assistant.",
            10, Theme.TEXT_2
        ))
        empty = QFrame()
        empty.setStyleSheet(_glass_style(16, "rgba(255,255,255,18)", "rgba(255,255,255,5)"))
        el = QVBoxLayout(empty)
        e1 = _label("No visible scheduled actions", 12, Theme.TEXT, True)
        e1.setAlignment(Qt.AlignmentFlag.AlignCenter)
        el.addWidget(e1)
        e2 = _label("Ask the assistant to create a reminder.", 9, Theme.TEXT_3)
        e2.setAlignment(Qt.AlignmentFlag.AlignCenter)
        el.addWidget(e2)
        calendar.content_layout.addWidget(empty)
        calendar.content_layout.addStretch()

        # Files
        files = self._new_panel("files", "Files")
        self._drop_zone = FileDropZone()
        self._drop_zone.file_selected.connect(self._on_file_selected)
        files.content_layout.addWidget(self._drop_zone)
        self._file_hint = _label("Select a file, then tell the assistant what to do with it.", 10, Theme.TEXT_2)
        files.content_layout.addWidget(self._file_hint)
        clear_file = QPushButton("Remove selected file")
        clear_file.setStyleSheet(_button_style())
        clear_file.clicked.connect(self._clear_file)
        files.content_layout.addWidget(clear_file)
        files.content_layout.addStretch()

        # Camera
        camera = self._new_panel("camera", "Camera")
        self._camera_label = QLabel("Camera feed is not active")
        self._camera_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._camera_label.setMinimumHeight(270)
        self._camera_label.setStyleSheet(f"color: {Theme.TEXT_3}; background: rgba(0,0,0,70); border: 1px solid rgba(255,255,255,15); border-radius: 16px;")
        camera.content_layout.addWidget(self._camera_label, 1)
        cam_buttons = QHBoxLayout()
        self._cam_status = _label("Waiting for assistant camera action", 9, Theme.TEXT_3)
        cam_buttons.addWidget(self._cam_status)
        cam_buttons.addStretch()
        stop_cam = QPushButton("Stop preview")
        stop_cam.setStyleSheet(_button_style(danger=True))
        stop_cam.clicked.connect(self.stop_camera_stream)
        cam_buttons.addWidget(stop_cam)
        camera.content_layout.addLayout(cam_buttons)

        # Remote
        remote = self._new_panel("remote", "Remote connection")
        self._remote_qr = QLabel("Generate a remote key to connect your phone")
        self._remote_qr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._remote_qr.setMinimumHeight(245)
        self._remote_qr.setStyleSheet(f"color: {Theme.TEXT_2}; background: rgba(255,255,255,5); border: 1px solid rgba(255,255,255,15); border-radius: 16px;")
        remote.content_layout.addWidget(self._remote_qr)
        self._remote_key = _label("", 16, Theme.ACCENT, True)
        self._remote_key.setAlignment(Qt.AlignmentFlag.AlignCenter)
        remote.content_layout.addWidget(self._remote_key)
        self._remote_url = QLineEdit()
        self._remote_url.setReadOnly(True)
        self._remote_url.setPlaceholderText("Remote URL")
        self._remote_url.setStyleSheet(_line_edit_style())
        remote.content_layout.addWidget(self._remote_url)
        generate = QPushButton("Generate connection key")
        generate.setStyleSheet(_button_style(active=True))
        generate.clicked.connect(self._generate_remote)
        remote.content_layout.addWidget(generate)
        self._remote_connected = _label("", 9, Theme.GREEN)
        self._remote_connected.setAlignment(Qt.AlignmentFlag.AlignCenter)
        remote.content_layout.addWidget(self._remote_connected)

        # System
        system = self._new_panel("system", "System monitor")
        grid = QGridLayout()
        self._metric_cpu = MetricCard("CPU")
        self._metric_ram = MetricCard("Memory")
        self._metric_net = MetricCard("Network")
        self._metric_gpu = MetricCard("GPU")
        self._metric_temp = MetricCard("Temperature")
        grid.addWidget(self._metric_cpu, 0, 0)
        grid.addWidget(self._metric_ram, 0, 1)
        grid.addWidget(self._metric_net, 1, 0)
        grid.addWidget(self._metric_gpu, 1, 1)
        grid.addWidget(self._metric_temp, 2, 0, 1, 2)
        system.content_layout.addLayout(grid)
        system.content_layout.addWidget(_label(
            "GPU and temperature may show N/A when the hardware driver does not expose those values.",
            9, Theme.TEXT_3
        ))
        system.content_layout.addStretch()

        # Settings
        settings = self._new_panel("settings", "Settings")
        settings.content_layout.addWidget(_label("ASSISTANT NAME", 9, Theme.TEXT_3, True))
        self._settings_name = QLineEdit(self._assistant_name)
        self._settings_name.setStyleSheet(_line_edit_style())
        settings.content_layout.addWidget(self._settings_name)
        settings.content_layout.addWidget(_label("YOUR NAME", 9, Theme.TEXT_3, True))
        self._settings_user = QLineEdit(self._user_name)
        self._settings_user.setStyleSheet(_line_edit_style())
        settings.content_layout.addWidget(self._settings_user)
        settings.content_layout.addWidget(_label("ACCENT COLOUR", 9, Theme.TEXT_3, True))
        self._settings_color = QLineEdit(str(_read_config().get("ui_color") or Theme.ACCENT))
        self._settings_color.setPlaceholderText("#a855f7")
        self._settings_color.setStyleSheet(_line_edit_style())
        settings.content_layout.addWidget(self._settings_color)
        settings.content_layout.addWidget(_label("ANIMATION QUALITY", 9, Theme.TEXT_3, True))
        self._settings_quality = QComboBox()
        self._settings_quality.addItems(["Low", "Balanced", "High"])
        saved_quality = str(_read_config().get("animation_quality") or "Balanced").capitalize()
        idx = self._settings_quality.findText(saved_quality)
        self._settings_quality.setCurrentIndex(max(0, idx))
        self._settings_quality.setStyleSheet(_line_edit_style())
        settings.content_layout.addWidget(self._settings_quality)
        save = QPushButton("Save settings")
        save.setStyleSheet(_button_style(active=True))
        save.clicked.connect(self._save_settings)
        settings.content_layout.addWidget(save)
        reconfig = QPushButton("Re-enter Gemini API key")
        reconfig.setStyleSheet(_button_style())
        reconfig.clicked.connect(self._show_setup)
        settings.content_layout.addWidget(reconfig)
        settings.content_layout.addStretch()

        # General content
        content = self._new_panel("content", "Content")
        self._content_title = _label("CONTENT", 10, Theme.ACCENT, True)
        content.content_layout.addWidget(self._content_title)
        self._content_text = QTextEdit()
        self._content_text.setReadOnly(True)
        self._content_text.setStyleSheet(_line_edit_style())
        content.content_layout.addWidget(self._content_text, 1)

    # ----- Layout and window events ----------------------------------------

    def _center_window(self) -> None:
        screen = QApplication.primaryScreen()
        if not screen:
            return
        geometry = screen.availableGeometry()
        self.move(
            geometry.x() + (geometry.width() - self.width()) // 2,
            geometry.y() + (geometry.height() - self.height()) // 2,
        )

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._layout_overlays()

    def _layout_overlays(self) -> None:
        if not hasattr(self, "_orb"):
            return
        w, h = self._central.width(), self._central.height()
        self._orb.setGeometry(0, 0, w, h)
        self._header.setGeometry(28, 21, max(200, w - 56), 48)
        self._status.adjustSize()
        self._status.move((w - self._status.width()) // 2, int(h * 0.75))
        command_w = min(700, max(480, w - 330))
        self._command.setGeometry((w - command_w) // 2, h - 84, command_w, 58)
        self._left_dock.adjustSize()
        self._left_dock.move(22, max(78, (h - self._left_dock.height()) // 2))
        self._right_dock.adjustSize()
        self._right_dock.move(w - self._right_dock.width() - 22, max(100, (h - self._right_dock.height()) // 2))
        card_w = min(390, max(320, int(w * 0.30)))
        self._conversation.resize(card_w, min(310, max(190, int(h * 0.37))))
        self._conversation.move(w - card_w - 88, max(92, int(h * 0.18)))
        self._scrim.setGeometry(0, 0, w, h)
        panel_w = min(460, max(390, w - 210))
        panel_h = min(610, max(460, h - 120))
        for panel in self._panel_map.values():
            panel.setGeometry(84, (h - panel_h) // 2, panel_w, panel_h)
        if self._setup_overlay:
            self._setup_overlay.move((w - self._setup_overlay.width()) // 2, (h - self._setup_overlay.height()) // 2)
        self._camera_preview.move(90, 78)
        self._toast.adjustSize()
        toast_w = min(580, max(280, self._toast.width()))
        self._toast.resize(toast_w, 48)
        self._toast.move((w - toast_w) // 2, 24)

    def closeEvent(self, event) -> None:
        self._metric_timer.stop()
        self._clock_timer.stop()
        super().closeEvent(event)

    # ----- State and messages ----------------------------------------------

    def _check_config(self) -> bool:
        d = _read_config()
        return bool(d.get("gemini_api_key")) and bool(d.get("os_system"))

    def _apply_state(self, state: str) -> None:
        state = str(state or "IDLE").upper()
        self._last_state = state
        self._orb.set_state(state)
        self._status_text.setText(state)
        colors = {
            "LISTENING": Theme.GREEN,
            "SPEAKING": Theme.ACCENT_2,
            "THINKING": Theme.AMBER,
            "PROCESSING": Theme.AMBER,
            "WORKING": Theme.ACCENT,
            "MUTED": Theme.RED,
            "ERROR": Theme.RED,
            "SLEEPING": Theme.TEXT_3,
        }
        col = colors.get(state, Theme.ACCENT)
        self._status_dot.setStyleSheet(f"color: {col}; background: transparent; border: none;")
        self._status_text.setStyleSheet(f"color: {col}; background: transparent; border: none;")
        speaking = state == "SPEAKING"
        self._interrupt_btn.setVisible(speaking)
        self._conversation.set_speaking(speaking)
        if state in {"PROCESSING", "WORKING", "THINKING"}:
            self._task_state.setText(f"{state.title()} current request")
        elif state in {"LISTENING", "IDLE", "SLEEPING"}:
            self._task_state.setText("No active workflow")
        self._layout_overlays()

    def _write_log(self, text: str) -> None:
        text = str(text or "").strip()
        if not text:
            return
        stamp = time.strftime("%H:%M:%S")
        self._log_lines.append(f"[{stamp}] {text}")
        if len(self._log_lines) > 800:
            self._log_lines = self._log_lines[-800:]
        self._history_text.setPlainText("\n".join(self._log_lines))
        cursor = self._history_text.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self._history_text.setTextCursor(cursor)

        lower = text.lower()
        assistant_prefixes = [f"{self._assistant_name.lower()}:", "jarvis:", "assistant:"]
        if lower.startswith("you:"):
            msg = text.split(":", 1)[1].strip() if ":" in text else text
            self._conversation.show_message("user", msg, self._assistant_name)
        elif any(lower.startswith(prefix) for prefix in assistant_prefixes):
            msg = text.split(":", 1)[1].strip() if ":" in text else text
            self._conversation.show_message("assistant", msg, self._assistant_name)
        elif lower.startswith("err") or "error" in lower[:18]:
            self._show_toast(text[:220])

        if text.startswith("[") or text.lower().startswith(("sys:", "file:")):
            old = self._recent_activity.toPlainText()
            lines = (old.splitlines() + [f"[{stamp}] {text}"])[-80:]
            self._recent_activity.setPlainText("\n".join(lines))

    def _send(self) -> None:
        text = self._input.text().strip()
        if not text:
            return
        self._input.clear()
        self._write_log(f"You: {text}")
        self._apply_state("THINKING")
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(text,), daemon=True).start()
        else:
            self._show_toast("The AI session is not connected yet.")

    def _show_content(self, title: str, text: str) -> None:
        self._content_title.setText((title or "CONTENT").upper()[:80])
        self._content_text.setPlainText(text or "")
        self.open_panel("content")

    # ----- Panels -----------------------------------------------------------

    def open_panel(self, name: str) -> None:
        if name not in self._panel_map:
            return
        if self._active_panel == name and self._panel_map[name].isVisible():
            self.close_panel()
            return
        for panel in self._panel_map.values():
            panel.hide()
        self._active_panel = name
        self._scrim.show()
        self._scrim.raise_()
        panel = self._panel_map[name]
        panel.show()
        panel.raise_()
        if name == "remote" and not self._remote_key.text():
            self._remote_connected.setText("")
        self._layout_overlays()

    def close_panel(self) -> None:
        for panel in self._panel_map.values():
            panel.hide()
        self._active_panel = None
        self._scrim.hide()

    def _escape(self) -> None:
        if self._setup_overlay and self._setup_overlay.isVisible() and not self._ready:
            return
        if self._active_panel:
            self.close_panel()
        elif self._conversation.isVisible():
            self._conversation.hide()
        elif self.isFullScreen():
            self.showNormal()

    # ----- Mute, interrupt, fullscreen -------------------------------------

    def _toggle_mute(self) -> None:
        self._muted = not self._muted
        if self._muted:
            self._mute_btn.setText("🔇")
            self._mic_inline.setText("🔇")
            self._apply_state("MUTED")
            self._write_log("SYS: Microphone muted.")
            self._show_toast("Microphone muted")
        else:
            self._mute_btn.setText("🎙")
            self._mic_inline.setText("🎙")
            self._apply_state("LISTENING")
            self._write_log("SYS: Microphone active.")
            self._show_toast("Microphone active")

    def _interrupt(self) -> None:
        if self.on_interrupt:
            threading.Thread(target=self.on_interrupt, daemon=True).start()
        self._apply_state("LISTENING" if not self._muted else "MUTED")
        self._show_toast("Speech interrupted")

    def _toggle_fullscreen(self) -> None:
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    # ----- Setup and settings ----------------------------------------------

    def _show_setup(self) -> None:
        if self._setup_overlay:
            self._setup_overlay.deleteLater()
        self._setup_overlay = SetupOverlay(self._central)
        cfg = _read_config()
        if cfg.get("gemini_api_key"):
            self._setup_overlay._key.setText(str(cfg["gemini_api_key"]))
        self._setup_overlay.done.connect(self._on_setup_done)
        self._setup_overlay.show()
        self._setup_overlay.raise_()
        self._layout_overlays()

    def _on_setup_done(self, key: str, os_name: str) -> None:
        _write_config({"gemini_api_key": key, "os_system": os_name})
        self._ready = True
        if self._setup_overlay:
            self._setup_overlay.hide()
            self._setup_overlay.deleteLater()
            self._setup_overlay = None
        self._apply_state("LISTENING")
        self._write_log(f"SYS: Initialised. OS={os_name.upper()}. {self._assistant_name} online.")

    def _save_settings(self) -> None:
        name = self._settings_name.text().strip() or "JARVIS"
        user_name = self._settings_user.text().strip()
        color_text = self._settings_color.text().strip()
        color = QColor(color_text)
        if not color.isValid():
            self._show_toast("Enter a valid accent colour such as #a855f7")
            return
        quality = self._settings_quality.currentText().lower()
        _write_config({
            "assistant_name": name,
            "user_name": user_name,
            "ui_color": color.name(),
            "animation_quality": quality,
        })
        self._assistant_name = name
        self._user_name = user_name
        Theme.set_accent(color.name())
        self._name_label.setText(name.upper())
        self._input.setPlaceholderText(f"Ask {name}…")
        self._conversation.set_assistant_name(name)
        self._orb.set_assistant_name(name)
        self._orb.set_accent(color.name())
        self._orb.set_quality(quality)
        self.setWindowTitle(f"{name.upper()} — BOB-AI")
        self._show_toast("Settings saved. Some panel colours update after restart.")

    # ----- Files ------------------------------------------------------------

    def _on_file_selected(self, path: str) -> None:
        self._current_file = path
        p = Path(path)
        size = _fmt_size(p.stat().st_size)
        self._file_hint.setText(f"{p.name} · {size} · Tell {self._assistant_name} what to do with it.")
        self._write_log(f"FILE: {p.name} ({size}) loaded")
        if self.on_text_command:
            message = (
                f"[FILE_UPLOADED] path={path} | name={p.name} | "
                f"type={p.suffix.lstrip('.')} | size={size} | "
                f"Briefly tell the user you can see the uploaded file '{p.name}' and ask what they want to do with it."
            )
            threading.Thread(target=self.on_text_command, args=(message,), daemon=True).start()

    def _clear_file(self) -> None:
        self._drop_zone.clear_file()
        self._current_file = None
        self._file_hint.setText("Select a file, then tell the assistant what to do with it.")

    def _clear_history(self) -> None:
        self._log_lines.clear()
        self._history_text.clear()

    # ----- Remote -----------------------------------------------------------

    def _generate_remote(self) -> None:
        if not self.on_remote_clicked:
            self._show_toast("Remote dashboard is not running.")
            return
        try:
            result = self.on_remote_clicked()
        except Exception as exc:
            self._show_toast(f"Remote connection failed: {exc}")
            return
        if not result:
            self._show_toast("Could not generate a remote connection key.")
            return
        url = result[0]
        key = result[1]
        auto = result[2] if len(result) >= 3 else url
        manual = result[3] if len(result) >= 4 else url
        self._remote_key.setText(str(key))
        self._remote_url.setText(str(manual))
        self._remote_connected.setText("Key expires automatically. Scan the QR code on your phone.")
        try:
            import qrcode
            qr = qrcode.QRCode(box_size=6, border=2)
            qr.add_data(auto)
            qr.make(fit=True)
            image = qr.make_image(fill_color="black", back_color="white")
            buf = io.BytesIO()
            image.save(buf, format="PNG")
            px = QPixmap()
            px.loadFromData(buf.getvalue())
            self._remote_qr.setPixmap(px.scaled(230, 230, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        except Exception:
            self._remote_qr.setText(str(auto))

    def notify_phone_connected(self) -> None:
        self._remote_connected.setText("● Phone connected")
        self._show_toast("Phone connected through the remote dashboard")

    # ----- Camera -----------------------------------------------------------

    def _show_camera_frame(self, img_bytes: bytes) -> None:
        px = QPixmap()
        if not px.loadFromData(img_bytes):
            return
        if self._camera_streaming:
            scaled = px.scaled(self._camera_label.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self._camera_label.setPixmap(scaled)
            self._cam_status.setText("Live visual input")
            if self._active_panel != "camera":
                self.open_panel("camera")
        else:
            label = self._camera_preview.findChild(QLabel, "previewImage")
            if label:
                label.setPixmap(px.scaled(label.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            self._camera_preview.show()
            self._camera_preview.raise_()
            QTimer.singleShot(6000, self._camera_preview.hide)

    def start_camera_stream(self) -> None:
        self._cam_stream_sig.emit(True)

    def stop_camera_stream(self) -> None:
        self._cam_stream_sig.emit(False)

    def _set_camera_stream(self, active: bool) -> None:
        self._camera_streaming = bool(active)
        if active:
            self._cam_status.setText("Waiting for live frames…")
            self._camera_label.setText("Waiting for camera frames…")
            self.open_panel("camera")
        else:
            self._cam_status.setText("Camera preview stopped")
            self._camera_label.clear()
            self._camera_label.setText("Camera feed is not active")

    # ----- System monitor and clock ----------------------------------------

    def _update_clock(self) -> None:
        self._clock.setText(time.strftime("%H:%M:%S  ·  %d %b %Y"))

    def _update_metrics(self) -> None:
        try:
            cpu = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory().percent
            now = time.time()
            net = psutil.net_io_counters()
            dt = max(0.1, now - self._last_net_time)
            rate = ((net.bytes_sent - self._last_net.bytes_sent) + (net.bytes_recv - self._last_net.bytes_recv)) / dt / (1024 * 1024)
            self._last_net, self._last_net_time = net, now
            self._metric_cpu.update_value(cpu)
            self._metric_ram.update_value(mem)
            self._metric_net.update_value(min(100, rate * 4), f"{rate:.2f} MB/s")
            gpu = self._get_gpu()
            self._metric_gpu.update_value(gpu)
            temp = self._get_temp()
            self._metric_temp.update_value(None if temp < 0 else min(100, temp), "N/A" if temp < 0 else f"{temp:.0f}°C")
        except Exception:
            pass

    @staticmethod
    def _get_gpu() -> float:
        try:
            import pynvml  # type: ignore
            pynvml.nvmlInit()
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            return float(pynvml.nvmlDeviceGetUtilizationRates(handle).gpu)
        except Exception:
            return -1.0

    @staticmethod
    def _get_temp() -> float:
        try:
            temps = psutil.sensors_temperatures()
            for entries in temps.values():
                if entries:
                    return float(entries[0].current)
        except Exception:
            pass
        return -1.0

    # ----- Misc -------------------------------------------------------------

    def _show_toast(self, text: str) -> None:
        self._toast.show_text(str(text)[:260])
        self._layout_overlays()


# ---------------------------------------------------------------------------
# Public compatibility wrapper expected by main.py
# ---------------------------------------------------------------------------


class _RootShim:
    def __init__(self, app: QApplication):
        self._app = app

    def mainloop(self) -> None:
        self._app.exec()

    def protocol(self, *_args) -> None:
        pass


class JarvisUI:
    """Compatibility layer used by the existing BOB-AI backend."""

    def __init__(self, face_path: str, size=None):
        _ = size
        self._app = QApplication.instance() or QApplication(sys.argv)
        self._app.setStyle("Fusion")
        self._win = MainWindow(face_path)
        self._win.show()
        self.root = _RootShim(self._app)

    @property
    def muted(self) -> bool:
        return self._win._muted

    @muted.setter
    def muted(self, value: bool) -> None:
        if bool(value) != self._win._muted:
            self._win._toggle_mute()

    @property
    def current_file(self) -> str | None:
        return self._win._drop_zone.current_file()

    @property
    def on_text_command(self):
        return self._win.on_text_command

    @on_text_command.setter
    def on_text_command(self, callback) -> None:
        self._win.on_text_command = callback

    @property
    def on_remote_clicked(self):
        return self._win.on_remote_clicked

    @on_remote_clicked.setter
    def on_remote_clicked(self, callback) -> None:
        self._win.on_remote_clicked = callback

    @property
    def on_interrupt(self):
        return self._win.on_interrupt

    @on_interrupt.setter
    def on_interrupt(self, callback) -> None:
        self._win.on_interrupt = callback

    def notify_phone_connected(self) -> None:
        self._win.notify_phone_connected()

    def set_state(self, state: str) -> None:
        self._win._state_sig.emit(state)

    def set_audio_level(self, level: float) -> None:
        """Optional thread-safe audio amplitude hook (0.0–1.0)."""
        try:
            self._win._audio_sig.emit(max(0.0, min(1.0, float(level))))
        except Exception:
            pass

    def write_log(self, text: str) -> None:
        self._win._log_sig.emit(text)

    def wait_for_api_key(self) -> None:
        while not self._win._ready:
            time.sleep(0.1)

    def show_content(self, title: str, text: str) -> None:
        self._win._content_sig.emit((title or "Content")[:80], (text or "")[:12000])

    def prompt_reconfig(self) -> None:
        self._win._ready = False
        self._win._reconfig_sig.emit()

    def show_camera_frame(self, img_bytes: bytes) -> None:
        self._win._camera_sig.emit(img_bytes)

    def start_camera_stream(self) -> None:
        self._win.start_camera_stream()

    def stop_camera_stream(self) -> None:
        self._win.stop_camera_stream()

    @property
    def assistant_name(self) -> str:
        return self._win._assistant_name

    def start_speaking(self) -> None:
        self.set_state("SPEAKING")

    def stop_speaking(self) -> None:
        if not self.muted:
            self.set_state("LISTENING")
