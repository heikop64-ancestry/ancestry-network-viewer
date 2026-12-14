from gedcom.model import Family, Person
from genealogy.kinship import KinshipIndex
from test_kinship_navigation import relatives_document
from test_relationship_view import global_document


def layered_document():
    doc = relatives_document()
    for pid in ('LA', 'RA', 'First', 'FirstPartner', 'Ancient',
                'LA2', 'RA2', 'Second', 'SecondPartner'):
        doc.people[pid] = Person(pid, name=pid)
    def family(key, father, mother, children):
        doc.families[key] = Family(key, husband_xref=father,
                                   wife_xref=mother, child_xrefs=children)
    family('left', 'LA', None, ['L2'])
    family('right', 'RA', None, ['R2'])
    family('first', 'First', 'FirstPartner', ['LA', 'RA'])
    family('older', 'Ancient', None, ['First'])
    family('left2', 'LA2', None, ['LA'])
    family('right2', 'RA2', None, ['RA'])
    family('second', 'Second', 'SecondPartner', ['LA2', 'RA2'])
    return doc


def test_each_new_layer_excludes_connections_already_present_below():
    index = KinshipIndex(layered_document())
    starts = ('a', 'b')
    assert index.generation_connection_groups(starts, 0) == (('P1', 'P2'), ('Q1', 'Q2'))
    assert index.generation_connection_groups(starts, 1) == (('First', 'FirstPartner'),)
    assert index.generation_connection_groups(starts, 2) == (('Second', 'SecondPartner'),)
    # This layer's raw candidates only lead back to P1/P2. Retain the last
    # genuinely new result instead of resurrecting the original connection.
    assert index.generation_connection_groups(starts, 3) == (('Second', 'SecondPartner'),)


def test_direct_jumps_backwards_and_reversed_pairs_give_the_same_results():
    doc = layered_document()
    sequential = KinshipIndex(doc)
    expected = [sequential.generation_connection_groups(('a', 'b'), level) for level in range(4)]
    direct = KinshipIndex(doc)
    assert direct.generation_connection_groups(('b', 'a'), 3) == expected[3]
    for level in reversed(range(4)):
        assert direct.generation_connection_groups(('a', 'b'), level) == expected[level]
    groups = list(direct.generation_connection_paths('b', 'a', 2))
    assert groups[0][1] == ('Second', 'SecondPartner')
    assert groups[0][0][0] == 'b' and groups[0][2][-1] == 'a'


def test_parent_only_extensions_keep_all_previous_equivalent_paths():
    index = KinshipIndex(relatives_document())
    initial = index.generation_connection_groups(('a', 'b'), 0)
    for level in (3, 1, 2):
        assert index.generation_connection_groups(('a', 'b'), level) == initial


def test_all_start_history_is_separate_from_pairwise_history():
    index = KinshipIndex(global_document())
    assert index.generation_connection_groups(('a', 'b'), 0) == (('G',),)
    assert index.generation_connection_groups(('a', 'b', 'c'), 0) == (('X', 'Y'),)
    assert index.generation_connection_groups(('c', 'b', 'a'), 1) == (('X', 'Y'),)
    # A missing raw level remains explicit; no invented connection fills it.
    assert index.generation_connection_groups(('a', 'c'), 2) == ()


def test_catalogue_contains_only_unique_connections_with_stable_letters_and_numbers():
    index = KinshipIndex(layered_document())
    catalog = index.connection_catalog(('a', 'b'))
    assert [entry.label for entry in catalog] == ['MRCA-A', 'MRCA-B', 'MRCA−1', 'MRCA−2']
    assert [entry.number for entry in catalog] == [1, 2, 3, 4]
    assert [entry.ancestors for entry in catalog] == [
        ('P1', 'P2'), ('Q1', 'Q2'), ('First', 'FirstPartner'), ('Second', 'SecondPartner')]
    assert index.connection_catalog(('b', 'a')) == catalog
    assert index.maximum_generation_offset('a', 'b') == 3
