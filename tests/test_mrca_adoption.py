"""An adopted relationship must survive the normal rule and layout pipeline."""
from copy import deepcopy
from dataclasses import replace
import json
from types import SimpleNamespace

import pytest

from gedcom.model import Family, GedcomDocument, Person
from genealogy.analysis_graph import build_analysis_layout, build_connection_layout
from genealogy.kinship import KinshipIndex
from genealogy.layout_adapter import build_layout_input
from genealogy.layout_model import LayoutOptions
from genealogy.mrca import (MRCAPathSelection, MRCASettings, calculate_mrca_for_starts,
                            calculate_mrca_from_traversals)
from genealogy.relationships import biological_ancestors
from main import CalculationWorker
from test_all_relationship_paths import alternate_document
from test_relationship_view import global_document, window
from test_kinship_navigation import relatives_document
from test_relationship_path_graph import graph_url, open_with_watchdog
from test_ancestry_analysis import collapsed_document
from test_ancestry_tabs import activate, wait_until


def signature(layout):
    return ({node.xref for node in layout.nodes},
            {(edge.source_xref, edge.target_xref, edge.family_xref, edge.relationship_type)
             for edge in layout.edges})


def normal_calculation(w, monkeypatch):
    results = []
    errors = []
    monkeypatch.setattr(w._thread_pool, 'start', lambda worker: worker.run())
    monkeypatch.setattr(w, '_display_calculation_results', lambda *args: results.append(args))
    monkeypatch.setattr(w, '_calculation_failed', lambda *args: errors.append(args))
    w.calculate_button.click()
    assert not errors, errors
    assert len(results) == 1
    calculation, siblings, side_lines, mrca, spouses, report = results[0]
    layout = build_layout_input(w.doc, calculation, siblings=siblings, side_lines=side_lines,
                                mrca=mrca, spouses=spouses, options=w.layout_options)
    return layout, mrca, report


def test_adopt_selected_marriage_loop_preserves_both_partnerships_and_undo(window, monkeypatch):
    doc = collapsed_document()
    window._apply_document(doc, None, ['s'])
    before = window._capture_network_rule_state()
    panel, ctx = activate(window, 'circles')
    root = ctx['tree'].topLevelItem(0)
    assert not window.mrca_adopt_circle_button.isEnabled()
    root.setExpanded(True)
    wait_until(lambda: bool(panel.circle_cache))
    ctx['tree'].setCurrentItem(root.child(1))
    circle = panel.current_circle()
    assert window.mrca_adopt_circle_button.isEnabled()
    window.mrca_adopt_circle_button.click()
    pin = window.mrca_selected_connection
    assert tuple(window.selected_ids) == circle.pair
    assert pin.paths == circle.paths and pin.ancestors == circle.ancestors
    assert MRCAPathSelection.from_dict(pin.to_dict()) == pin
    actual, _result, _report = normal_calculation(window, monkeypatch)
    expected = build_analysis_layout(doc, circle.paths, LayoutOptions(), 's',
                                     pair=circle.pair, ancestors=circle.ancestors)
    assert signature(actual) == signature(expected)
    window.mrca_clear_adoption_button.click()
    assert window._capture_network_rule_state() == before


@pytest.mark.parametrize('group', [False, True])
def test_model_keeps_exact_concrete_paths_and_parent_pair(group):
    doc = global_document() if group else alternate_document()
    starts = ('a', 'b', 'c') if group else ('a', 'b')
    entry = KinshipIndex(doc).connection_catalog(starts)[-1]
    pin = MRCAPathSelection.from_connection(entry, starts)
    pin = MRCAPathSelection.from_dict(json.loads(json.dumps(pin.to_dict())))
    settings = MRCASettings('youngest', group, maximum_generation=-1, selected_connection=pin)
    result = calculate_mrca_for_starts(doc, starts, settings)
    expected = build_connection_layout(doc, entry, LayoutOptions())
    assert result.people == {node.xref for node in expected.nodes}
    assert {(e.parent_xref, e.child_xref, e.family_xref) for e in result.edges} == {
        (e.source_xref, e.target_xref, e.family_xref) for e in expected.edges
        if e.relationship_type == 'biological_parent_child'}
    assert not {'Older', 'Oldest', 'B', 'C1'} & result.people
    assert result.common_to_all_ancestor_xrefs == set(entry.ancestors)
    for pair in result.pairs.values():
        for connection in pair.connections:
            for start in (pair.first_start_xref, pair.second_start_xref):
                paths = list(result.iter_paths(connection, start))
                stored = entry.paths[entry.starts.index(start)]
                assert [p.person_xrefs for p in paths] == [stored[:-1] + (connection.ancestor_xref,)]
    from_graphs = calculate_mrca_from_traversals(
        {pid: biological_ancestors(doc, [pid]) for pid in starts}, settings)
    assert from_graphs.people == result.people and from_graphs.edges == result.edges


def test_invalid_or_stale_pin_is_rejected_instead_of_searching_another_route():
    doc = alternate_document()
    entry = KinshipIndex(doc).connection_catalog(('a', 'b'))[-1]
    pin = MRCAPathSelection.from_connection(entry, ('a', 'b'))
    settings = MRCASettings(selected_connection=pin)
    with pytest.raises(ValueError):
        calculate_mrca_for_starts(doc, ('a', 'b', 'P'), settings)
    with pytest.raises(ValueError):
        calculate_mrca_for_starts(doc, ('a',), settings)
    del doc.families['D']
    with pytest.raises(ValueError, match='D'):
        calculate_mrca_for_starts(doc, ('a', 'b'), settings)
    with pytest.raises(ValueError):
        MRCAPathSelection(('a', 'b'), ('Older',), (('a', 'P', 'Older'), ('b', 'P', 'Older')))
    for bad in (None, {}, {'starts': [None], 'paths': [[]], 'ancestors': ['x']}):
        with pytest.raises(ValueError):
            MRCAPathSelection.from_dict(bad)


def test_normal_calculate_matches_detail_graph_then_adds_spouses(window, monkeypatch):
    w = window
    doc = alternate_document()
    doc.people['spouse'] = Person('spouse', name='Spouse')
    doc.families['extra'] = Family('extra', husband_xref='a', wife_xref='spouse')
    # A relationship between two existing path people must not create another
    # path or an unrequested partnership in the adopted core.
    doc.families['cross'] = Family('cross', husband_xref='A', wife_xref='C')
    before_doc = deepcopy(doc)
    w._apply_document(doc, None, ['a', 'b'],
        {'a': {'ancestors': 'all', 'descendants': 'all', 'ancestor_depth': 5}},
        {'siblings': {'before_mode': 'all', 'include_own_siblings': True},
         'spouses': {'enabled': True, 'include_own': True},
         'mrca': {'enabled': True, 'mode': 'youngest'}})
    before = w._capture_network_rule_state()
    w.show_kinship_path.setChecked(True)
    w.kinship_matrix_checkbox.setChecked(True)
    w.kinship_older_button.click()
    w.kinship_older_button.click()
    w.kinship_older_button.click()
    entry = w._current_kinship_adoption_candidate()
    assert entry and {'D', 'E'} <= {pid for path in entry.paths for pid in path}
    w.mrca_adopt_button.click()
    pin = w.mrca_selected_connection
    assert pin and pin.depth == 4 and w.mrca_mode == -4
    assert w.mrca_show_connections and w.mrca_enabled
    assert not w.mrca_mode_combo.isEnabled() and not w.mrca_limit_combo.isEnabled()
    assert all(r['ancestors'] == r['descendants'] == 'none' for r in w.start_rules.values())
    assert not w.spouse_settings.enabled and not w.sibling_settings.include_own_siblings
    w.kinship_younger_button.click()
    assert w.mrca_selected_connection == pin
    actual, result, report = normal_calculation(w, monkeypatch)
    expected = build_connection_layout(doc, entry, LayoutOptions())
    assert signature(actual) == signature(expected)
    assert 'Fest übernommene MRCA-Verbindung:' in report and 'D [D]' in report
    w.own_spouses_checkbox.setChecked(True)
    extended, extended_result, _ = normal_calculation(w, monkeypatch)
    assert result.edges == extended_result.edges
    assert {node.xref for node in extended.nodes} == result.people | {'spouse'}
    assert any(edge.family_xref == 'extra' for edge in extended.edges)
    w.mrca_clear_adoption_button.click()
    assert w.mrca_selected_connection is None
    assert w._capture_network_rule_state() == before
    assert w.mrca_mode_combo.isEnabled()
    assert doc == before_doc


def test_all_start_paths_adopt_even_if_comparison_filters_visible_branches(window, monkeypatch):
    w = window
    w._apply_document(global_document(), None, ['a', 'b', 'c'])
    w.show_kinship_path.setChecked(True)
    w.kinship_all_checkbox.setChecked(True)
    w.kinship_compare_combo.setCurrentIndex(w.kinship_compare_combo.findData('b'))
    w.kinship_older_button.click()
    entry = w._current_kinship_adoption_candidate()
    assert len(entry.starts) == 3
    w.mrca_adopt_button.click()
    actual, result, _ = normal_calculation(w, monkeypatch)
    assert result.only_common_to_all
    assert signature(actual) == signature(build_connection_layout(w.doc, entry, LayoutOptions()))
    assert set(w.selected_ids) == {'a', 'b', 'c'}


def test_pair_adoption_restricts_starts_and_undo_restores_original_selection(window):
    w = window
    w._apply_document(global_document(), None, ['a', 'b', 'c'])
    w.show_kinship_path.setChecked(True)
    assert not w.mrca_adopt_button.isEnabled()  # two different displayed pairs
    w.kinship_compare_combo.setCurrentIndex(w.kinship_compare_combo.findData('b'))
    w.kinship_older_button.click()
    assert w.mrca_adopt_button.isEnabled()
    before = w._capture_network_rule_state()
    w.mrca_adopt_button.click()
    assert w.selected_ids == ['a', 'b']
    w.mrca_adopt_button.click()  # adopting again retains the original undo state
    w.mrca_clear_adoption_button.click()
    assert w._capture_network_rule_state() == before


def test_save_load_exact_pin_and_undo_and_reject_changed_source(window):
    w = window
    doc = alternate_document()
    w._apply_document(doc, None, ['a', 'b'])
    before = w._capture_network_rule_state()
    w.show_kinship_path.setChecked(True)
    w.kinship_older_button.click()
    w.mrca_adopt_button.click()
    pin = w.mrca_selected_connection
    saved = {}
    w.project_manager = SimpleNamespace(project_name='Test', manifest={},
                                       update_state=lambda **state: saved.update(state))
    w.save_project(show_message=False, check_daily_backup=False)
    saved = json.loads(json.dumps(saved))
    w._apply_document(doc, None, saved['start_person_ids'],
                      saved['start_person_rules'], saved['global_settings'])
    assert w.mrca_selected_connection == pin
    w.mrca_clear_adoption_button.click()
    assert w._capture_network_rule_state() == before
    changed = deepcopy(doc)
    del changed.families['A']
    w._apply_document(changed, None, saved['start_person_ids'],
                      saved['start_person_rules'], saved['global_settings'])
    assert w.mrca_selected_connection is None
    assert 'passt nicht mehr' in w.mrca_adoption_label.text()


def test_changed_start_set_releases_pin_but_view_changes_do_not(window):
    w = window
    w._apply_document(global_document(), None, ['a', 'b', 'c'])
    w.show_kinship_path.setChecked(True)
    w.kinship_all_checkbox.setChecked(True)
    w.kinship_older_button.click()
    w.mrca_adopt_button.click()
    pin = w.mrca_selected_connection
    w.selected_list.setCurrentRow(1)
    w.show_kinship_path.setChecked(False)
    assert w.mrca_selected_connection == pin
    w.remove_selected_person()
    assert w.mrca_selected_connection is None
    assert 'Startpersonenauswahl wurde geändert' in w.mrca_adoption_label.text()
    assert not w.mrca_clear_adoption_button.isVisible()


def test_batch_requires_explicit_choice_and_graph_click_selects_whole_entry(window, monkeypatch):
    w = window
    w._apply_document(relatives_document(), None, ['a', 'b', 'c'])
    w.show_kinship_path.setChecked(True)
    w.kinship_all_checkbox.setChecked(True)
    w.kinship_equivalent_checkbox.setChecked(True)
    w.kinship_older_button.click()
    assert not w.mrca_adopt_button.isEnabled()
    assert len(w._selected_kinship_connections(w.selected_ids)) == 2
    url = graph_url(w, ('a',))
    entry = w._kinship_graph_links[url.toString().split(':')[1]][1]
    assert open_with_watchdog(w, url)
    assert w.mrca_adopt_button.isEnabled()
    w.mrca_adopt_button.click()
    assert len(w.mrca_selected_connection.paths) == 3
    actual, result, report = normal_calculation(w, monkeypatch)
    assert signature(actual) == signature(build_connection_layout(w.doc, entry, LayoutOptions()))


def test_long_paths_are_exact_even_beyond_numeric_generation_options():
    doc = GedcomDocument()
    for pid in ('a', 'b'):
        child = pid
        for depth in range(17):
            parent = 'Root' if depth == 16 else f'{pid}{depth}'
            doc.people.setdefault(child, Person(child, name=child))
            doc.people.setdefault(parent, Person(parent, name=parent))
            doc.families[child] = Family(child, husband_xref=parent, child_xrefs=[child])
            child = parent
    entry = KinshipIndex(doc).connection_catalog(('a', 'b'))[0]
    pin = MRCAPathSelection.from_connection(entry)
    assert pin.depth == 17 and pin.generation_limit == 'all'
    result = calculate_mrca_for_starts(doc, ('a', 'b'), MRCASettings(selected_connection=pin))
    assert len(result.people) == 35 and len(result.edges) == 34


def test_missing_second_parent_and_malformed_undo_are_safe(window):
    w = window
    doc = alternate_document()
    w._apply_document(doc, None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    w.kinship_older_button.click()
    w.mrca_adopt_button.click()
    pin = w.mrca_selected_connection
    changed = deepcopy(doc)
    del changed.people[pin.ancestors[1]]
    with pytest.raises(ValueError):
        calculate_mrca_for_starts(changed, ('a', 'b'), MRCASettings(selected_connection=pin))
    w._mrca_before_adoption = {'selected_ids': ['a', 'b'], 'siblings': {}}
    w.mrca_clear_adoption_button.click()
    assert w.mrca_selected_connection is None
    assert 'nicht vollständig' in w.mrca_adoption_label.text()


def test_language_and_help_cover_adoption_without_translating_data(window):
    from help_content import EASY, COMPLEX
    from help_content_en import EASY_EN, COMPLEX_EN
    w = window
    doc = alternate_document()
    doc.people['P'].name = 'Gemeinsame Vorfahren'  # GEDCOM value must stay unchanged
    w._apply_document(doc, None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    w.kinship_older_button.click()
    w.mrca_adopt_button.click()
    pin = w.mrca_selected_connection
    w._set_language('en', persist=False)
    assert w.mrca_selected_connection == pin
    assert w.mrca_adopt_button.text() == 'Adopt current connection'
    assert w.mrca_clear_adoption_button.text() == 'Undo adoption'
    assert w.mrca_clear_adoption_button.toolTip().startswith('Releases the fixed connection')
    assert w.mrca_adoption_label.text().startswith('Adopted connection:')
    assert 'Gemeinsame Vorfahren' in w.mrca_adoption_label.text()
    assert w.mrca_adopt_button.toolTip().startswith('Uses exactly the selected MRCA entry')
    for text in (EASY, COMPLEX):
        assert 'Übernahme aus aktueller Beziehung' in text and 'Übernahme aufheben' in text
    for text in (EASY_EN, COMPLEX_EN):
        assert 'Adopt current connection' in text and 'Undo adoption' in text
