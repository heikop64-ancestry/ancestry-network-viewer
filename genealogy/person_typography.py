"""Physical typography for person labels, independent of screen DPI."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import os

FONT_REFERENCE_PIXELS = 100
_metric_application = None


@lru_cache(maxsize=1)
def _register_windows_arial():
    # Offscreen Qt does not always discover installed Windows fonts.
    from PySide6.QtGui import QFontDatabase
    if os.name == 'nt' and 'Arial' not in QFontDatabase.families():
        path = Path(os.environ.get('WINDIR', r'C:\Windows')) / 'Fonts' / 'arial.ttf'
        if path.is_file():
            QFontDatabase.addApplicationFont(str(path))


def reference_font():
    from PySide6.QtGui import QFont
    _register_windows_arial()
    font = QFont('Arial')
    font.setPixelSize(FONT_REFERENCE_PIXELS)
    return font


@lru_cache(maxsize=8192)
def label_extent(label: str) -> tuple[float, float]:
    """Measure at a fixed pixel size, so worker and GUI DPI cannot change fit."""
    global _metric_application
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QFontMetricsF
    if QApplication.instance() is None:
        # Layout workers do not otherwise need a GUI application.
        _metric_application = QApplication(['person-label-metrics', '-platform', 'offscreen'])
    metrics = QFontMetricsF(reference_font())
    lines = label.split('\n')
    width = max((max(metrics.horizontalAdvance(line), metrics.boundingRect(line).width())
                 for line in lines), default=0.0)
    height = len(lines) * metrics.lineSpacing()
    return width / FONT_REFERENCE_PIXELS, height / FONT_REFERENCE_PIXELS
