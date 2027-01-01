from types import SimpleNamespace

from main import _START_PERSON_PAUSED_ROLE
from test_mrca_adoption import normal_calculation
from test_relationship_view import global_document, window


def save_and_reload(w):
    saved = {}
    doc = w.doc
    w.project_manager = SimpleNamespace(project_name='Test', manifest={},
                                        update_state=lambda **state: saved.update(state))
    w.save_project(show_message=False, check_daily_backup=False)
    w._apply_document(doc, None, saved['start_person_ids'], saved['start_person_rules'],
                      saved['global_settings'])
    return saved


def test_pause_keeps_person_and_rules_and_filters_relationship_and_network(window, monkeypatch):
    w = window
    doc = global_document()
    w._apply_document(doc, None, ['a', 'b', 'c'], {
        'c': {'ancestors': 'all', 'ancestor_depth': 2, 'descendants': 'all', 'hide_siblings': True},
    })
    w.mrca_enabled_checkbox.setChecked(True)
    w.mrca_mode_combo.setCurrentIndex(w.mrca_mode_combo.findData('youngest'))
    w.mrca_only_common_checkbox.setChecked(True)
    w.start_connections_checkbox.setChecked(True)
    w.show_kinship_path.setChecked(True)
    w.kinship_all_checkbox.setChecked(True)
    w.selected_list.setCurrentRow(2)
    original = dict(w.start_rules['c'])

    w.pause_start_person_checkbox.click()
    assert w.selected_list.currentRow() == 2
    assert w.selected_ids == ['a', 'b', 'c']
    assert w.selected_list.item(2, 0).data(_START_PERSON_PAUSED_ROLE) is True
    assert w.pause_start_person_checkbox.isEnabled() and w.pause_start_person_checkbox.isChecked()
    assert not any(widget.isEnabled() for widget in (
        w.ancestor_rule_combo, w.ancestor_depth_combo, w.descendant_rule_combo,
        w.descendant_depth_combo, w.hide_siblings_checkbox,
        w.apply_all_start_rules_button, w.reset_all_start_rules_button,
    ))
    assert not w._kinship_search_keys
    assert 'Temporär deaktiviert' in w.start_person_info.toPlainText()

    w.selected_list.setCurrentRow(0)
    assert w.ancestor_rule_combo.isEnabled() and not w.pause_start_person_checkbox.isChecked()
    assert w._kinship_search_keys == (('a', 'b'),)
    assert w.kinship_compare_combo.findData('c') == -1
    w.apply_all_start_rules_button.click()
    assert w.start_rules['c'] == {**original, 'paused': True}

    layout, mrca, _ = normal_calculation(w, monkeypatch)
    assert mrca.common_to_all_ancestor_xrefs == {'G'}
    assert {node.xref for node in layout.nodes}.isdisjoint({'c', 'N'})

    w.selected_list.setCurrentRow(2)
    w.pause_start_person_checkbox.click()
    assert w.selected_list.item(2, 0).data(_START_PERSON_PAUSED_ROLE) is False
    assert w.start_rules['c'] == original
    assert w.ancestor_depth_combo.currentData() == 2 and w.ancestor_depth_combo.isEnabled()
    assert w._kinship_search_keys == (('a', 'b', 'c'),)


def test_pause_round_trips_in_project_and_requires_an_active_start_for_calculation(window, monkeypatch):
    w = window
    doc = global_document()
    w._apply_document(doc, None, ['a'])
    w.pause_start_person_checkbox.click()
    assert not w.calculate_button.isEnabled() and not w.mrca_enabled_checkbox.isEnabled()

    def unexpected_worker(_):
        raise AssertionError('No worker should start for a fully paused selection')

    monkeypatch.setattr(w._thread_pool, 'start', unexpected_worker)
    w.calculate_start_rules()

    saved = save_and_reload(w)
    assert saved['start_person_ids'] == ['a']
    assert saved['start_person_rules']['a']['paused'] is True
    assert w.pause_start_person_checkbox.isChecked() and w.pause_start_person_checkbox.isEnabled()
    assert not w.calculate_button.isEnabled()
    w.pause_start_person_checkbox.click()
    assert w.calculate_button.isEnabled()
    w._project_dirty = False


def test_pausing_a_start_temporarily_suspends_an_adopted_path(window, monkeypatch):
    w = window
    w._apply_document(global_document(), None, ['a', 'b', 'c'])
    w.show_kinship_path.setChecked(True)
    w.kinship_all_checkbox.setChecked(True)
    w.kinship_older_button.click()
    w.mrca_adopt_button.click()
    pin = w.mrca_selected_connection
    assert pin is not None
    w.selected_list.setCurrentRow(w.selected_ids.index('c'))
    w.pause_start_person_checkbox.click()
    assert w.mrca_selected_connection == pin
    assert 'pausiert' in w.mrca_adoption_label.text()
    assert w.mrca_mode_combo.isEnabled()
    _, mrca, _ = normal_calculation(w, monkeypatch)
    assert 'c' not in mrca.per_start_people
    save_and_reload(w)
    assert w.mrca_selected_connection == pin
    assert 'pausiert' in w.mrca_adoption_label.text()
    w.selected_list.setCurrentRow(w.selected_ids.index('c'))
    w.pause_start_person_checkbox.click()
    assert w._active_mrca_pin(w._active_start_ids()) == pin
    assert not w.mrca_mode_combo.isEnabled()
    w._project_dirty = False
