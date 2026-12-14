from pathlib import Path
from gedcom import import_gedcom
from genealogy.relationships import biological_ancestors, biological_parent_edges
from genealogy.mrca import MRCASettings, calculate_mrca_for_starts

FIXTURE = Path(__file__).parents[1] / 'examples' / 'demo.ged'

def walk(node):
    yield node
    for child in node.children:
        yield from walk(child)

def test_fictional_demo_imports_all_people_families_and_attachments():
    doc = import_gedcom(FIXTURE)
    assert doc.version == '5.5.1' and doc.charset == 'UTF-8'
    assert len(doc.people) == 13 and len(doc.families) == 5
    assert len(doc.media) == 1 and len(doc.notes) >= 1
    assert not doc.diagnostics

def test_adoptive_relationship_survives_without_becoming_biological():
    doc = import_gedcom(FIXTURE)
    relationship = doc.families['@DF4@'].child_relationships['@D11@']
    assert relationship.father_relationship == relationship.mother_relationship == 'adopted'
    assert not any(edge.child_xref == '@D11@' for edge in biological_parent_edges(doc))

def test_vendor_extension_and_raw_media_record_are_retained():
    doc = import_gedcom(FIXTURE)
    assert any(node.tag == '_DEMO' for record in doc.records for node in walk(record))
    assert any(record.tag == 'OBJE' for record in doc.records)

def test_fictional_cousins_have_only_the_expected_youngest_common_parent_couple():
    doc = import_gedcom(FIXTURE)
    result = calculate_mrca_for_starts(doc, ['@D1@', '@D2@'], MRCASettings('youngest'))
    assert {connection.ancestor_xref for pair in result.pairs.values() for connection in pair.connections} == {'@D7@', '@D8@'}
    graph = biological_ancestors(doc, ['@D1@'])
    assert set(graph.generations) == {'@D1@', '@D3@', '@D4@', '@D7@', '@D8@'}
