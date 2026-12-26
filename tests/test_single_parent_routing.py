import pytest

from genealogy.layout_engine_family_grid import (
    _merge_parent_paths, _route_family_without_partner, _route_single_parent_child,
    _valid_family_path,
)
from genealogy.layout_model import LayoutOptions, LayoutPoint, LayoutRect
from genealogy.layout_model import LayoutInput, LayoutNode, LayoutEdge
from genealogy.layout_engine import layout_graph
from genealogy.route_rendering import visible_route_segments, visible_connection_points


@pytest.mark.parametrize("fast", [False, True])
def test_reported_dreyer_route_needs_only_one_horizontal_offset(fast):
    rects = {
        "father": LayoutRect(1729.5, 935.97, 129, 52),
        "child": LayoutRect(1698, 1142.48, 318, 36),
    }
    options = LayoutOptions()
    owner = ("single", "F641")
    path, hub = _route_single_parent_child(
        "father", "child", LayoutPoint(1836, 1061.22),
        rects, (), options, owner, fast)
    assert len(path) == 4
    assert path[0] == LayoutPoint(1794, 987.97)
    assert path[-1] == LayoutPoint(1857, 1142.48)
    assert hub == LayoutPoint(1794, 1061.22)
    assert _valid_family_path(path, rects, set(rects),
                              options.vertical_object_clearance, (),
                              options.parallel_line_spacing, owner)


def test_simplifying_a_route_still_avoids_boxes_and_reserved_verticals():
    rects = {
        "father": LayoutRect(100, 0, 100, 52),
        "child": LayoutRect(170, 400, 160, 36),
        "obstacle": LayoutRect(180, 170, 100, 52),
    }
    reserved = (("other", LayoutPoint(150, 100), LayoutPoint(150, 300)),)
    options = LayoutOptions()
    owner = ("single", "F")
    path, hub = _route_single_parent_child(
        "father", "child", LayoutPoint(200, 125),
        rects, reserved, options, owner)
    assert path
    assert _valid_family_path(path, rects, {"father", "child"},
                              options.vertical_object_clearance, reserved,
                              options.parallel_line_spacing, owner)
    assert path[0].x == hub.x
    assert path[0].y <= hub.y <= path[1].y


@pytest.mark.parametrize('fast', [False, True])
def test_family_without_partner_edge_moves_hub_off_foreign_family_line(fast):
    rects = {
        'mother': LayoutRect(0, 0, 100, 52),
        'father': LayoutRect(400, 0, 100, 52),
        'child': LayoutRect(200, 300, 100, 52),
    }
    reserved = (('foreign', LayoutPoint(100, 176.5), LayoutPoint(400, 176.5)),)
    options = LayoutOptions(parallel_line_spacing=24.0)
    preferred = LayoutPoint(250, 176.2)
    hub, parents, children = _route_family_without_partner(
        ('mother', 'father'), ('child',), preferred, rects, reserved, options, 'family', fast,
    )
    assert hub != preferred
    assert all(path[-1] == hub for path in parents.values())
    assert children['child'][0] == hub
    for xref, path in (*parents.items(), *children.items()):
        assert _valid_family_path(path, rects, {xref}, options.vertical_object_clearance,
                                  reserved, options.parallel_line_spacing, 'family')


def test_two_parents_without_partner_edge_have_one_shared_family_junction():
    nodes = tuple(LayoutNode(xref, xref) for xref in ('mother', 'father', 'child'))
    edges = tuple(LayoutEdge(parent, parent, 'child', 'biological_parent_child', '@F1@')
                  for parent in ('mother', 'father'))
    geometry = layout_graph(LayoutInput(nodes, edges))
    junction, = geometry.family_junctions
    assert junction.family_xref == '@F1@'
    assert junction.parent_xrefs == ('father', 'mother')
    assert junction.child_xrefs == ('child',)
    first, second = (route.points for route in geometry.routes)
    assert first[first.index(junction.point):] == second[second.index(junction.point):]


def test_parent_paths_that_meet_early_do_not_form_a_loop():
    hub = LayoutPoint(200, 200)
    first = (LayoutPoint(0, 0), LayoutPoint(0, 100), LayoutPoint(200, 100), hub)
    second = (LayoutPoint(100, 0), LayoutPoint(100, 150), LayoutPoint(200, 150), hub)
    junction, first_arm, second_arm, trunk = _merge_parent_paths(first, second)
    assert junction == LayoutPoint(100, 100)
    assert first_arm == first[:2] + (junction,)
    assert second_arm == (second[0], junction)
    assert trunk == first[2:]


@pytest.mark.parametrize("engine", ["family_grid", "family_grid_fast"])
def test_unbranched_family_hub_lies_on_the_completed_route(engine):
    layout = LayoutInput(
        (LayoutNode("father", "Heinrich Dreyer\n1928"),
         LayoutNode("child", "Friedrich Wilhelm Dreier gnt. Frielinghaus")),
        (LayoutEdge("parent", "father", "child", "biological_parent_child", "F", "father"),),
        LayoutOptions(engine=engine))
    result = layout_graph(layout)
    rects = dict(result.node_rects)
    path = result.routes[0].points
    assert len(path) <= 4
    assert path[0].y == pytest.approx(rects["father"].y + rects["father"].height)
    assert path[-1].y == pytest.approx(rects["child"].y)
    hub = result.family_junctions[0].point
    assert any(first.x == second.x == hub.x and first.y <= hub.y <= second.y
               for first, second in zip(path, path[1:]))
    segments = visible_route_segments(layout, result)
    assert segments
    assert all(ids == ("parent",) for _color, _dash, _a, _b, ids in segments)


@pytest.mark.parametrize('fast', [False, True])
def test_second_family_uses_a_free_child_inlet_without_searching_an_occupied_one(monkeypatch, fast):
    from genealogy import layout_engine_family_grid as grid
    rects = {'mother': LayoutRect(0, 0, 100, 52),
             'child': LayoutRect(200, 200, 200, 52)}
    father_owner = ('single', ('F_father', ('father',)))
    mother_owner = ('single', ('F_mother', ('mother',)))
    reserved = ((father_owner, LayoutPoint(300, 180), LayoutPoint(300, 200)),)
    original = grid._family_route_down
    attempts = []
    def checked_route(start, end, *args, **kwargs):
        attempts.append(end)
        assert end != LayoutPoint(300, 200), 'The occupied centre is not a routable inlet'
        return original(start, end, *args, **kwargs)
    monkeypatch.setattr(grid, '_family_route_down', checked_route)
    options = LayoutOptions()
    path, hub = grid._route_single_parent_child(
        'mother', 'child', LayoutPoint(150, 100), rects, reserved,
        options, mother_owner, fast)
    assert path and len(attempts) == 1
    assert path[-1].y == rects['child'].y
    assert abs(path[-1].x - 300) >= options.parallel_line_spacing
    assert _valid_family_path(path, rects, {'mother', 'child'},
                              options.vertical_object_clearance, reserved,
                              options.parallel_line_spacing, mother_owner)
    assert hub.x == path[0].x


@pytest.mark.parametrize('engine', ['family_grid', 'family_grid_fast'])
@pytest.mark.parametrize('children', [1, 2])
def test_parents_in_separate_fam_records_keep_distinct_inlets_and_visible_dots(monkeypatch, engine, children):
    from genealogy import layout_engine_family_grid as grid
    original = grid.layout_graph_family_grid
    def no_pointless_replacement(layout, **kwargs):
        assert kwargs.get('_placement_pass', 0) == 0, 'Free inlets require no replacement'
        return original(layout, **kwargs)
    monkeypatch.setattr(grid, 'layout_graph_family_grid', no_pointless_replacement)
    nodes = (LayoutNode('father', 'Father'), LayoutNode('mother', 'Mother'),
             *(LayoutNode(f'c{i}', f'Child {i}', generations=(('c0', 0),)) for i in range(children)))
    edges = tuple(
        LayoutEdge(f'{parent}-c{i}', parent, f'c{i}', 'biological_parent_child',
                   f'F_{parent}', parent)
        for parent in ('father', 'mother') for i in range(children))
    layout = LayoutInput(nodes, edges, LayoutOptions(engine=engine))
    geometry = layout_graph(layout)
    routes = {route.edge_id: route.points for route in geometry.routes}
    rects = dict(geometry.node_rects)
    dots = visible_connection_points(layout, geometry)
    assert len(geometry.family_junctions) == 2
    assert {route.edge_id for route in geometry.routes} == {edge.edge_id for edge in edges}
    for i in range(children):
        first, second = routes[f'father-c{i}'], routes[f'mother-c{i}']
        target = rects[f'c{i}']
        assert first[-1].y == pytest.approx(target.y)
        assert second[-1].y == pytest.approx(target.y)
        assert abs(first[-1].x - second[-1].x) >= layout.options.parallel_line_spacing - 0.1
        for path in (first, second):
            assert target.x <= path[-1].x <= target.x + target.width
            assert any(abs(p.x - path[-1].x) < .02 and abs(p.y - path[-1].y) < .02 for p in dots)
            assert all(b.y >= a.y - .05 for a, b in zip(path, path[1:]))
            assert all(abs(a.x - b.x) < .02 or abs(a.y - b.y) < .02 for a, b in zip(path, path[1:]))
