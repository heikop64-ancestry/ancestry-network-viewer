from copy import deepcopy
import time

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QHeaderView, QDialog

import person_group_panel as panel_module
from genealogy.person_groups import find_person_groups, PersonGroupResult
from gedcom.model import Person
from i18n import tr
from test_person_groups import cousin_chain, sibling_cousins
from test_relative_search_panel import FakeTask
from test_relationship_view import window


def open_search(w):
    doc=cousin_chain()
    w._apply_document(doc,None,[])
    w.search_tabs.setCurrentWidget(w.person_group_panel)
    p=w.person_group_panel
    p.year_from.setValue(1900);p.year_to.setValue(1900)
    return doc,p


def choose(p,kind):
    p.mode.setCurrentIndex(p.mode.findData(kind))


def test_global_search_requires_document_but_no_start_person(window):
    w=window
    assert w.search_tabs.count()==2
    assert [w.search_tabs.tabText(i) for i in range(2)]==['Einzelpersonen','Gruppensuche']
    assert not w.person_group_panel.calculate_button.isEnabled()
    w._apply_document(cousin_chain(),None,[])
    w.search_fields['given'].setText('nothing-matches')
    w.search_fields['year'].setText('19')
    assert w.proxy.rowCount()==0 and w.person_group_panel.calculate_button.isEnabled()
    w.search_tabs.setCurrentWidget(w.person_group_panel)
    p=w.person_group_panel
    assert w.search_tabs.currentWidget() is p and not p.isWindow()
    assert (p.year_from.value(),p.year_to.value())==(1800,1900)
    assert p.calculate_button.isEnabled() and p._task is None
    w.search_tabs.setCurrentIndex(0);w.search_tabs.setCurrentWidget(p)
    assert w.person_group_panel is p and w.search_tabs.currentWidget() is p
    assert w.search_fields['given'].text()=='nothing-matches'
    assert not isinstance(p,QDialog)


def test_mode_grade_range_blood_memory_and_year_validation(window):
    doc,p=open_search(window)
    assert not p.degree.isEnabled() and not p.range.isEnabled()
    assert p.only_blood.isChecked() and p.only_blood.isEnabled()
    p.only_blood.setChecked(False)
    assert not p.common.isEnabled()
    choose(p,'cousins')
    assert p.only_blood.isChecked() and not p.only_blood.isEnabled()
    assert p.common.isEnabled() and p.degree.isEnabled()
    p.degree.setCurrentIndex(p.degree.findData(3))
    p.range.setChecked(True)
    p.until.setCurrentIndex(p.until.findData(5))
    assert p.degree_label.text()=='von Grad:' and p.until.isEnabled()
    assert (p.settings().first_degree,p.settings().last_degree)==(3,5)
    p.until.setCurrentIndex(0)
    assert p.settings().last_degree==3
    choose(p,'avuncular')
    assert p.degree.isEnabled()
    choose(p,'all')
    assert not p.only_blood.isChecked() and not p.degree.isEnabled()
    p.year_from.setValue(1910)
    assert not p.calculate_button.isEnabled()
    assert 'darf nicht' in p.status.text()
    assert p._task is None


def test_real_worker_is_lazy_cancellable_and_read_only(window):
    w=window;doc,p=open_search(w)
    choose(p,'cousins');p.common.setChecked(True)
    before=deepcopy(doc),list(w.selected_ids),deepcopy(w.start_rules),w.layout_options
    p.calculate_button.click()
    assert p._task is not None and p.cancel_button.isEnabled()
    deadline=time.monotonic()+15
    while p._task is not None and time.monotonic()<deadline:QTest.qWait(20)
    assert p._task is None,p.status.text()
    assert p._result is not None,p.status.text()
    assert len(p._result.groups)==2
    assert p.tree.topLevelItemCount()==3  # two overlapping groups, one unmatched person
    assert p.tree.header().sectionResizeMode(0)==QHeaderView.Interactive
    assert not p._tasks
    assert (doc,w.selected_ids,w.start_rules,w.layout_options)==before
    calls=[];p.person_details=lambda pid,parent:calls.append((pid,parent))
    root=p.tree.topLevelItem(0)
    p._details(root,0)
    assert not calls
    p._details(root.child(0),0)
    assert calls==[(root.child(0).data(0,Qt.UserRole),p)]


def test_cancellation_new_document_and_errors_never_show_stale_results(window,monkeypatch):
    w=window;doc,p=open_search(w)
    monkeypatch.setattr(panel_module,'AncestryTask',FakeTask)
    p.calculate_button.click();task=p._task
    p.cancel_button.click()
    assert task.was_cancelled and p._task is None
    task.succeeded.emit(find_person_groups(doc,p.settings()))
    assert p._result is None and p.tree.topLevelItemCount()==0
    assert 'abgebrochen' in p.status.text()
    p.calculate_button.click();task=p._task
    p.common.setChecked(True)
    assert task.was_cancelled
    task.failed.emit('old error')
    assert 'old error' not in p.status.text()
    p.calculate_button.click();task=p._task
    w._apply_document(cousin_chain(),None,[])
    assert task.was_cancelled and p.doc is w.doc
    task.succeeded.emit(find_person_groups(doc,p.settings()))
    assert p._result is None
    p.calculate_button.click();task=p._task
    task.failed.emit('test error')
    assert 'test error' in p.status.text() and p._result is None
    p.calculate_button.click();task=p._task
    w.search_tabs.setCurrentIndex(0)
    assert not task.was_cancelled and p._task is task
    w.close()
    assert task.was_cancelled and p._task is None


def test_language_switch_preserves_criteria_selection_and_column_widths(window):
    w=window;doc,p=open_search(w)
    choose(p,'cousins');p.common.setChecked(True)
    p._result_settings=p.settings()
    p._result=find_person_groups(doc,p.settings())
    p._render_results()
    p.tree.setCurrentItem(p.tree.topLevelItem(0).child(0))
    selected=p.tree.currentItem().data(0,Qt.UserRole)
    p.tree.setColumnWidth(0,420)
    settings=p.settings()
    w._set_language('en',persist=False)
    assert w.search_tabs.tabText(0)=='Individuals'
    assert w.search_tabs.tabText(1)=='Group search'
    assert p.mode.currentText()=='Cousins'
    assert p.common.text()=='All members mutually related'
    assert 'every other member' in p.common.toolTip()
    assert 'groups' in p.status.text()
    assert p.settings()==settings and p.tree.columnWidth(0)==420
    assert p.tree.currentItem().data(0,Qt.UserRole)==selected
    w._set_language('de',persist=False)
    assert p.common.text()=='Alle untereinander verwandt'


def test_large_result_members_are_created_only_when_opened(window):
    doc,p=open_search(window)
    people=tuple(f'member{i}' for i in range(24))
    for pid in people:doc.people[pid]=Person(pid,name=pid,birth_date='1900')
    p._result_settings=p.settings()
    p._result=PersonGroupResult(people,tuple(people[i:i+2] for i in range(0,24,2)),())
    p._render_results()
    assert p.tree.topLevelItemCount()==12
    assert all(p.tree.topLevelItem(i).childCount()==0 for i in range(12))
    root=p.tree.topLevelItem(5)
    root.setExpanded(True)
    assert root.childCount()==2
    root.setExpanded(False);root.setExpanded(True)
    assert root.childCount()==2
    p.tree.setCurrentItem(root.child(0))
    window._set_language('en',persist=False)
    assert p.tree.topLevelItem(5).isExpanded()
    assert p.tree.currentItem().data(0,Qt.UserRole)==people[10]


def test_new_source_strings_and_both_help_variants_are_translated(window):
    import ast
    from pathlib import Path
    import i18n
    from help_content import EASY,COMPLEX
    from help_content_en import EASY_EN,COMPLEX_EN
    doc,p=open_search(window)
    for file in ('person_group_panel.py','genealogy/person_groups.py'):
        tree=ast.parse(Path(file).read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if (isinstance(node,ast.Call) and isinstance(node.func,ast.Name)
                    and node.func.id=='tr' and node.args
                    and isinstance(node.args[0],ast.Constant)):
                assert node.args[0].value in i18n._ENGLISH,node.args[0].value
    for text in (EASY,COMPLEX):assert 'Gruppensuche' in text
    for text in (EASY_EN,COMPLEX_EN):assert 'Group search' in text


def test_sibling_checkbox_changes_worker_request_and_renders_one_cousin_group(window):
    w=window
    doc,members=sibling_cousins()
    w._apply_document(doc,None,[])
    w.search_tabs.setCurrentWidget(w.person_group_panel);p=w.person_group_panel
    p.year_from.setValue(1900);p.year_to.setValue(1900)
    choose(p,'cousins');p.common.setChecked(True)
    assert p.siblings.isEnabled() and not p.siblings.isChecked()
    p.siblings.setChecked(True)
    assert p.settings().siblings_as_group
    p.calculate_button.click()
    assert p._task.request['args'][1].siblings_as_group
    deadline=time.monotonic()+15
    while p._task is not None and time.monotonic()<deadline:QTest.qWait(20)
    assert p._result is not None,p.status.text()
    assert len(p._result.groups)==1 and set(p._result.groups[0])==set(members)
    root=p.tree.topLevelItem(0)
    assert root.text(0)=='Cousin-Gruppe 1 · 8 Personen' and root.childCount()==8
    w._set_language('en',persist=False)
    assert p.siblings.text()=='Group siblings together'
    assert root is not p.tree.topLevelItem(0)
    assert p.tree.topLevelItem(0).text(0)=='Cousin group 1 · 8 people'
    assert 'single unit' in p.common.toolTip()
    assert p.settings().siblings_as_group
    p.siblings.setChecked(False)
    assert p._result is None and not p.settings().siblings_as_group
    p.siblings.setChecked(True)
    choose(p,'all');p.only_blood.setChecked(False)
    assert not p.siblings.isEnabled() and not p.settings().siblings_as_group
    choose(p,'cousins')
    assert p.siblings.isEnabled() and p.settings().siblings_as_group


def test_group_row_button_adopts_eight_members_once_and_preserves_existing_rules(window,monkeypatch):
    w=window
    doc,members=sibling_cousins()
    w._apply_document(doc,None,[])
    w.add_start_person(members[0])
    w.start_rules[members[0]]['ancestors']='none'
    preserved=dict(w.start_rules[members[0]])
    w.search_tabs.setCurrentWidget(w.person_group_panel)
    w.resize(1500,1100);w.show()
    w.search_panel.maximize_button.setChecked(True)
    p=w.person_group_panel
    p.year_from.setValue(1900);p.year_to.setValue(1900)
    choose(p,'cousins');p.common.setChecked(True);p.siblings.setChecked(True)
    p._result_settings=p.settings();p._result=find_person_groups(doc,p.settings())
    p._render_results()
    before=deepcopy(doc)
    refreshes=[]
    original=w._refresh_start_person_info
    def refresh():
        refreshes.append(True)
        original()
    monkeypatch.setattr(w,'_refresh_start_person_info',refresh)
    def unexpected(*args):raise AssertionError('Group adoption must not calculate the network')
    monkeypatch.setattr(w,'calculate_start_rules',unexpected)
    QTest.qWait(30)
    root=p.tree.topLevelItem(0)
    assert root.text(3)=='Als Startpersonen übernehmen'
    assert p.tree.header().visualIndex(3)==1
    rect=p.tree.visualRect(p.tree.indexFromItem(root,3))
    assert p.tree.viewport().rect().contains(rect.center())
    QTest.mouseClick(p.tree.viewport(),Qt.LeftButton,pos=rect.center())
    QTest.qWait(30)
    assert set(w.selected_ids)==set(members) and w.selected_list.count()==8
    assert w.start_rules[members[0]]==preserved
    assert all(w.start_rules[pid]['ancestors']=='none' and w.start_rules[pid]['descendants']=='none'
               for pid in members[1:])
    assert len(refreshes)==1
    assert '7 Startpersonen hinzugefügt' in p.adoption_status.text()
    assert doc==before
    QTest.mouseClick(p.tree.viewport(),Qt.LeftButton,pos=rect.center())
    assert len(w.selected_ids)==8 and len(refreshes)==1
    assert '0 Startpersonen hinzugefügt' in p.adoption_status.text()
    w.clear_selected_people()
    p.tree.setCurrentItem(root,3)
    p.tree.setFocus()
    QTest.keyClick(p.tree,Qt.Key_Return)
    assert set(w.selected_ids)==set(members)
    w._set_language('en',persist=False)
    assert '8 starting people added' in p.adoption_status.text()
    assert p.tree.topLevelItem(0).text(3)=='Use as starting people'


def test_overlapping_group_adoption_and_tab_state_are_preserved(window):
    w=window;doc,p=open_search(w)
    choose(p,'cousins');p.common.setChecked(True)
    p._result_settings=p.settings();p._result=find_person_groups(doc,p.settings())
    p._render_results()
    original=p._result
    p.tree.setColumnWidth(0,250)
    p._adopt_group(1)
    p._adopt_group(2)
    assert set(w.selected_ids)=={'a','b','c'} and w.selected_list.count()==3
    w.search_tabs.setCurrentIndex(0)
    w.search_fields['given'].setText('unrelated')
    assert w.proxy.rowCount()==1
    w.search_tabs.setCurrentWidget(p)
    assert p._result is original and p.common.isChecked()
    assert p.tree.columnWidth(0)==250
    assert p.tree.topLevelItemCount()==3
    # Unmatched people are not a found group and have no adoption button.
    unmatched=p.tree.topLevelItem(2)
    assert not unmatched.text(3)
    p._adopt_group(0)
    assert len(w.selected_ids)==3
