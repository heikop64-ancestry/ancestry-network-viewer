"""Deterministic offline UI tests, without a user's saved project settings."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication
from i18n import set_language

@pytest.fixture(scope='session', autouse=True)
def qt_application():
    app = QApplication.instance() or QApplication([])
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/arial.ttf')
    app.setFont(QFont('Arial', 10))
    yield app

@pytest.fixture(autouse=True)
def reset_test_language():
    set_language('de')
    yield
    set_language('de')
