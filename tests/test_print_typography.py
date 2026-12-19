from dataclasses import replace
from types import SimpleNamespace
import xml.etree.ElementTree as ET
import re
import zlib

import pytest
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import QDialog, QGraphicsSimpleTextItem

import main
from genealogy.layout_engine import _node_size, layout_graph
from genealogy.layout_model import LayoutInput, LayoutNode, LayoutOptions, LayoutEdge
from genealogy.pdf_renderer import MM_PER_PT, print_page, write_pdf, print_stroke_sizes, FixedPrintStrokes
from genealogy.person_typography import label_extent
from genealogy.svg_renderer import render_svg
from test_relationship_view import window
from test_relative_search import document


def test_box_font_ratio_preserves_roomy_boxes_and_enlarges_only_when_needed(window):
    assert _node_size('Anna', 1, 1.2) == _node_size('Anna', 1, 1.0)
    label = 'WWWWWWWWWWWWWWWW\nGroßer Familienname\n1800–1880'
    opts = LayoutOptions(font_ratio=2.0)
    old_width, old_height = _node_size(label)
    new_width, new_height = _node_size(label, 1, 2)
    assert new_width > old_width and new_height >= old_height
    layout = LayoutInput((LayoutNode('p', label),), (), opts)
    geometry = layout_graph(layout)
    rect = dict(geometry.node_rects)['p']
    width, height = label_extent(label)
    assert rect.width >= width * opts.font_size_pt
    assert rect.height >= height * opts.font_size_pt
    preview = main.LayoutPreviewDialog(layout, geometry, window)
    text = next(item for item in preview.scene.items() if isinstance(item, QGraphicsSimpleTextItem))
    assert text.sceneBoundingRect().width() <= rect.width
    assert text.sceneBoundingRect().height() <= rect.height
    assert text.scale() == pytest.approx(opts.font_size_pt / 100)
    svg = ET.fromstring(render_svg(layout, geometry))
    assert svg.find('.//{http://www.w3.org/2000/svg}text').get('font-size') == '18.00'
    preview.close()


@pytest.mark.parametrize('ratio', [0.8, 1.2, 2.0])
def test_print_format_matches_actual_single_page_pdf(window, tmp_path, ratio):
    label = 'Müller und Westermann\n1800–1880'
    opts = LayoutOptions(font_ratio=ratio)
    layout = LayoutInput((LayoutNode('p', label),), (), opts)
    geometry = layout_graph(layout)
    target_mm = (5000, 1000)
    expected = print_page(layout, geometry, target_mm)
    assert expected.width_mm <= target_mm[0] and expected.height_mm <= target_mm[1]
    assert expected.font_pt == pytest.approx(opts.font_size_pt * expected.scale)
    assert expected.font_mm == pytest.approx(expected.font_pt * MM_PER_PT)
    output = write_pdf(tmp_path/'format.pdf', layout, geometry, target_mm=target_mm)
    pdf = QPdfDocument(window)
    assert pdf.load(str(output)) == QPdfDocument.Error.None_
    assert pdf.pageCount() == 1
    size = pdf.pagePointSize(0)
    assert size.width() == pytest.approx(expected.width_pt, abs=1)
    assert size.height() == pytest.approx(expected.height_pt, abs=1)
    assert 'Müller und Westermann' in pdf.getAllText(0).text()
    assert '1800' in pdf.getAllText(0).text()
    # Check the embedded glyph font and the fractional content transform,
    # not just the value predicted by the UI calculation.
    data = output.read_bytes()
    assert b'/FontFile2' in data
    for match in re.finditer(rb'(?<!end)stream\r?\n', data):
        tail = data[match.end():]
        try:
            content = zlib.decompress(tail[:tail.find(b'endstream')])
        except zlib.error:
            continue
        if b'100 Tf' in content:
            transforms = re.findall(rb'^([0-9.]+) 0 0 ([0-9.]+) [^\r\n]+ cm$', content, re.M)
            assert any(float(x) * 100 == pytest.approx(expected.font_pt, rel=1e-6)
                       and float(y) == pytest.approx(float(x)) for x, y in transforms)
            break
    else:
        pytest.fail('No embedded label font in PDF content')
    pdf.close()


def test_print_controls_and_font_factor_project_roundtrip(window, monkeypatch):
    doc = document()
    window._apply_document(doc, None, ['s'])
    def accept_graphics(dialog):
        dialog.font_ratio.setValue(1.25)
        assert dialog.nominal_font_label.text() == '11.25 pt'
        return QDialog.Accepted
    monkeypatch.setattr(main.GraphicSettingsDialog, 'exec', accept_graphics)
    window.edit_graphic_settings()
    assert window.layout_options.font_ratio == 1.25
    saved = {}
    window.project_manager = SimpleNamespace(project_name='Test', manifest={},
                                            update_state=lambda **state: saved.update(state))
    window.save_project(show_message=False, check_daily_backup=False)
    window._apply_document(doc, None, saved['start_person_ids'], saved['start_person_rules'], saved['global_settings'])
    assert window.layout_options.font_ratio == 1.25
    del saved['global_settings']['layout']['font_ratio']
    window._apply_document(doc, None, saved['start_person_ids'], saved['start_person_rules'], saved['global_settings'])
    assert window.layout_options.font_ratio == 1.0
    layout = LayoutInput((LayoutNode('p', 'Test'),), (), LayoutOptions())
    geometry = layout_graph(layout)
    preview = main.LayoutPreviewDialog(layout, geometry, window)
    def accept_format(dialog):
        assert not dialog.width_mm.isEnabled()
        dialog.fit_format.setChecked(True)
        dialog.width_mm.setValue(200)
        dialog.height_mm.setValue(100)
        assert dialog.width_mm.isEnabled()
        assert 'pt' in dialog.result_label.text()
        return QDialog.Accepted
    monkeypatch.setattr(main.PrintFormatDialog, 'exec', accept_format)
    preview._edit_print_format()
    assert preview.print_target_mm == (200, 100)
    assert preview.print_summary.text() == main._print_page_text(print_page(layout, geometry, (200, 100), margins_mm=(25,)*4))
    preview.close()
    window.project_manager = None
    window._project_dirty = False


@pytest.mark.parametrize('bad', [0.49, 2.01, float('nan')])
def test_invalid_font_ratio(bad):
    with pytest.raises(ValueError):
        replace(LayoutOptions(), font_ratio=bad)


def test_physical_margins_and_svg_dimensions(window, tmp_path):
    layout = LayoutInput((LayoutNode('p', 'Test'),), (), LayoutOptions())
    geometry = layout_graph(layout)
    margins = (12.5, 25, 30, 40)
    target = (5000, 1050)
    page = print_page(layout, geometry, target, margins_mm=margins)
    assert page.width_mm <= target[0] and page.height_mm <= target[1]
    assert page.usable_height_mm == pytest.approx(page.height_mm - 65)
    assert page.usable_width_mm == pytest.approx(page.width_mm - 42.5)
    assert tuple(v * MM_PER_PT for v in page.margins_pt) == pytest.approx(margins)
    svg = ET.fromstring(render_svg(layout, geometry, target_mm=target, margins_mm=margins))
    assert float(svg.get('width')[:-2]) == pytest.approx(page.width_mm)
    assert float(svg.get('height')[:-2]) == pytest.approx(page.height_mm)
    assert svg.find('{http://www.w3.org/2000/svg}g').get('transform') is not None
    pdf_path = write_pdf(tmp_path/'margins.pdf', layout, geometry, target_mm=target, margins_mm=margins)
    pdf = QPdfDocument(window)
    assert pdf.load(str(pdf_path)) == QPdfDocument.Error.None_
    assert pdf.pageCount() == 1
    assert pdf.pagePointSize(0).height() == pytest.approx(page.height_pt)
    assert b'/FontFile2' in pdf_path.read_bytes()
    pdf.close()
    with pytest.raises(ValueError):
        print_page(layout, geometry, (40, 100), margins_mm=margins)


def test_margin_dialog_controls(window):
    layout = LayoutInput((LayoutNode('p', 'Test'),), (), LayoutOptions())
    geometry = layout_graph(layout)
    dialog = main.PrintFormatDialog(layout, geometry, parent=window)
    assert 1050 in (dialog.width_mm.value(), dialog.height_mm.value())
    assert dialog.margins_mm() == (25,)*4
    dialog.uniform_margin.setValue(20)
    dialog.individual_margins.setChecked(True)
    assert dialog.margins_mm() == (20,)*4
    dialog.margin_fields[1].setValue(35)
    assert dialog.margins_mm() == (20, 35, 20, 20)
    dialog.fit_format.setChecked(True)
    dialog.height_mm.setValue(30)
    from PySide6.QtWidgets import QDialogButtonBox
    assert not dialog.buttons.button(QDialogButtonBox.Ok).isEnabled()
    dialog.individual_margins.setChecked(False)
    dialog.uniform_margin.setValue(0)
    assert dialog.buttons.button(QDialogButtonBox.Ok).isEnabled()
    dialog.close()


def test_print_strokes_follow_scale_and_dialog_updates(window):
    layout = LayoutInput((LayoutNode('p', 'Test'),), (), LayoutOptions(child_edge_width=1.3, partner_edge_width=2.1, junction_point_diameter=4.4))
    geometry = layout_graph(layout)
    dialog = main.PrintFormatDialog(layout, geometry, target_mm=(200, 150), parent=window)
    def check():
        page = print_page(layout, geometry, dialog.target_mm(), margins_mm=dialog.margins_mm())
        sizes = print_stroke_sizes(layout, page)
        assert sizes['child'] == pytest.approx(1.3 * page.scale * MM_PER_PT)
        assert sizes['partner'] == pytest.approx(2.1 * page.scale * MM_PER_PT)
        assert sizes['box_pdf'] == pytest.approx(0.8 * page.scale * MM_PER_PT)
        assert sizes['junction'] == pytest.approx(4.4 * page.scale * MM_PER_PT)
        assert all(f'{value:.2f}' in dialog.stroke_label.text() for value in sizes.values())
        return sizes
    first = check()
    dialog.height_mm.setValue(52)
    second = check()
    assert second['child'] < min(first['child'], 0.15)
    assert '0,15' in dialog.warning_label.text()
    dialog.close()


def test_monochrome_pdf_and_svg_exports(window, tmp_path):
    from PySide6.QtCore import QSize
    layout = LayoutInput(
        (LayoutNode('p', 'Parent', True), LayoutNode('q', 'Partner'), LayoutNode('c', 'Child')),
        (LayoutEdge('m', 'p', 'q', 'partnership', 'f'),
         LayoutEdge('pc', 'p', 'c', 'biological_parent_child', 'f'),
         LayoutEdge('qc', 'q', 'c', 'biological_parent_child', 'f')),
        LayoutOptions(dash_unmarried_partnerships=True, child_edge_color='#ff0000', partner_edge_color='#0000ff', start_node_fill='#ffcccc'))
    geometry = layout_graph(layout)
    ns = '{http://www.w3.org/2000/svg}'
    kwargs = dict(target_mm=(200, 150), margins_mm=(10,)*4)
    colored = ET.fromstring(render_svg(layout, geometry, **kwargs))
    mono = ET.fromstring(render_svg(layout, geometry, monochrome=True, **kwargs))
    assert any(element.get('stroke') == '#ff0000' for element in colored.iter(ns+'line'))
    assert any(element.get('fill') == '#ffcccc' for element in colored.iter(ns+'rect'))
    assert all(e.get('stroke') in (None, 'none', '#000000') and
               e.get('fill') in (None, 'none', '#000000', '#ffffff') for e in mono.iter())
    assert any(e.get('stroke-dasharray') for e in mono.iter(ns+'line'))
    assert [e.get('stroke-width') for e in mono.iter(ns+'line')] == [e.get('stroke-width') for e in colored.iter(ns+'line')]
    assert mono.get('viewBox') == colored.get('viewBox')
    for bw in (False, True):
        path = write_pdf(tmp_path/f'plot_{bw}.pdf', layout, geometry, monochrome=bw, **kwargs)
        pdf = QPdfDocument(window)
        assert pdf.load(str(path)) == QPdfDocument.Error.None_
        img = pdf.render(0, QSize(500, 350))
        assert not img.isNull()
        colorful = any(max(c.red(), c.green(), c.blue()) - min(c.red(), c.green(), c.blue()) > 3
                       for y in range(img.height()) for x in range(img.width())
                       for c in (img.pixelColor(x,y),))
        assert colorful is not bw
        assert 'Parent' in pdf.getAllText(0).text()
        assert b'/FontFile2' in path.read_bytes()
        pdf.close()


def test_monochrome_option_survives_print_dialog(window, monkeypatch):
    layout = LayoutInput((LayoutNode('p','Test'),), (), LayoutOptions())
    preview = main.LayoutPreviewDialog(layout, layout_graph(layout), window)
    def accept_format(dialog):
        assert not dialog.monochrome.isChecked()
        dialog.monochrome.setChecked(True)
        return QDialog.Accepted
    monkeypatch.setattr(main.PrintFormatDialog, 'exec', accept_format)
    preview._edit_print_format()
    assert preview.print_monochrome is True
    dialog = main.PrintFormatDialog(layout, preview.geometry, monochrome=preview.print_monochrome)
    assert dialog.monochrome.isChecked()
    dialog.close()
    preview.close()


@pytest.mark.parametrize('target', [(200, 120), (90, 60), (5000, 1050)])
def test_fixed_physical_strokes_in_both_vector_exports(window, tmp_path, target):
    layout = LayoutInput(
        (LayoutNode('p','Parent',True), LayoutNode('q','Partner'), LayoutNode('c','Child')),
        (LayoutEdge('m','p','q','partnership','f'),
         LayoutEdge('pc','p','c','biological_parent_child','f'),
         LayoutEdge('qc','q','c','biological_parent_child','f')),
        LayoutOptions())
    geometry = layout_graph(layout)
    fixed = FixedPrintStrokes(child=.25, partner=.30, box=.18, start=.35, junction=.8)
    params = dict(target_mm=target, margins_mm=(10,)*4, fixed_strokes=fixed)
    expected = print_page(layout, geometry, **params)
    assert expected.width_mm <= target[0] and expected.height_mm <= target[1]
    assert expected.ink_inset_pt * MM_PER_PT >= fixed.junction / 2
    assert print_stroke_sizes(layout, expected) == dict(child=.25,partner=.30,box_pdf=.18,start_pdf=.35,box_svg=.18,start_svg=.35,junction=.8)
    ns = '{http://www.w3.org/2000/svg}'
    svg = ET.fromstring(render_svg(layout, geometry, monochrome=True, **params))
    assert float(svg.get('width')[:-2]) == pytest.approx(expected.width_mm)
    widths = {round(float(e.get('stroke-width')) * expected.scale * MM_PER_PT, 6) for e in svg.iter(ns+'line')}
    assert widths == {.25,.30}
    borders = {round(float(e.get('stroke-width')) * expected.scale * MM_PER_PT, 6) for e in svg.iter(ns+'rect') if e.get('stroke-width')}
    assert borders == {.18,.35}
    circles = list(svg.iter(ns+'circle'))
    assert circles and all(float(e.get('r')) * 2 * expected.scale * MM_PER_PT == pytest.approx(.8) for e in circles)
    assert all(e.get('stroke') in (None,'none','#000000') for e in svg.iter())
    output = write_pdf(tmp_path/'fixed.pdf', layout, geometry, monochrome=True, **params)
    pdf = QPdfDocument(window)
    assert pdf.load(str(output)) == QPdfDocument.Error.None_
    assert pdf.pagePointSize(0).width() == pytest.approx(expected.width_pt)
    assert pdf.pagePointSize(0).height() == pytest.approx(expected.height_pt)
    assert 'Parent' in pdf.getAllText(0).text()
    pdf.close()
    # Inspect the real PDF pen widths (logical units under the page scale).
    data = output.read_bytes()
    for match in re.finditer(rb'(?<!end)stream\r?\n', data):
        tail = data[match.end():]
        try: content = zlib.decompress(tail[:tail.find(b'endstream')])
        except zlib.error: continue
        if b'100 Tf' not in content: continue
        actual = [float(w)*expected.scale*MM_PER_PT for w in re.findall(rb'([0-9.]+) w ',content)]
        for value in (fixed.child, fixed.partner, fixed.box, fixed.start):
            assert any(a == pytest.approx(value, rel=1e-6) for a in actual)
        break
    else: pytest.fail('No drawing content found')


def test_fixed_print_settings_dialog_and_preview(window, monkeypatch):
    layout = LayoutInput((LayoutNode('p','Test'),), (), LayoutOptions())
    preview = main.LayoutPreviewDialog(layout, layout_graph(layout), window)
    def accept_format(dialog):
        assert dialog.fixed_strokes() is None
        dialog.fixed_strokes_enabled.setChecked(True)
        assert dialog.fixed_strokes() == FixedPrintStrokes()
        dialog.fixed_stroke_fields['child'].setValue(.27)
        dialog.fit_format.setChecked(True)
        dialog.width_mm.setValue(200)
        dialog.height_mm.setValue(100)
        assert '0.27 mm' in dialog.stroke_label.text()
        dialog.height_mm.setValue(70)
        assert '0.27 mm' in dialog.stroke_label.text()
        return QDialog.Accepted
    monkeypatch.setattr(main.PrintFormatDialog,'exec',accept_format)
    preview._edit_print_format()
    assert preview.print_fixed_strokes == FixedPrintStrokes(child=.27)
    page = print_page(layout, preview.geometry, preview.print_target_mm,
                      margins_mm=preview.print_margins_mm, fixed_strokes=preview.print_fixed_strokes)
    assert preview.print_summary.text() == main._print_page_text(page)
    preview.close()


@pytest.mark.parametrize('bad',[0,-.1,float('nan'),float('inf')])
def test_fixed_print_sizes_validate(bad):
    with pytest.raises(ValueError):
        FixedPrintStrokes(child=bad)


@pytest.mark.parametrize('position', [(0, 0), (50, 50), (100, 100)])
def test_title_print_dimensions_and_export(window, tmp_path, position):
    from genealogy.pdf_renderer import PrintTitle
    layout = LayoutInput((LayoutNode('p','Person'),), (), LayoutOptions())
    geometry = layout_graph(layout)
    params = dict(target_mm=(400, 200), margins_mm=(10,)*4)
    base = print_page(layout, geometry, **params)
    title = PrintTitle('Ahnen & Familien', 'Arial', 28.5, *position, True)
    page = print_page(layout, geometry, print_title=title, **params)
    assert replace(page, title_geometry=None) == base
    t = page.title_geometry
    assert t.x >= page.margins_pt[0]
    assert t.y >= page.margins_pt[1]
    assert t.x+t.width <= page.width_pt-page.margins_pt[2]+1e-8
    assert t.y+t.height <= page.height_pt-page.margins_pt[3]+1e-8
    ns = '{http://www.w3.org/2000/svg}'
    root = ET.fromstring(render_svg(layout, geometry, print_title=title, **params))
    element = root.find(ns+'text')
    assert element.text == title.text
    assert element.get('font-family') == title.family
    assert element.get('font-weight') == 'bold'
    assert float(element.get('font-size')) == title.font_pt
    assert float(element.get('x')) == pytest.approx(t.baseline_x)
    assert float(element.get('y')) == pytest.approx(t.baseline_y)
    output = write_pdf(tmp_path/'title.pdf', layout, geometry, print_title=title, **params)
    pdf = QPdfDocument(window)
    assert pdf.load(str(output)) == QPdfDocument.Error.None_
    assert pdf.pagePointSize(0).width() == pytest.approx(base.width_pt)
    assert pdf.pagePointSize(0).height() == pytest.approx(base.height_pt)
    assert title.text in pdf.getAllText(0).text()
    assert b'/FontFile2' in output.read_bytes()
    pdf.close()


def test_title_dialog_preview_overlap_and_removal(window, monkeypatch):
    from genealogy.pdf_renderer import PrintTitle, title_overlaps_layout
    layout = LayoutInput((LayoutNode('p','Person'),), (), LayoutOptions())
    geometry = layout_graph(layout)
    preview = main.LayoutPreviewDialog(layout, geometry, window)
    def accept_format(dialog):
        dialog.title_enabled.setChecked(True)
        assert not dialog.buttons.button(main.QDialogButtonBox.Ok).isEnabled()
        dialog.title_text.setText('Familiengeschichte')
        dialog.fit_format.setChecked(True)
        dialog.width_mm.setValue(400)
        dialog.height_mm.setValue(200)
        dialog.title_size.setValue(20)
        dialog.title_x.setValue(50)
        dialog.title_y.setValue(50)
        assert dialog.buttons.button(main.QDialogButtonBox.Ok).isEnabled()
        assert 'Titel kann' in dialog.warning_label.text()
        return QDialog.Accepted
    monkeypatch.setattr(main.PrintFormatDialog,'exec',accept_format)
    preview._edit_print_format()
    assert preview.print_title.text == 'Familiengeschichte'
    assert preview.print_title_item.text() == preview.print_title.text
    page = print_page(layout, geometry, preview.print_target_mm,
                      margins_mm=preview.print_margins_mm, print_title=preview.print_title)
    assert title_overlaps_layout(layout, geometry, page)
    assert preview.print_title_item.scale()*page.scale*100 == pytest.approx(20)
    with pytest.raises(ValueError):
        print_page(layout, geometry, (100,100), margins_mm=(10,)*4,
                   print_title=PrintTitle('Too large', font_pt=999))
    def disable(dialog):
        assert dialog.print_title() == preview.print_title
        dialog.title_enabled.setChecked(False)
        return QDialog.Accepted
    monkeypatch.setattr(main.PrintFormatDialog,'exec',disable)
    preview._edit_print_format()
    assert preview.print_title is None
    assert preview.print_title_item is None
    preview.close()


@pytest.mark.parametrize('alignment', ['center', 'left'])
def test_multiline_print_title_export(window, tmp_path, alignment):
    from genealogy.pdf_renderer import PrintTitle, title_reference_font
    from PySide6.QtGui import QFontMetricsF
    layout = LayoutInput((LayoutNode('p','Person'),), (), LayoutOptions())
    geometry = layout_graph(layout)
    params = dict(target_mm=(400, 200), margins_mm=(10,)*4)
    title = PrintTitle('Familiengeschichte :: Plaas & Co.::::2026', font_pt=23.5,
                       alignment=alignment)
    page = print_page(layout, geometry, print_title=title, **params)
    assert replace(page, title_geometry=None) == print_page(layout, geometry, **params)
    t = page.title_geometry
    assert [line.text for line in t.lines] == ['Familiengeschichte', 'Plaas & Co.', '', '2026']
    assert t.height > title.font_pt * 3
    metrics = QFontMetricsF(title_reference_font(title))
    factor = title.font_pt / 100
    baselines = [line.baseline_y for line in t.lines]
    assert baselines[1]-baselines[0] == pytest.approx(baselines[3]-baselines[2])
    for line in t.lines:
        bounds = metrics.boundingRect(line.text)
        left = min(0, bounds.left()) * factor
        right = max(metrics.horizontalAdvance(line.text), bounds.right()) * factor
        expected = t.x if alignment == 'left' else t.x + (t.width - (right-left))/2
        assert line.baseline_x + left == pytest.approx(expected)
    ns = '{http://www.w3.org/2000/svg}'
    svg = ET.fromstring(render_svg(layout, geometry, print_title=title, **params))
    spans = svg.find(ns+'text').findall(ns+'tspan')
    visible = [line for line in t.lines if line.text]
    assert [span.text for span in spans] == [line.text for line in visible]
    for span, line in zip(spans, visible):
        assert float(span.get('x')) == pytest.approx(line.baseline_x)
        assert float(span.get('y')) == pytest.approx(line.baseline_y)
    output = write_pdf(tmp_path/'multiline.pdf', layout, geometry, print_title=title, **params)
    pdf = QPdfDocument(window)
    assert pdf.load(str(output)) == QPdfDocument.Error.None_
    text = pdf.getAllText(0).text()
    assert '::' not in text
    assert all(line.text in text for line in visible)
    assert pdf.pagePointSize(0).height() == pytest.approx(page.height_pt)
    pdf.close()


def test_multiline_title_dialog_and_preview(window, monkeypatch):
    from genealogy.pdf_renderer import PrintTitle
    from PySide6.QtWidgets import QGraphicsItemGroup
    layout = LayoutInput((LayoutNode('p','Person'),), (), LayoutOptions())
    geometry = layout_graph(layout)
    preview = main.LayoutPreviewDialog(layout, geometry, window)
    def accept_format(dialog):
        dialog.title_enabled.setChecked(True)
        assert '::' in dialog.title_hint.text()
        assert '#808080' in dialog.title_hint.styleSheet()
        dialog.fit_format.setChecked(True)
        dialog.width_mm.setValue(400)
        dialog.height_mm.setValue(200)
        dialog.title_size.setValue(20)
        dialog.title_text.setText('Familiengeschichte::Plaas')
        dialog.title_alignment.setCurrentIndex(dialog.title_alignment.findData('left'))
        assert dialog.print_title().alignment == 'left'
        assert dialog.buttons.button(main.QDialogButtonBox.Ok).isEnabled()
        return QDialog.Accepted
    monkeypatch.setattr(main.PrintFormatDialog, 'exec', accept_format)
    preview._edit_print_format()
    group = preview.print_title_item
    assert isinstance(group, QGraphicsItemGroup)
    assert sorted(item.text() for item in group.childItems()) == ['Familiengeschichte', 'Plaas']
    assert preview.print_title.alignment == 'left'
    def center(dialog):
        assert dialog.title_alignment.currentData() == 'left'
        assert dialog.title_text.text() == 'Familiengeschichte::Plaas'
        dialog.title_alignment.setCurrentIndex(dialog.title_alignment.findData('center'))
        return QDialog.Accepted
    monkeypatch.setattr(main.PrintFormatDialog, 'exec', center)
    preview._edit_print_format()
    assert group.scene() is None
    assert preview.print_title.alignment == 'center'
    with pytest.raises(ValueError):
        PrintTitle(':: ::')
    preview.close()
