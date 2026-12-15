from copy import deepcopy
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from test_relationship_view import window
from test_all_relationship_paths import alternate_document


def test_direct_relationship_maximize_restores_sizes_and_state(window):
    w=window
    w._apply_document(alternate_document(),None,['a','b'])
    w.show();w.resize(1400,850);QTest.qWait(30)
    splitter=w.search_relationship_splitter
    splitter.setSizes([400,350]);QTest.qWait(20)
    sizes=splitter.sizes()
    before=(deepcopy(w.start_rules),list(w.selected_ids),w.relationship_tabs.currentIndex(),w.start_person_info._template)
    button=w.relationship_group.maximize_button
    assert button.isVisibleTo(w) and not w.search_panel.collapse_button.isChecked()
    QTest.mouseClick(button,Qt.LeftButton);QTest.qWait(20)
    assert button.isChecked() and w.search_panel.isHidden()
    assert splitter.sizes()[1]>sizes[1]
    assert w.height()<=850
    QTest.mouseClick(button,Qt.LeftButton);QTest.qWait(20)
    assert not w.search_panel.isHidden() and not button.isChecked()
    assert all(abs(a-b)<10 for a,b in zip(sizes,splitter.sizes()))
    assert before==(w.start_rules,w.selected_ids,w.relationship_tabs.currentIndex(),w.start_person_info._template)


def test_panel_maximize_modes_are_exclusive_and_bilingual(window):
    w=window;w.show();QTest.qWait(20)
    w.search_panel.collapse_button.setChecked(True)
    w.relationship_group.maximize_button.setChecked(True)
    w.relationship_group.maximize_button.setChecked(False)
    assert w.search_panel.collapse_button.isChecked() and not w.search_panel.content.isVisible()
    w.search_panel.maximize_button.setChecked(True)
    w.relationship_group.maximize_button.setChecked(True)
    assert not w.search_panel.maximize_button.isChecked() and not w.relationship_group.isHidden()
    w._set_language('en',persist=False)
    assert 'relationship' in w.relationship_group.maximize_button.toolTip().lower()
    w.relationship_group.maximize_button.setChecked(False)
    assert 'relationship' in w.relationship_group.maximize_button.toolTip().lower()
