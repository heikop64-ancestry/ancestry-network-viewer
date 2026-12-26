from gedcom.model import Family, GedcomDocument, Person
from genealogy.layout_engine import layout_graph
from genealogy.start_connections import calculate_start_connections
from test_mrca_adoption import normal_calculation
from test_relationship_view import window


def connection_document():
    return GedcomDocument(
        people={pid: Person(pid, name=pid) for pid in ('A', 'B', 'C', 'P', 'Q', 'X', 'Y', 'Z')},
        families={
            'bridge': Family('bridge', husband_xref='A', wife_xref='C'),
            'parents': Family('parents', husband_xref='P', wife_xref='Q', child_xrefs=['B', 'C']),
            'off-path': Family('off-path', husband_xref='P', child_xrefs=['X', 'Y']),
            'detour': Family('detour', husband_xref='X', child_xrefs=['Y']),
        },
    )


def test_only_paths_between_two_starts_are_kept():
    doc = connection_document()
    starts = ('A', 'B', 'Z')
    assert not calculate_start_connections(doc, starts).people
    result = calculate_start_connections(doc, starts, partner_bridges=True, maximum_route_points=None)
    assert result.people == {'A', 'B', 'C', 'P', 'Q'}
    assert result.bridge_families == {'bridge', 'parents'}
    assert {(edge.parent_xref, edge.child_xref) for edge in result.edges} == {
        ('P', 'B'), ('P', 'C'), ('Q', 'B'), ('Q', 'C'),
    }


def test_common_children_do_not_replace_the_direct_partnership():
    doc = connection_document()
    doc.families.clear()
    doc.families['household'] = Family('household', husband_xref='A', wife_xref='B', child_xrefs=['X', 'Y', 'Z'])
    for limit in (1, 2, None):
        assert not calculate_start_connections(doc, ('A', 'B'), maximum_route_points=limit).people
        result = calculate_start_connections(doc, ('A', 'B'), partner_bridges=True, maximum_route_points=limit)
        assert result.people == {'A', 'B'} and result.bridge_families == {'household'}
        assert not result.edges
        result = calculate_start_connections(doc, ('A', 'B', 'Z'), maximum_route_points=limit)
        assert result.people == {'A', 'B', 'Z'}
        assert {edge.child_xref for edge in result.edges} == {'Z'}
        assert not result.bridge_families


def test_bridge_option_controls_direct_partnership_in_the_network(window, monkeypatch):
    doc = connection_document()
    doc.families.clear()
    doc.families['household'] = Family('household', husband_xref='A', wife_xref='B', child_xrefs=['X', 'Y'])
    window._apply_document(doc, None, ['A', 'B'])
    window.start_connections_checkbox.setChecked(True)
    window.route_points_combo.setCurrentIndex(window.route_points_combo.findData(None))
    layout, _, _ = normal_calculation(window, monkeypatch)
    assert {node.xref for node in layout.nodes} == {'A', 'B'} and not layout.edges
    window.partner_bridges_checkbox.setChecked(True)
    layout, _, _ = normal_calculation(window, monkeypatch)
    edge, = layout.edges
    assert edge.family_xref == 'household' and edge.relationship_type == 'partnership'


def test_checkboxes_control_the_normal_network_and_partner_availability(window, monkeypatch):
    window._apply_document(connection_document(), None, ['A', 'B', 'Z'])
    connections = window.start_connections_checkbox
    bridges = window.partner_bridges_checkbox
    assert not bridges.isEnabled()
    assert not window.route_points_combo.isEnabled()
    assert window.route_points_combo.currentData() == 1
    connections.setChecked(True)
    assert bridges.isEnabled() and not window.mrca_enabled_checkbox.isChecked()
    bridges.setChecked(True)
    layout, _, _ = normal_calculation(window, monkeypatch)
    assert {node.xref for node in layout.nodes} == {'A', 'B', 'Z'}
    window.route_points_combo.setCurrentIndex(window.route_points_combo.findData(2))
    layout, mrca, report = normal_calculation(window, monkeypatch)
    assert mrca is None
    assert {node.xref for node in layout.nodes} == {'A', 'B', 'C', 'P', 'Q', 'Z'}
    assert any(edge.family_xref == 'bridge' and 'start_connections' in edge.provenance for edge in layout.edges)
    assert 'Partner als Brücke erlauben: an' in report
    assert 'Max. Anzahl Routenpunkte zwischen Personen: 2' in report
    assert layout_graph(layout) is not None
    connections.setChecked(False)
    assert not bridges.isEnabled()
    assert not window.route_points_combo.isEnabled()
    layout, _, _ = normal_calculation(window, monkeypatch)
    assert {node.xref for node in layout.nodes} == {'A', 'B', 'Z'}


def test_limit_filters_edges_even_when_all_their_people_are_visible(window, monkeypatch):
    doc = GedcomDocument(people={pid: Person(pid, name=pid) for pid in ('A', 'B', 'X', 'Y')})
    for parent, child in (('A', 'X'), ('A', 'Y'), ('X', 'B'), ('Y', 'B'), ('X', 'Y')):
        fid = f'{parent}-{child}'
        doc.families[fid] = Family(fid, husband_xref=parent, child_xrefs=[child])
    window._apply_document(doc, None, ['A', 'B'])
    window.start_connections_checkbox.setChecked(True)
    layout, _, _ = normal_calculation(window, monkeypatch)
    assert {edge.family_xref for edge in layout.edges} == {'A-X', 'A-Y', 'X-B', 'Y-B'}
    for points in (2, None):
        window.route_points_combo.setCurrentIndex(window.route_points_combo.findData(points))
        layout, _, _ = normal_calculation(window, monkeypatch)
        assert {edge.family_xref for edge in layout.edges} == set(doc.families)
