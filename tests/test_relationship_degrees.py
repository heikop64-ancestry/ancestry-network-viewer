from gedcom.model import Family, Person
from genealogy.kinship import KinshipIndex
from test_kinship_navigation import relatives_document
from test_relationship_view import global_document, window


def assert_relation_style(window, text, grey=False):
    cursor = window.start_person_info.document().find(text)
    assert not cursor.isNull(), text
    # Inspect the relation itself, rather than its non-underlined caption/name.
    cursor.setPosition(cursor.selectionEnd() - 1)
    style = cursor.charFormat()
    assert style.fontUnderline()
    assert (style.foreground().color().name() == '#808080') == grey


def test_parent_only_extensions_keep_degree_and_trim_repeated_upper_people(window):
    w = window
    w.kinship_result_view.setCurrentIndex(w.kinship_result_view.findData('text'))
    doc = relatives_document()
    doc.people['b'].sex = 'M'
    w._apply_document(doc, None, ['a', 'b'])
    assert_relation_style(w, 'b → Cousin 1. Grades')
    w.show_kinship_path.setChecked(True)
    w.kinship_older_button.click()
    w.kinship_older_button.click()
    reference = 'Jüngste Verbindung: b → Cousin 1. Grades'
    current = 'Aktuelle Verbindung: b → Cousin 1. Grades'
    text = w.start_person_info.toPlainText()
    assert text.index(reference) < text.index(current)
    assert_relation_style(w, reference, grey=True)
    assert_relation_style(w, current)
    assert 'Gemeinsames Vorfahrenpaar:\nQ1\nQ2' in text
    assert 'Grand' not in text
    w.kinship_older_button.click()
    assert w.start_person_info.toPlainText() == text
    assert_relation_style(w, reference, grey=True)
    w._set_language('en', persist=False)
    assert_relation_style(w, 'Nearest connection: b → 1st cousin', grey=True)
    assert_relation_style(w, 'Current connection: b → 1st cousin')
    w.kinship_younger_button.click()
    assert 'Nearest connection:' not in w.start_person_info.toPlainText()
    assert_relation_style(w, 'b → 1st cousin')


def test_equivalent_ancestors_receive_their_own_degrees(window):
    doc = relatives_document()
    doc.people['b'].sex = 'M'
    for pid in ('Unequal', 'Intermediate'):
        doc.people[pid] = Person(pid, name=pid)
    doc.families['short'] = Family('short', husband_xref='Unequal', child_xrefs=['L2'])
    doc.families['long'] = Family('long', husband_xref='Intermediate', child_xrefs=['R2'])
    doc.families['upper'] = Family('upper', husband_xref='Unequal', child_xrefs=['Intermediate'])
    index = KinshipIndex(doc)
    assert index.generation_ancestors('a', 'b', 1) == ('Grand', 'Unequal')
    assert index.describe_connection('a', 'b', 'M', 'Grand') == 'Cousin 1. Grades'
    assert index.describe_connection('a', 'b', 'M', 'Unequal') == 'Neffe 2. Grades'
    w = window
    w.kinship_result_view.setCurrentIndex(w.kinship_result_view.findData('text'))
    w._apply_document(doc, None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    w.kinship_older_button.click()
    w.kinship_older_button.click()
    w.kinship_older_button.click()
    w.kinship_equivalent_checkbox.setChecked(True)
    second = 'Aktuelle Verbindung: b → Neffe 2. Grades'
    text = w.start_person_info.toPlainText()
    assert 'Gemeinsames Vorfahrenpaar:\nP1\nP2' not in text
    assert 'Grand' not in text
    assert text.index(second) < text.index('Gemeinsamer Vorfahr:\nUnequal')
    assert_relation_style(w, second)
    assert text.count('Jüngste Verbindung: b → Cousin 1. Grades') == 1


def test_all_start_view_keeps_global_group_but_uses_first_pairwise_meeting_for_degree(window):
    w = window
    w.kinship_result_view.setCurrentIndex(w.kinship_result_view.findData('text'))
    doc = global_document()
    doc.people['b'].sex = 'M'
    w._apply_document(doc, None, ['a', 'b', 'c'])
    w.show_kinship_path.setChecked(True)
    w.kinship_compare_combo.setCurrentIndex(w.kinship_compare_combo.findData('b'))
    w.kinship_all_checkbox.setChecked(True)
    w.kinship_matrix_checkbox.setChecked(True)
    w.kinship_older_button.click()
    assert_relation_style(w, 'Jüngste Verbindung: b → Cousin 1. Grades', grey=True)
    assert_relation_style(w, 'Aktuelle Verbindung: b → Cousin 1. Grades')
    before = w.start_person_info.toPlainText()
    assert 'Gemeinsames Vorfahrenpaar:\nX\nY' in before
    w.kinship_older_button.click()
    # B's other branch reaches X/Y through Z rather than G. This is a genuine
    # alternative, with a different pairwise degree inside the global group.
    assert_relation_style(w, 'Aktuelle Verbindung: b → Cousin 2. Grades')
    assert_relation_style(w, 'Jüngste Verbindung: b → Cousin 1. Grades', grey=True)
    assert w.start_person_info.toPlainText() != before
    assert not w.kinship_older_button.isEnabled()
    w.kinship_younger_button.click()
    assert w.start_person_info.toPlainText() == before
    assert 'Older' not in before
    assert w.kinship_compare_combo.isEnabled()


def test_comparison_person_limits_navigation_to_its_actual_connections(window):
    w = window
    w.kinship_result_view.setCurrentIndex(w.kinship_result_view.findData('text'))
    doc = global_document()
    doc.people['c'].sex = 'F'
    w._apply_document(doc, None, ['a', 'b', 'c'])
    w.show_kinship_path.setChecked(True)
    w.kinship_older_button.click()
    w.kinship_older_button.click()
    w.kinship_compare_combo.setCurrentIndex(w.kinship_compare_combo.findData('c'))
    assert w.kinship_connection_counter.text() == 'Verbindung 0 von 1'
    w.kinship_older_button.click()
    assert w.kinship_connection_counter.text() == 'Verbindung 1 von 1'
    assert not w.kinship_older_button.isEnabled()
    assert 'Keine gemeinsamen Vorfahren auf der ausgewählten Ebene.' not in w.start_person_info.toPlainText()
    assert_relation_style(w, 'c → Cousine 2. Grades')
    w.show_kinship_path.setChecked(False)
    assert 'Jüngste Verbindung:' not in w.start_person_info.toPlainText()
    assert_relation_style(w, 'c → Cousine 2. Grades')


def test_parent_only_extensions_through_minus_11_create_no_extra_navigation_entries(window):
    doc = relatives_document()
    doc.people['b'].sex = 'M'
    previous = 'Oldest'
    for level in range(4, 12):
        parent = f'Upper{level}'
        doc.people[parent] = Person(parent, name=parent)
        doc.families[parent] = Family(parent, husband_xref=parent, child_xrefs=[previous])
        previous = parent
    w = window
    w.kinship_result_view.setCurrentIndex(w.kinship_result_view.findData('text'))
    w._apply_document(doc, None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    w.kinship_equivalent_checkbox.setChecked(True)
    w.kinship_older_button.click()
    saved = w.start_person_info.toPlainText()
    assert w._kinship_index.maximum_generation_offset('a', 'b') == 11
    assert w.kinship_connection_counter.text() == 'Ebene 1 von 1'
    assert not w.kinship_older_button.isEnabled()
    for _ in range(11):
        w.kinship_older_button.click()
        assert w.kinship_generation_label.text() == 'MRCA'
        assert w.start_person_info.toPlainText() == saved
        assert_relation_style(w, 'b → Cousin 1. Grades')
        assert 'Grand' not in saved and 'Upper' not in saved and 'Oldest' not in saved
    assert saved.count('Gemeinsames Vorfahrenpaar:') == 2


def test_separate_older_branch_keeps_its_own_degree_and_equivalent_paths_are_deduplicated(window):
    doc = relatives_document()
    doc.people['b'].sex = 'M'
    for pid in ('LA', 'RA', 'Independent', 'IndependentPartner', 'Ancient'):
        doc.people[pid] = Person(pid, name=pid)
    # Equal names must not be mistaken for an earlier common GEDCOM person.
    doc.people['LA'].name = doc.people['RA'].name = 'Repeated name'
    doc.families['LA'] = Family('LA', husband_xref='LA', child_xrefs=['L2'])
    doc.families['RA'] = Family('RA', husband_xref='RA', child_xrefs=['R2'])
    doc.families['independent'] = Family('independent', husband_xref='Independent',
        wife_xref='IndependentPartner', child_xrefs=['LA', 'RA'])
    doc.families['ancient'] = Family('ancient', husband_xref='Ancient',
                                    child_xrefs=['Independent'])
    index = KinshipIndex(doc)
    assert index.describe_connection('a', 'b', 'M', 'Independent') == 'Cousin 2. Grades'
    assert index.describe_connection('a', 'b', 'M', 'Ancient') == 'Cousin 2. Grades'
    assert index.connection_groups(('a', 'b'), ('Grand', 'Top', 'Oldest')) == (('P1', 'P2'),)
    assert index.connection_groups(('a', 'b'), ('Independent', 'Ancient')) == (
        ('Independent', 'IndependentPartner'),)
    for left, ancestors, right in index.connection_paths('a', 'b',
            ('Grand', 'Top', 'Independent', 'Ancient')):
        assert not set(left).intersection(right)
        assert not set(ancestors).intersection((*left, *right))
    w = window
    w.kinship_result_view.setCurrentIndex(w.kinship_result_view.findData('text'))
    w._apply_document(doc, None, ['a', 'b'])
    w.show_kinship_path.setChecked(True)
    w.kinship_equivalent_checkbox.setChecked(True)
    w.kinship_older_button.click()
    w.kinship_older_button.click()
    text = w.start_person_info.toPlainText()
    assert 'Gemeinsames Vorfahrenpaar:\nIndependent\nIndependentPartner' in text
    assert 'Gemeinsames Vorfahrenpaar:\nP1\nP2' not in text
    assert_relation_style(w, 'Aktuelle Verbindung: b → Cousin 2. Grades')
    assert 'Aktuelle Verbindung: b → Cousin 1. Grades' not in text
    assert 'Grand' not in text and 'Ancient' not in text
    w.kinship_older_button.click()
    assert w.start_person_info.toPlainText() == text
    w._set_language('en', persist=False)
    assert_relation_style(w, 'Current connection: b → 2nd cousin')
    assert 'Current connection: b → 1st cousin' not in w.start_person_info.toPlainText()
