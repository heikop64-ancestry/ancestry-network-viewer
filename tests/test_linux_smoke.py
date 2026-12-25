from pathlib import Path
import time

from PySide6.QtCore import QSettings
from PySide6.QtPdf import QPdfDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from gedcom.importer import import_gedcom
from genealogy.analysis_graph import build_connection_layout
from genealogy.layout_engine_family_grid import layout_graph_family_grid
from genealogy.pdf_renderer import write_pdf
from genealogy.relative_search import RelativeSearchSettings, search_relatives
from genealogy.svg_renderer import write_svg
from main import MainWindow


def test_desktop_demo_search_graph_and_exports(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / 'settings.ini'), QSettings.IniFormat)
    monkeypatch.setattr(MainWindow, '_last_project_settings', lambda self: settings)
    demo = Path(__file__).resolve().parents[1] / 'examples' / 'demo.ged'
    doc = import_gedcom(demo)
    assert len(doc.people) == 13
    search = RelativeSearchSettings('father', both=True)
    start = next(pid for pid in doc.people if search_relatives(doc, pid, search))

    window = MainWindow()
    try:
        window._apply_document(doc, None, [start])
        panel = window.relative_search_panel
        window.relationship_tabs.setCurrentWidget(panel)
        window.show()
        assert window.isVisible()
        panel.kind.setCurrentIndex(panel.kind.findData('father'))
        panel.both.setChecked(True)
        panel.calculate_button.click()
        deadline = time.monotonic() + 15
        while panel._task is not None and time.monotonic() < deadline:
            QTest.qWait(20)
        assert panel._task is None and panel._hits, panel.status.text()
        assert panel.result_table.model().rowCount() > 0
        panel.open_window_button.click()
        assert panel._window_search_context.isVisible()

        layout = build_connection_layout(doc, panel._hits[0].connection, window.layout_options)
        geometry = layout_graph_family_grid(layout)
        assert geometry.node_rects and geometry.routes
        svg = write_svg(tmp_path / 'connection.svg', layout, geometry)
        assert '<svg' in svg.read_text(encoding='utf-8')
        pdf = write_pdf(tmp_path / 'connection.pdf', layout, geometry)
        reader = QPdfDocument()
        assert reader.load(str(pdf)) == QPdfDocument.Error.None_
        assert reader.pageCount() == 1
        reader.close()
    finally:
        window.close()
        window.deleteLater()
        app.processEvents()
