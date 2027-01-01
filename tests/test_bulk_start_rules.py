from copy import deepcopy
from types import SimpleNamespace

from gedcom.model import GedcomDocument,Person
from genealogy.start_rules import StartPersonRules
from genealogy.mrca import MRCASettings
from genealogy.siblings import SiblingSettings
from main import CalculationWorker,_START_RULE_DEFAULTS
from test_relationship_view import window,global_document


def test_new_starts_default_to_no_ancestors_or_descendants(window):
    w=window
    assert not w.apply_all_start_rules_button.isEnabled()
    assert not w.reset_all_start_rules_button.isEnabled()
    assert w.ancestor_rule_combo.currentData()=='none'
    assert w.descendant_rule_combo.currentData()=='none'
    doc=global_document();w._apply_document(doc,None,[])
    assert not w.apply_all_start_rules_button.isEnabled()
    w.add_start_person('a')
    assert w.start_rules['a'] == _START_RULE_DEFAULTS
    assert w.descendant_depth_combo.currentData() == 'all'
    assert not w.descendant_depth_combo.isEnabled()
    assert not w.ancestor_depth_combo.isEnabled()
    assert w.apply_all_start_rules_button.isEnabled() and w.reset_all_start_rules_button.isEnabled()
    w.clear_selected_people()
    assert not w.apply_all_start_rules_button.isEnabled() and not w.reset_all_start_rules_button.isEnabled()


def test_bulk_rules_for_thirty_starts_and_reset_leave_mrca_and_extras_alone(window,monkeypatch):
    w=window
    doc=GedcomDocument(people={str(i):Person(str(i),name=f'Person {i}') for i in range(30)})
    stored={pid:{'ancestors':'Y' if i%2 else 'all','ancestor_depth':i%15+1,
                 'descendants':'X' if i%2 else 'none'} for i,pid in enumerate(doc.people)}
    w._apply_document(doc,None,list(doc.people),stored)
    w.mrca_enabled_checkbox.setChecked(True)
    w.mrca_mode_combo.setCurrentIndex(w.mrca_mode_combo.findData('youngest'))
    w.mrca_limit_combo.setCurrentIndex(w.mrca_limit_combo.findData(-5))
    w.mrca_show_checkbox.setChecked(True)
    w.mrca_only_common_checkbox.setChecked(True)
    w.mrca_independent_checkbox.setChecked(True)
    w.selected_list.setCurrentRow(11)
    w.ancestor_rule_combo.setCurrentIndex(w.ancestor_rule_combo.findData('X'))
    w.ancestor_depth_combo.setCurrentIndex(w.ancestor_depth_combo.findData(4))
    w.descendant_rule_combo.setCurrentIndex(w.descendant_rule_combo.findData('Y'))
    assert w.descendant_depth_combo.isEnabled()
    w.descendant_depth_combo.setCurrentIndex(w.descendant_depth_combo.findData(3))
    mrca_before=(w.mrca_enabled,w.mrca_mode,w.mrca_maximum_generation,w.mrca_show_connections,
                 w.mrca_only_common_to_all,w.mrca_independent_paths,w.mrca_selected_connection,
                 w.sibling_settings,w.spouse_settings)
    before=deepcopy(doc)
    def unexpected(*args):raise AssertionError('Bulk rules must not recalculate network or relationships')
    monkeypatch.setattr(w,'calculate_start_rules',unexpected)
    monkeypatch.setattr(w,'_refresh_start_person_info',unexpected)
    dirty_marks=[]
    monkeypatch.setattr(w,'_mark_project_dirty',lambda:dirty_marks.append(True))
    w.apply_all_start_rules_button.click()
    assert len(dirty_marks)==1
    assert all(r=={'ancestors':'X','ancestor_depth':4,'descendants':'Y','descendant_depth':3}
               for r in w.start_rules.values())
    assert len({id(r) for r in w.start_rules.values()})==30
    assert w.selected_list.currentRow()==11
    w.reset_all_start_rules_button.click()
    assert all(r==_START_RULE_DEFAULTS for r in w.start_rules.values())
    assert len(dirty_marks)==2 and w.selected_list.currentRow()==11
    assert w.ancestor_rule_combo.currentData()==w.descendant_rule_combo.currentData()=='none'
    assert w.ancestor_depth_combo.currentData()=='all' and not w.ancestor_depth_combo.isEnabled()
    assert w.descendant_depth_combo.currentData()=='all' and not w.descendant_depth_combo.isEnabled()
    assert (w.mrca_enabled,w.mrca_mode,w.mrca_maximum_generation,w.mrca_show_connections,
            w.mrca_only_common_to_all,w.mrca_independent_paths,w.mrca_selected_connection,
            w.sibling_settings,w.spouse_settings)==mrca_before
    assert doc==before
    w.reset_all_start_rules_button.click()
    assert len(dirty_marks)==2


def test_saved_individual_rules_survive_loading_and_bulk_changes_round_trip(window):
    w=window;doc=global_document()
    saved_rules={'a':{'ancestors':'all','ancestor_depth':7,'descendants':'X','descendant_depth':2},
                 'b':{'ancestors':'Y','ancestor_depth':2,'descendants':'all'}}
    w._apply_document(doc,None,['a','b'],saved_rules)
    assert w.start_rules == {**saved_rules, 'b': {**saved_rules['b'], 'descendant_depth': 'all'}}
    assert w.descendant_depth_combo.currentText() == '+2'
    assert w.ancestor_rule_combo.currentData()=='all'
    w.apply_all_start_rules_button.click()
    saved={}
    w.project_manager=SimpleNamespace(project_name='Test',manifest={},
        update_state=lambda **state:saved.update(state))
    w.save_project(show_message=False,check_daily_backup=False)
    w._apply_document(doc,None,saved['start_person_ids'],saved['start_person_rules'],saved['global_settings'])
    assert w.start_rules=={'a':saved_rules['a'],'b':saved_rules['a']}
    w.add_start_person('c')
    assert w.start_rules['c']==_START_RULE_DEFAULTS
    # Avoid a save prompt when the fixture closes the synthetic project.
    w._project_dirty=False


def test_mrca_paths_still_found_with_both_normal_directions_disabled(window):
    w=window;doc=global_document();w._apply_document(doc,None,['a','b'])
    w.mrca_enabled_checkbox.setChecked(True)
    w.reset_all_start_rules_button.click()
    rules=[StartPersonRules(pid,False,False) for pid in w.selected_ids]
    worker=CalculationWorker(7,doc,rules,SiblingSettings(),MRCASettings('youngest'))
    outputs=[];errors=[]
    worker.signals.completed.connect(lambda token,result:outputs.append(result))
    worker.signals.failed.connect(lambda token,message:errors.append(message))
    worker.run()
    assert not errors and len(outputs)==1
    regular,_,_,mrca,_,_=outputs[0]
    assert regular.people=={'a','b'}
    assert mrca.people=={'a','b','L','M','G'}
    assert len(mrca.edges)==4
    assert w.mrca_enabled_checkbox.isChecked()


def test_bulk_button_language_and_help(window):
    from help_content import EASY,COMPLEX
    from help_content_en import EASY_EN,COMPLEX_EN
    w=window;w._apply_document(global_document(),None,['a','b'])
    before=deepcopy(w.start_rules)
    w._set_language('en',persist=False)
    assert w.apply_all_start_rules_button.text()=='Apply to all starting people'
    assert w.reset_all_start_rules_button.text()=='Reset all to defaults'
    assert 'MRCA' in w.apply_all_start_rules_button.toolTip()
    assert 'None' in w.reset_all_start_rules_button.toolTip()
    assert w.start_rules==before
    w._set_language('de',persist=False)
    assert w.apply_all_start_rules_button.text()=='Für alle Startpersonen übernehmen'
    assert w.reset_all_start_rules_button.text()=='Alle auf Standard zurücksetzen'
    for text in (EASY,COMPLEX):assert 'Alle auf Standard zurücksetzen' in text
    for text in (EASY_EN,COMPLEX_EN):assert 'Reset all to defaults' in text
