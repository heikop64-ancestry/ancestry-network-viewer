import pytest

from gedcom.model import Family, Person
from genealogy.kinship import KinshipIndex, _term
from i18n import set_language
from test_kinship_navigation import relatives_document
from test_relationship_degrees import assert_relation_style
from test_relationship_view import window


@pytest.mark.parametrize(('up', 'down', 'sex', 'expected'), [
    (2, 2, 'M', 'Cousin 1. Grades'),
    (3, 3, 'F', 'Cousine 2. Grades'),
    (3, 2, 'M', 'Onkel 2. Grades'),
    (2, 3, 'M', 'Neffe 2. Grades'),
    (3, 2, 'F', 'Tante 2. Grades'),
    (2, 3, 'F', 'Nichte 2. Grades'),
    (3, 2, 'U', 'Onkel/Tante 2. Grades'),
    (2, 3, 'U', 'Neffe/Nichte 2. Grades'),
    (4, 3, 'M', 'Onkel 3. Grades'),
    (3, 4, 'F', 'Nichte 3. Grades'),
    (4, 2, 'M', 'Großonkel 2. Grades'),
    (2, 4, 'M', 'Großneffe 2. Grades'),
    (4, 2, 'F', 'Großtante 2. Grades'),
    (2, 4, 'F', 'Großnichte 2. Grades'),
    (5, 2, 'M', 'Urgroßonkel 2. Grades'),
    (2, 6, 'F', 'Urur-Großnichte 2. Grades'),
    (2, 7, 'F', '3x ur-Großnichte 2. Grades'),
    (8, 2, 'U', '4x ur-Großonkel/4x ur-Großtante 2. Grades'),
    (4, 2, 'U', 'Großonkel/Großtante 2. Grades'),
    (2, 4, 'U', 'Großneffe/Großnichte 2. Grades'),
    (2, 1, 'M', 'Onkel'),
    (1, 2, 'F', 'Nichte'),
    (3, 1, 'F', 'Großtante'),
    (1, 3, 'M', 'Großneffe'),
    (4, 1, 'M', 'Urgroßonkel'),
    (1, 5, 'F', 'Urur-Großnichte'),
    (3, 0, 'M', 'Urgroßvater'),
    (4, 0, 'F', 'Urur-Großmutter'),
    (5, 0, 'M', '3x ur-Großvater'),
    (0, 6, 'F', '4x ur-Enkelin'),
    (1, 1, 'F', 'Schwester'),
    (1, 0, 'M', 'Vater'),
    (0, 1, 'F', 'Tochter'),
])
def test_german_names_follow_direction_degree_and_generation_gap(up, down, sex, expected):
    set_language('de')
    assert _term(up, down, sex) == expected


@pytest.mark.parametrize(('up', 'down', 'expected'), [
    (3, 2, '1st cousin once removed'),
    (2, 3, '1st cousin once removed'),
    (4, 2, '1st cousin twice removed'),
    (4, 3, '2nd cousin once removed'),
    (2, 1, 'Uncle'),
    (1, 3, 'Great-nephew'),
])
def test_english_terms_keep_their_own_convention(up, down, expected):
    set_language('en')
    try:
        assert _term(up, down, 'M') == expected
    finally:
        set_language('de')


def test_same_generation_cousins_and_their_children_in_both_ui_directions(window):
    doc = relatives_document()
    doc.people['a'].sex = doc.people['b'].sex = 'M'
    doc.people['son'] = Person('son', name='Sohn des Cousins', sex='M')
    doc.families['son'] = Family('son', husband_xref='a', child_xrefs=['son'])
    index = KinshipIndex(doc)
    assert index.describe('b', 'son', 'M') == 'Neffe 2. Grades'
    assert index.describe('son', 'b', 'M') == 'Onkel 2. Grades'
    w = window
    w.kinship_result_view.setCurrentIndex(w.kinship_result_view.findData('text'))
    w._apply_document(doc, None, ['son', 'b'])
    assert_relation_style(w, 'b → Onkel 2. Grades')
    w.show_kinship_path.setChecked(True)
    w.kinship_older_button.click()
    w.kinship_older_button.click()
    assert_relation_style(w, 'Jüngste Verbindung: b → Onkel 2. Grades', grey=True)
    assert_relation_style(w, 'Aktuelle Verbindung: b → Onkel 2. Grades')
    w.selected_list.setCurrentRow(1)
    assert_relation_style(w, 'Aktuelle Verbindung: Sohn des Cousins → Neffe 2. Grades')
    w._set_language('en', persist=False)
    assert '1st cousin once removed' in w.start_person_info.toPlainText()
