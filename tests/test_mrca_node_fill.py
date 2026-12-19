from dataclasses import replace
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import pytest
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QGraphicsRectItem,QLabel,QDialog
from PySide6.QtPdf import QPdfDocument

import main
from genealogy.analysis_graph import build_connection_layout
from genealogy.kinship import KinshipIndex
from genealogy.layout_adapter import build_layout_input
from genealogy.layout_model import LayoutInput,LayoutNode,LayoutOptions,LayoutRect,LayoutResult
from genealogy.mrca import MRCASettings,calculate_mrca_for_starts
from genealogy.start_rules import StartPersonRules,calculate_multiple_start_persons
from genealogy.route_rendering import node_fill_color
from genealogy.svg_renderer import render_svg
from genealogy.pdf_renderer import write_pdf
from test_relative_search import document
from test_relationship_view import window,global_document


def test_only_selected_ancestors_are_marked_in_normal_and_connection_layouts():
    doc=document();starts=['s','cousin']
    rules=calculate_multiple_start_persons(doc,[StartPersonRules(p) for p in starts])
    mrca=calculate_mrca_for_starts(doc,starts,MRCASettings('youngest'))
    layout=build_layout_input(doc,rules,mrca=mrca)
    assert {n.xref for n in layout.nodes if n.is_mrca}=={'G','H'}
    assert {n.xref for n in layout.nodes}==mrca.people
    assert not {'P','uncle','s','cousin'} & {n.xref for n in layout.nodes if n.is_mrca}
    ordinary=calculate_multiple_start_persons(doc,[StartPersonRules('s',True)])
    assert not any(n.is_mrca for n in build_layout_input(doc,ordinary).nodes)
    entry=KinshipIndex(doc).connection_catalog(starts)[0]
    focused=build_connection_layout(doc,entry,LayoutOptions())
    assert {n.xref for n in focused.nodes if n.is_mrca}==set(entry.ancestors)


def test_global_common_ancestor_older_than_pairwise_mrca_is_marked():
    doc=global_document();starts=['a','b','c']
    rules=calculate_multiple_start_persons(doc,[StartPersonRules(p) for p in starts])
    mrca=calculate_mrca_for_starts(doc,starts,MRCASettings('youngest',only_common_to_all=True))
    layout=build_layout_input(doc,rules,mrca=mrca)
    marked={n.xref for n in layout.nodes if n.is_mrca}
    assert {'X','Y'} <= marked
    assert not marked & {'L','M','N','a','b','c'}


def test_fill_priority_and_independence_from_line_highlighting():
    options=LayoutOptions(mrca_node_fill='#12ab34',start_node_fill='#012345',male_node_fill='#123456')
    node=LayoutNode('p','Person',is_mrca=True,sex='M')
    layout=LayoutInput((node,),(),options)
    assert node_fill_color(layout,node)=='#12ab34'
    assert node_fill_color(layout,replace(node,is_start=True))=='#012345'
    assert node_fill_color(layout,replace(node,is_mrca=False))=='#123456'
    assert node_fill_color(replace(layout,options=replace(options,highlight_mrca_connections=True)),node)=='#12ab34'


def test_preview_svg_and_pdf_use_the_same_mrca_fill(window,tmp_path):
    color='#00cc88'
    node=LayoutNode('a','MRCA',is_mrca=True)
    layout=LayoutInput((node,),(),LayoutOptions(mrca_node_fill=color))
    geometry=LayoutResult((('a',LayoutRect(20,20,120,52)),),(),180,100)
    preview=main.LayoutPreviewDialog(layout,geometry,window)
    boxes=[item for item in preview.scene.items() if isinstance(item,QGraphicsRectItem) and item.data(0)=='a']
    assert len(boxes)==1 and boxes[0].brush().color().name()==color
    root=ET.fromstring(render_svg(layout,geometry))
    assert root.find('{http://www.w3.org/2000/svg}g/{http://www.w3.org/2000/svg}rect').get('fill')==color
    pdf=write_pdf(tmp_path/'mrca.pdf',layout,geometry)
    reader=QPdfDocument(window)
    assert reader.load(str(pdf))==QPdfDocument.Error.None_
    assert reader.pageCount()==1
    image=reader.render(0,QSize(440,280))
    coloured=sum(image.pixelColor(x,y).name()==color
                 for x in range(0,image.width(),4) for y in range(0,image.height(),4))
    assert coloured>100
    reader.close();preview.close()


def test_graphics_edit_save_load_and_legacy_default(window,monkeypatch):
    w=window;doc=document();w._apply_document(doc,None,['s','cousin'])
    def accept(dialog):
        dialog.colors['mrca_node_fill'].color='#ab12cd'
        return QDialog.Accepted
    monkeypatch.setattr(main.GraphicSettingsDialog,'exec',accept)
    w.edit_graphic_settings()
    assert w.layout_options.mrca_node_fill=='#ab12cd'
    saved={}
    w.project_manager=SimpleNamespace(project_name='Test',manifest={},update_state=lambda **state:saved.update(state))
    w.save_project(show_message=False,check_daily_backup=False)
    assert saved['global_settings']['layout']['mrca_node_fill']=='#ab12cd'
    w._apply_document(doc,None,saved['start_person_ids'],saved['start_person_rules'],saved['global_settings'])
    assert w.layout_options.mrca_node_fill=='#ab12cd'
    del saved['global_settings']['layout']['mrca_node_fill']
    w._apply_document(doc,None,saved['start_person_ids'],saved['start_person_rules'],saved['global_settings'])
    assert w.layout_options.mrca_node_fill=='#fff2cc'
    w._set_language('en',persist=False)
    dialog=main.GraphicSettingsDialog(w.layout_options,w)
    assert 'MRCA person box fill:' in [label.text() for label in dialog.findChildren(QLabel)]
    assert 'Starting people' in dialog.colors['mrca_node_fill'].toolTip()
    dialog.close();w._project_dirty=False


@pytest.mark.parametrize('bad',['red','#12345z',None])
def test_invalid_mrca_fill_is_rejected(bad):
    with pytest.raises(ValueError):LayoutOptions(mrca_node_fill=bad)


def test_layout_menu_options_save_with_project_and_default_to_on(window):
    doc = document()
    actions = (window.fast_layout_action, window.indexed_routing_action,
               window.adjacent_partners_action, window.debug_info_action)
    assert all(action.isChecked() for action in actions)
    window._apply_document(doc, None, ['s'])
    assert all(action.isChecked() for action in actions)
    assert window.layout_options.engine == 'family_grid_fast'
    assert window.layout_options.indexed_routing
    assert window.layout_options.adjacent_extra_partners
    assert window.layout_options.debug_info
    for action in actions:
        action.setChecked(False)
    saved = {}
    window.project_manager = SimpleNamespace(
        project_name='Test', manifest={}, update_state=lambda **state: saved.update(state))
    window.save_project(show_message=False, check_daily_backup=False)
    global_settings = saved['global_settings']
    assert global_settings['layout']['indexed_routing'] is False
    window._apply_document(doc, None, ['s'], saved['start_person_rules'], global_settings)
    assert not any(action.isChecked() for action in actions)
    for field in ('engine', 'indexed_routing', 'adjacent_extra_partners', 'debug_info'):
        del global_settings['layout'][field]
    window._apply_document(doc, None, ['s'], saved['start_person_rules'], global_settings)
    assert all(action.isChecked() for action in actions)
