from copy import deepcopy
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel
from gedcom.model import GedcomDocument,Person,Note,GedcomNode
from search_filters import matches_person
from test_relationship_view import window


def test_person_search_sorts_birth_dates_by_year(window):
    doc = document()
    dates = {'a': '27 DEC 1890', 'b': '1 JAN 1900', 'c': '2 JAN 1890',
             'd': '', 'e': 'BET 1870 AND 1880'}
    for pid, date in dates.items():
        doc.people.setdefault(pid, Person(pid, name=pid)).birth_date = date
    window._apply_document(doc, None, [])
    column = window.model.BIRTH_COLUMN
    for order, expected in ((Qt.AscendingOrder, [1890, 1890, 1900]),
                            (Qt.DescendingOrder, [1900, 1890, 1890])):
        window.table.sortByColumn(column, order)
        ids = [window.proxy.index(row, 0).data() for row in range(len(dates))]
        assert [window.proxy.index(row, column).data(Qt.UserRole) for row in range(3)] == expected
        assert set(ids[3:]) == {'d', 'e'}
        assert [window.proxy.index(row, column).data() for row in range(len(dates))] == [
            dates[pid] for pid in ids
        ]
    first, second = [window.proxy.mapToSource(window.proxy.index(ids.index(pid), column))
                     for pid in ('a', 'c')]
    assert not window.proxy.lessThan(first, second)
    assert not window.proxy.lessThan(second, first)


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


def test_gui_combines_or_and_wildcards_and_recounts_results(window):
    doc = document()
    doc.people['a'].name = 'Anna /Große Herrenthey/'
    doc.people['b'].name = 'Berta /Grosse-Herrentey/'
    doc.people['c'].name = 'Clara /Haumann/'
    window._apply_document(doc, None, [])
    window.search_fields['surname'].setText('gro%e%Herrent%ey OR Haum%')
    assert window.proxy.rowCount() == 3
    window.search_fields['place'].setText('Mühlen%dorf OR Kirch%')
    assert {window.proxy.index(row, 0).data() for row in range(window.proxy.rowCount())} == {'a', 'c'}
    window.notes_only_checkbox.setChecked(True)
    assert window.proxy.rowCount() == 1 and window.proxy.index(0, 0).data() == 'a'
    assert window.search_count.text() == '1 Treffer'
    window._reset_filters()
    assert window.proxy.rowCount() == 3
