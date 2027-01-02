from collections import Counter
from copy import deepcopy

from genealogy.kinship import KinshipConnection, select_connection_catalog
from test_all_relationship_paths import many_groups_document
from test_relationship_view import global_document, window


def matrix_catalog():
    entries = []
    for level, groups in ((0, ('A', 'A', 'A', 'B', 'B')),
                          (3, ('C', 'C', 'D', 'D', 'E', 'E'))):
        for position, group in enumerate(groups):
            paths = tuple((start, f'{start}{position}', group) for start in ('a', 'b', 'c'))
            entries.append(KinshipConnection(level, position, len(groups), len(entries) + 1,
                (group,), ('a', 'b', 'c'), paths))
    return tuple(entries)


def test_matrix_limit_applies_per_level_and_prefers_distinct_ancestor_groups():
    source = matrix_catalog()
    limited = select_connection_catalog(source, complete=True, maximum_per_level=2)
    assert Counter(entry.offset for entry in limited) == {0: 2, 3: 2}
    assert [entry.ancestors for entry in limited] == [('A',), ('B',), ('C',), ('D',)]
    assert [entry.number for entry in limited] == [1, 2, 3, 4]
    assert [entry.position for entry in limited] == [0, 1, 0, 1]
    assert all(entry.count_at_level == 2 for entry in limited)
    assert [entry.label for entry in limited] == ['MRCA-A', 'MRCA-B', 'MRCA−3A', 'MRCA−3B']
    assert all(entry.paths in [original.paths for original in source] for entry in limited)
    assert select_connection_catalog(source, complete=True, maximum_per_level=None) == source


def test_extra_slots_allow_variants_after_different_groups():
    limited = select_connection_catalog(matrix_catalog(), complete=True, maximum_per_level=3)
    assert [entry.ancestors for entry in limited if entry.offset == 0] == [('A',), ('A',), ('B',)]
    assert [entry.ancestors for entry in limited if entry.offset == 3] == [('C',), ('D',), ('E',)]


def test_limit_also_applies_after_reduced_view_filters():
    from genealogy.kinship import KinshipIndex
    source = KinshipIndex(many_groups_document()).connection_catalog(('a', 'b'))
    limited = select_connection_catalog(source, paths_per_degree=None, maximum_per_level=2)
    assert len(limited) == 2 and len({entry.ancestors for entry in limited}) == 2
    assert len(select_connection_catalog(source, paths_per_degree=None)) == 4


def test_ui_limit_only_enabled_for_global_view_and_changes_navigation_and_counts(window):
    w = window
    doc = global_document()
    w._apply_document(doc, None, ['a', 'b', 'c'])
    before = deepcopy(w.start_rules), list(w.selected_ids), deepcopy(doc)
    assert w.kinship_level_limit_combo.currentData() == 10
    assert not w.kinship_level_limit_combo.isEnabled()
    w.show_kinship_path.setChecked(True)
    w.kinship_matrix_checkbox.setChecked(True)
    assert not w.kinship_level_limit_combo.isEnabled()
    w.kinship_all_checkbox.setChecked(True)
    assert w.kinship_level_limit_combo.isEnabled()
    assert w.kinship_connection_counter.text() == 'Verbindung 0 von 2'
    w.kinship_level_limit_combo.setCurrentIndex(w.kinship_level_limit_combo.findData(1))
    w.kinship_older_button.click()
    assert w.kinship_connection_counter.text() == 'Verbindung 1 von 1'
    assert not w.kinship_older_button.isEnabled()
    assert len(w._kinship_catalog_cache[('a', 'b', 'c')]) == 2
    w.kinship_equivalent_checkbox.setChecked(True)
    assert w.start_person_info.toPlainText().count('Gemeinsames Vorfahrenpaar\nVerwandtschaft') == 1
    w.kinship_compare_combo.setCurrentIndex(w.kinship_compare_combo.findData('b'))
    entries = w._selected_kinship_connections(('a', 'b', 'c'))
    assert len(entries) == 1 and entries[0].starts == ('a', 'b', 'c')
    assert 'Weg zur Startperson c:' not in w.start_person_info.toPlainText()
    w.kinship_level_limit_combo.setCurrentIndex(w.kinship_level_limit_combo.findData(None))
    w.kinship_older_button.click()
    assert len(w._selected_kinship_connections(('a', 'b', 'c'))) == 2
    w.kinship_level_limit_combo.setCurrentIndex(w.kinship_level_limit_combo.findData(1))
    w.kinship_all_checkbox.setChecked(False)
    assert not w.kinship_level_limit_combo.isEnabled()
    assert len(w._kinship_view_catalog(('a', 'b'))) == 2  # Global limit does not affect a pair.
    w.kinship_all_checkbox.setChecked(True)
    assert w.kinship_level_limit_combo.currentData() == 1
    assert len(w._selected_kinship_connections(('a', 'b', 'c'))) == 1
    assert (w.start_rules, w.selected_ids, doc) == before
    w._set_language('en', persist=False)
    assert w.kinship_level_limit_caption.text() == 'Max. connections per MRCA depth:'
    assert w.kinship_level_limit_combo.toolTip().startswith('Limits the available connections')
    assert w.kinship_level_limit_combo.itemText(w.kinship_level_limit_combo.findData(None)) == 'All'
    w.show_kinship_path.setChecked(False)
    assert not w.kinship_level_limit_combo.isEnabled()


def test_help_explains_level_limit_and_matrix_in_both_languages():
    from help_content import EASY, COMPLEX
    from help_content_en import EASY_EN, COMPLEX_EN
    for document in (EASY, COMPLEX):
        plain = ' '.join(document.split())
        assert 'Max. Verbindungen pro MRCA-Tiefe' in plain
        assert '10' in plain and 'MRCA−3' in plain
    for document in (EASY_EN, COMPLEX_EN):
        plain = ' '.join(document.split())
        assert 'Max. connections per MRCA depth' in plain
        assert '10' in plain and 'MRCA−3' in plain
