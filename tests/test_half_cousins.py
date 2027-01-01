import pytest

from gedcom.model import GedcomDocument
from genealogy.kinship import KinshipIndex, _term
from genealogy.relative_search import search_relationship_paths
from i18n import set_language
from test_relative_search import family


@pytest.mark.parametrize(('up', 'down', 'sex', 'expected'), [
    (5, 4, 'F', 'Halbtante 4. Grades'),
    (4, 5, 'F', 'Halbnichte 4. Grades'),
    (6, 4, 'M', 'Halbgroßonkel 4. Grades'),
    (4, 6, 'U', 'Halbgroßneffe/Halbgroßnichte 4. Grades'),
])
def test_german_half_cousin_terms_follow_the_viewing_direction(up, down, sex, expected):
    set_language('de')
    assert _term(up, down, sex, half_cousin=True) == expected


@pytest.mark.parametrize(('second_parent', 'expected'), [
    (None, 'Cousine 1. Grades'),
    ('different', 'Halb-Cousine 1. Grades'),
    ('other', 'Cousine 1. Grades'),
])
def test_cousin_label_requires_two_documented_parents_per_branch(second_parent, expected):
    set_language('de')
    doc = GedcomDocument()
    family(doc, 'first-branch', 'other', 'shared', ['left'])
    family(doc, 'second-branch', second_parent, 'shared', ['right'])
    family(doc, 'first-cousin', 'left', None, ['a'])
    family(doc, 'second-cousin', 'right', None, ['b'])
    doc.people['b'].sex = 'F'
    index = KinshipIndex(doc)
    assert index.describe_connection('a', 'b', 'F', 'shared') == expected

    hit, = search_relationship_paths(doc, 'a', [(1, 2, 2)], ('F',))
    assert hit.half_cousin == (second_parent == 'different')
    assert index.describe_path_connection('a', 'b', 'F', hit.connection) == expected
