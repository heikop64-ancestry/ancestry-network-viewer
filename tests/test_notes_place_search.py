from copy import deepcopy
from PySide6.QtWidgets import QLabel
from gedcom.model import GedcomDocument,Person,Note,GedcomNode
from search_filters import matches_person
from test_relationship_view import window


def document():
    doc=GedcomDocument()
    doc.people['a']=Person('a',name='Anna /Beispiel/',birth_place='Burgdorf',death_place='Kirchdorf',
        notes=[Note('', 'a', 1,linked_xref='@N1@')],raw_record=GedcomNode(0,'INDI',children=[
            GedcomNode(1,'BAPM',children=[GedcomNode(2,'PLAC','Mühlendorf')])]))
    doc.people['b']=Person('b',name='Berta /Beispiel/',birth_place='Burgdorf',notes=[Note('Gärtnerin','b',1)])
    doc.people['c']=Person('c',name='Clara /Beispiel/',birth_place='Kirchdorf')
    doc.records=[GedcomNode(0,'NOTE','Taufpate war ein Schmied',xref='@N1@')]
    return doc


def test_place_search_includes_personal_events_and_combines_with_notes():
    p=document().people['a']
    assert matches_person(p,place='MÜHLEN')
    assert matches_person(p,place='kirch',notes='SCHMIED',note_text='Taufpate war ein Schmied')
    assert not matches_person(p,place='Kirchdorf',notes='Gärtner',note_text='Taufpate war ein Schmied')
    assert matches_person(document().people['b'],notes='GÄRTNER')


def test_gui_resolves_shared_notes_combines_filters_and_resets(window):
    w=window;doc=document();original=deepcopy(doc)
    w._apply_document(doc,None,[])
    w.search_fields['notes'].setText('SCHMIED')
    assert w.proxy.rowCount()==1 and w.proxy.index(0,0).data()=='a'
    w.search_fields['place'].setText('mühlen')
    assert w.proxy.rowCount()==1
    w.search_fields['given'].setText('Berta')
    assert w.proxy.rowCount()==0
    w._reset_filters()
    assert w.proxy.rowCount()==3 and all(not edit.text() for edit in w.search_fields.values())
    w.search_fields['place'].setText('Burgdorf');w.notes_only_checkbox.setChecked(True)
    assert w.proxy.rowCount()==2
    w.search_fields['notes'].setText('gärtner')
    assert w.proxy.rowCount()==1 and w.proxy.index(0,0).data()=='b'
    assert doc==original


def test_language_switch_preserves_new_filters_and_translates_labels(window):
    w=window;w._apply_document(document(),None,[])
    w.search_fields['notes'].setText('schmied');w.search_fields['place'].setText('burg')
    w._set_language('en',persist=False)
    assert w.search_fields['notes'].text()=='schmied' and w.proxy.rowCount()==1
    assert w.search_fields['place'].text()=='burg'
    labels=[label.text() for label in w.findChildren(QLabel)]
    assert 'Notes:' in labels and 'Place:' in labels
    assert 'linked' in w.search_fields['notes'].toolTip()
    assert 'baptism' in w.search_fields['place'].toolTip()
