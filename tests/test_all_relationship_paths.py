"""Compare path search with an independent, exhaustive small-graph oracle."""
from copy import deepcopy
from itertools import product
from random import Random

import pytest

from gedcom.model import Family, GedcomDocument, Person
from genealogy.ancestor_connections import AncestralPathFinder
from genealogy.kinship import KinshipIndex, select_connection_catalog
from i18n import set_language
from test_relationship_view import window
from test_kinship_navigation import relatives_document


def all_paths(parents, start, ancestor):
    if start == ancestor:
        return [(start,)]
    return [(start,) + tail for parent in parents.get(start, ())
            for tail in all_paths(parents, parent, ancestor)]


def oracle(parents, starts, ancestor):
    return {paths for paths in product(*(all_paths(parents, start, ancestor) for start in starts))
            if not set.intersection(*(set(path[:-1]) for path in paths))}


@pytest.mark.parametrize('count', [2, 3, 4])
def test_complete_search_matches_exhaustive_reference(count):
    # Independent exhaustive enumeration includes unequal paths, ancestors
    # who are also starts, multiple merges and upper-only continuations.
    for seed in range(60):
        random = Random(seed)
        nodes = tuple(f'p{i}' for i in range(9))
        parents = {child: tuple(random.sample(nodes[i + 1:],
                    min(len(nodes) - i - 1, random.randrange(3))))
                   for i, child in enumerate(nodes)}
        starts = nodes[:count]
        finder = AncestralPathFinder(parents, starts)
        for ancestor in nodes:
            found = list(finder.combinations(ancestor))
            assert len(found) == len(set(found)), (seed, starts, ancestor)
            assert set(found) == oracle(parents, starts, ancestor), (seed, starts, ancestor)


def alternate_document():
    """Nearest P/Q hides two genuine older routes through B's other parent C."""
    doc = GedcomDocument()
    def parents(child, father, mother=None):
        for pid in (child, father, mother):
            if pid is not None:
                doc.people.setdefault(pid, Person(pid, name=pid, sex='M'))
        doc.families[child] = Family(child, husband_xref=father,
                                    wife_xref=mother, child_xrefs=[child])
    parents('a', 'A')
    parents('b', 'B', 'C')
    parents('A', 'P', 'Q')
    parents('B', 'P', 'Q')
    parents('P', 'U', 'V')
    parents('C', 'C1', 'D')
    parents('C1', 'U', 'V')
    parents('D', 'E')
    parents('E', 'U', 'V')
    parents('U', 'Older')
    parents('Older', 'Oldest')
    return doc


def test_alternate_branches_survive_and_plain_upper_extensions_do_not():
    doc = alternate_document()
    before = deepcopy(doc)
    index = KinshipIndex(doc)
    assert index.nearest('a', 'b') == ('P', 'Q')
    # Old shortest-path trimming would collapse U back to P.
    assert index.connection_root(('a', 'b'), 'U') == 'P'
    catalog = index.connection_catalog(('a', 'b'))
    assert [entry.ancestors for entry in catalog] == [('P', 'Q'), ('U', 'V'), ('U', 'V')]
    assert [index.describe_path_connection('a', 'b', 'M', entry) for entry in catalog] == [
        'Cousin 1. Grades', 'Cousin 2. Grades', 'Neffe 3. Grades']
    assert [entry.offset for entry in catalog] == [0, 1, 2]
    assert index.path_for_connection('b', catalog[1]) == ('b', 'C', 'C1', 'U')
    assert index.path_for_connection('b', catalog[2]) == ('b', 'C', 'D', 'E', 'U')
    assert index.connection_catalog(('b', 'a')) == catalog
    assert all(set(entry.paths[0][:-1]).isdisjoint(entry.paths[1][:-1]) for entry in catalog)
    assert not any('Older' in entry.ancestors or 'Oldest' in entry.ancestors for entry in catalog)
    assert doc == before


def test_view_renders_stored_paths_and_degrees_in_both_directions(window):
    w = window
    w.kinship_result_view.setCurrentIndex(w.kinship_result_view.findData('text'))
    w._apply_document(alternate_document(), None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    w.kinship_matrix_checkbox.setChecked(True)
    w.kinship_older_button.click()
    assert w.kinship_connection_counter.text() == 'Verbindung 1 von 3'
    w.kinship_older_button.click()
    text = w.start_person_info.toPlainText()
    assert 'Aktuelle Verbindung: b → Cousin 2. Grades' in text
    assert 'C1' in text and 'Oldest' not in text
    w.kinship_older_button.click()
    text = w.start_person_info.toPlainText()
    assert 'Aktuelle Verbindung: b → Neffe 3. Grades' in text
    assert 'E' in text and 'C1' not in text
    w.selected_list.setCurrentRow(1)
    text = w.start_person_info.toPlainText()
    assert 'Aktuelle Verbindung: a → Onkel 3. Grades' in text
    assert 'E' in text and 'C1' not in text
    assert not w.kinship_older_button.isEnabled()
    w._set_language('en', persist=False)
    assert 'Current connection: a → 2nd cousin once removed' in w.start_person_info.toPlainText()
    set_language('de')


def test_reduced_view_chooses_shortest_per_group_and_matrix_keeps_all_variants():
    full = KinshipIndex(alternate_document()).connection_catalog(('a', 'b'))
    reduced = select_connection_catalog(full)
    assert len(full) == 3 and len(reduced) == 2
    assert [entry.ancestors for entry in reduced] == [('P', 'Q'), ('U', 'V')]
    assert reduced[1].paths == full[1].paths
    assert [entry.number for entry in reduced] == [1, 2]
    assert len(select_connection_catalog(full, maximum_degree=1)) == 1
    assert select_connection_catalog(full, complete=True, maximum_degree=1,
                                     paths_per_degree=1) == full


def many_groups_document():
    doc = relatives_document()
    for pair in (('S1', 'S2'), ('T1', 'T2')):
        for pid in pair:
            doc.people[pid] = Person(pid, name=pid)
        doc.families[pair[0]] = Family(pair[0], husband_xref=pair[0],
            wife_xref=pair[1], child_xrefs=['L', 'R'])
    return doc


def test_per_degree_budget_prefers_different_groups_and_relabels_visible_entries():
    full = KinshipIndex(many_groups_document()).connection_catalog(('a', 'b'))
    assert len(full) == 4
    reduced = select_connection_catalog(full)
    assert len(reduced) == 3
    assert len({entry.ancestors for entry in reduced}) == 3
    assert [entry.position for entry in reduced] == [0, 1, 2]
    assert [entry.number for entry in reduced] == [1, 2, 3]
    assert all(entry.count_at_level == 3 for entry in reduced)
    assert len(select_connection_catalog(full, paths_per_degree=1)) == 1
    assert len(select_connection_catalog(full, paths_per_degree=None)) == 4


def test_view_limits_are_display_only_and_matrix_restores_their_previous_values(window):
    w = window
    doc = many_groups_document()
    w._apply_document(doc, None, ['a', 'b'])
    before = deepcopy(w.start_rules), list(w.selected_ids), deepcopy(doc)
    assert not w.kinship_matrix_checkbox.isEnabled()
    assert not w.kinship_degree_combo.isEnabled()
    w.show_kinship_path.setChecked(True)
    assert not w.kinship_matrix_checkbox.isChecked()
    assert w.kinship_degree_combo.currentData() is None
    assert w.kinship_paths_combo.currentData() == 3
    assert w.kinship_connection_counter.text() == 'Verbindung 0 von 3'
    w.kinship_paths_combo.setCurrentIndex(w.kinship_paths_combo.findData(1))
    assert w.kinship_connection_counter.text() == 'Verbindung 0 von 1'
    w.kinship_matrix_checkbox.setChecked(True)
    assert w.kinship_connection_counter.text() == 'Verbindung 0 von 4'
    assert not w.kinship_paths_combo.isEnabled() and not w.kinship_degree_combo.isEnabled()
    w.kinship_matrix_checkbox.setChecked(False)
    assert w.kinship_paths_combo.currentData() == 1
    assert w.kinship_connection_counter.text() == 'Verbindung 0 von 1'
    assert (w.start_rules, w.selected_ids, doc) == before
    w._set_language('en', persist=False)
    assert w.kinship_matrix_checkbox.text() == 'Complete connection matrix'
    assert w.kinship_degree_caption.text() == 'Max. kinship degree:'
    assert w.kinship_paths_caption.text() == 'Max. paths per degree:'
    assert w.kinship_paths_combo.toolTip().startswith('Limits the number')


def test_degree_limit_distinguishes_hidden_connections_from_no_relationship(window):
    doc = alternate_document()
    del doc.families['B']  # Remove the nearer P/Q connection; U/V remains.
    w = window
    w._apply_document(doc, None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    w.kinship_degree_combo.setCurrentIndex(w.kinship_degree_combo.findData(1))
    assert w.kinship_connection_counter.text() == 'Keine Verbindung innerhalb der Ansichtsgrenzen'
    assert 'Keine Verbindung innerhalb der Ansichtsgrenzen' in w.start_person_info.toPlainText()
    assert not w.kinship_older_button.isEnabled()
    w.kinship_matrix_checkbox.setChecked(True)
    w.kinship_older_button.click()
    assert w._selected_kinship_connections(('a', 'b'))


def test_reduced_and_complete_views_are_explained_in_both_languages_and_help_modes():
    from help_content import EASY, COMPLEX
    from help_content_en import EASY_EN, COMPLEX_EN
    for text in (EASY, COMPLEX):
        text = ' '.join(text.split())
        assert all(term in text for term in ('Vollständige Verbindungsmatrix',
            'Max. Grad-Tiefe', 'Max. Pfade pro Grad', 'Abbrechen'))
    for text in (EASY_EN, COMPLEX_EN):
        text = ' '.join(text.split())
        assert all(term in text for term in ('Complete connection matrix',
            'Max. kinship degree', 'Max. paths per degree', 'Cancel'))
    assert 'Es werden dafür keine vollständigen' not in COMPLEX
    assert 'Complete path combinations are not enumerated' not in COMPLEX_EN
