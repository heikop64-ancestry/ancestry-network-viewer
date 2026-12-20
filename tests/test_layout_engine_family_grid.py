import json
import re
from dataclasses import replace

import pytest

from genealogy import layout_engine_family_grid as family_grid
from genealogy.layout_engine import layout_graph
from genealogy.layout_model import (LayoutEdge, LayoutInput, LayoutNode,
                                    LayoutOptions, LayoutPoint, LayoutRect)
from genealogy.route_rendering import visible_connection_points, visible_route_segments
from genealogy.routing_index import IndexedBoxes, IndexedLines


def _family_layout(**options):
    nodes = (
        LayoutNode("@P1@", "Parent One", generations=(("@C1@", -1),)),
        LayoutNode("@P2@", "Parent Two", generations=(("@C1@", -1),)),
        LayoutNode("@C1@", "Child One", True, (("@C1@", 0),)),
        LayoutNode("@C2@", "Child Two"),
    )
    edges = (
        LayoutEdge("partner", "@P1@", "@P2@", "partnership", "@F@"),
        LayoutEdge("p1-c1", "@P1@", "@C1@", "biological_parent_child", "@F@", "father"),
        LayoutEdge("p2-c1", "@P2@", "@C1@", "biological_parent_child", "@F@", "mother"),
        LayoutEdge("p1-c2", "@P1@", "@C2@", "biological_parent_child", "@F@", "father"),
        LayoutEdge("p2-c2", "@P2@", "@C2@", "biological_parent_child", "@F@", "mother"),
    )
    return LayoutInput(nodes, edges, LayoutOptions(engine="family_grid", **options))


def test_family_grid_uses_one_shared_couple_hub_and_one_child_bus():
    layout = _family_layout()
    result = layout_graph(layout)
    rects = dict(result.node_rects)
    segments = visible_route_segments(layout, result)

    # Same parent pair and FAM record creates one shared family junction,
    # while the original four parent-child edge identities remain available.
    assert len(result.family_junctions) == 1
    assert {route.edge_id for route in result.routes} == {edge.edge_id for edge in layout.edges}
    assert {edge_id for segment in segments if segment[0] == "#7b5aa6"
            for edge_id in segment[4]} == {"partner"}
    assert segments == result.visible_segments

    # The couple's sole hub lies on its partner line; each child route begins
    # at that hub and enters through the upper box border.
    hub = result.family_junctions[0].point
    edge_by_id = {edge.edge_id: edge for edge in layout.edges}
    for child in ("@C1@", "@C2@"):
        matching = [route for route in result.routes
                    if edge_by_id[route.edge_id].target_xref == child
                    and edge_by_id[route.edge_id].relationship_type == "biological_parent_child"]
        assert matching and all(route.points[0] == hub for route in matching)
        assert any(
            abs(point.y - rects[child].y) < 0.1
            and rects[child].x <= point.x <= rects[child].x + rects[child].width
            for point in visible_connection_points(layout, result, segments)
        )
        for parent in ("@P1@", "@P2@"):
            assert rects[child].y > rects[parent].y + rects[parent].height
        assert all(
            next(point for point in route.points if point == hub) == hub
            and all(second.y >= first.y - 0.1
                    for first, second in zip(route.points, route.points[1:]))
            for route in matching
        )
    assert hub in visible_connection_points(layout, result, segments)

    # Parent boxes share one cohort, children are strictly below, with no
    # overlapping person boxes.
    assert rects["@P1@"].y == rects["@P2@"].y
    assert rects["@C1@"].y > rects["@P1@"].y + rects["@P1@"].height
    for i, first in enumerate(rects.values()):
        for second in list(rects.values())[i + 1:]:
            assert not (
                max(first.x, second.x) < min(first.x + first.width,
                                             second.x + second.width)
                and max(first.y, second.y) < min(first.y + first.height,
                                                 second.y + second.height)
            )


def test_family_grid_dashes_unmarried_partner_only_when_enabled():
    layout = _family_layout(dash_unmarried_partnerships=True)
    result = layout_graph(layout)
    partner_segments = [segment for segment in visible_route_segments(layout, result)
                        if segment[0] == "#7b5aa6"]
    assert partner_segments
    assert all(segment[1] for segment in partner_segments)


def test_family_grid_preserves_requested_parallel_clearance_by_expanding_rows():
    layout = _family_layout(parallel_line_spacing=36.0,
                            vertical_object_clearance=20.0,
                            minimum_generation_gap=14.0,
                            maximum_generation_gap=40.0)
    result = layout_graph(layout)
    rects = dict(result.node_rects)
    assert rects["@C1@"].y >= rects["@P1@"].y + rects["@P1@"].height + 40.0
    assert not any("nicht vollständig" in message for message in result.diagnostics)


@pytest.mark.parametrize("engine", ["family_grid", "family_grid_fast"])
def test_indexed_routing_preserves_geometry_and_junctions(engine):
    layout = _family_layout(parallel_line_spacing=28.0, vertical_object_clearance=16.0)
    layout = replace(
        layout,
        nodes=(*layout.nodes, LayoutNode("@C3@", "Grandchild"), LayoutNode("@C4@", "Other Grandchild")),
        edges=(*layout.edges,
               LayoutEdge("c1-c3", "@C1@", "@C3@", "biological_parent_child", "@F2@", "father"),
               LayoutEdge("c2-c4", "@C2@", "@C4@", "biological_parent_child", "@F3@", "mother")),
        options=replace(layout.options, engine=engine),
    )
    ordinary = layout_graph(layout)
    indexed = replace(layout, options=replace(layout.options, indexed_routing=True))
    result = layout_graph(indexed)
    assert replace(result, diagnostics=()) == replace(ordinary, diagnostics=())
    assert tuple(re.sub(r"\d+\.\d+ s", "TIME", message) for message in result.diagnostics) == tuple(
        re.sub(r"\d+\.\d+ s", "TIME", message) for message in ordinary.diagnostics
    )


def test_spatial_lookup_preserves_clearance_near_cell_boundary_and_on_long_tracks():
    # The route lies just outside the box and track cells, inside their clearances.
    points = (LayoutPoint(-129, 128), LayoutPoint(-129, 400))
    box = LayoutRect(-127, 150, 40, 40)
    track = ("other", LayoutPoint(-128, -40000), LayoutPoint(-128, 40000))
    for boxes, tracks, expected in (
        ({"person": box}, [], False),
        ({}, [track], False),
        ({"person": replace(box, x=-110)}, [], True),
    ):
        args = (set(), 8.0)
        assert family_grid._valid_family_path(points, boxes, *args, tracks, 8.0, "family") is expected
        indexed_tracks = IndexedLines()
        indexed_tracks.extend(tracks)
        assert family_grid._valid_family_path(
            points, IndexedBoxes(boxes), *args, indexed_tracks, 8.0, "family"
        ) is expected


@pytest.mark.parametrize("indexed", [False, True])
def test_unrelated_bends_cannot_look_like_a_shared_horizontal_rail(indexed):
    p = LayoutPoint
    old_path = (p(100, 20), p(100, 100), p(0, 100))
    child_path = (p(173, 60), p(173, 100), p(103, 100), p(103, 112.3))
    tracks = [("other", first, second) for first, second in zip(old_path, old_path[1:])]
    if indexed:
        tracks = IndexedLines(tracks)
    assert not family_grid._valid_family_path(child_path, {}, (), 12, tracks, 8, "child")
    assert family_grid._valid_family_path(child_path, {}, (), 12, tracks, 8, "other")
    assert family_grid._valid_family_path(child_path, {}, (), 12, tracks, 0, "child")
    rects = {"child": LayoutRect(83, 112.3, 40, 52)}
    route = family_grid._route_to_child(
        child_path[0], "child", rects, {"child"}, LayoutOptions(), tracks, "child")
    assert route and route != child_path
    assert family_grid._valid_family_path(route, {}, (), 12, tracks, 8, "child")
    assert all(family_grid._route_step_is_clear(point, point, tracks, 8, "child")
               for point in route)


@pytest.mark.parametrize("indexed", [False, True])
def test_right_angle_crossing_needs_room_from_the_ends_and_bends(indexed):
    p = LayoutPoint
    tracks = [
        ("other", p(0, 20), p(100, 20)),
        ("remote", p(0, 28), p(12, 28)),  # Adds y=20 to the search grid.
    ]
    if indexed:
        tracks = IndexedLines(tracks)
    split_through_crossing = (p(50, 0), p(50, 20), p(50, 45))
    assert family_grid._valid_family_path(
        split_through_crossing, {}, (), 12, tracks, 8, "child")
    assert not family_grid._valid_family_path(
        (p(50, 0), p(50, 24), p(80, 24)), {}, (), 12, tracks, 8, "child")
    assert not family_grid._valid_family_path(
        (p(98, 0), p(98, 45)), {}, (), 12, tracks, 8, "child")
    assert family_grid._valid_family_path(
        (p(92, 0), p(92, 45)), {}, (), 12, tracks, 8, "child")
    # Force the visibility-grid search. Its internal vertices can lie on
    # the crossing, while only its actual bends and path ends are checked.
    route = family_grid._family_route_any_direction(
        p(50, 0), p(50, 45), {}, (), 12, tracks, 8, "child")
    assert route == (p(50, 0), p(50, 45))


def test_partner_bus_tries_another_lane_if_the_first_has_no_clear_child_exit():
    p = LayoutPoint
    left = LayoutRect(0, 0, 40, 40)
    right = LayoutRect(160, 0, 40, 40)
    rects = {"left": left, "right": right, "child": LayoutRect(80, 170, 40, 52)}
    foreign = [("other", p(-100, 64.3), p(300, 64.3))]
    args = (left, right, p(100, 52.3), rects, {"left", "right"}, 12, foreign, 8, "pair")
    first_path, first_hub = family_grid._lower_partner_bus(*args)
    assert first_path and first_hub.y == pytest.approx(52.3)
    assert family_grid._family_exit_on_partner_line(
        first_hub, first_path, {"left", "right"}, {"child"}, rects, 12, foreign, 8, "pair"
    ) is None
    path, hub = family_grid._lower_partner_bus(*args, children=("child",))
    assert path and hub.y >= 72.3
    assert family_grid._family_exit_on_partner_line(
        hub, path, {"left", "right"}, {"child"}, rects, 12, foreign, 8, "pair"
    ) == hub


@pytest.fixture
def wide_sibling_placement(monkeypatch):
    """Simulate a wide Graphviz placement while keeping the real router."""
    layout = _family_layout()
    run = family_grid.subprocess.run

    def widen(command, **kwargs):
        completed = run(command, **kwargs)
        if command[1:] != ["-Tjson"]:
            return completed
        graph = json.loads(completed.stdout)
        first_child = "P0"  # Sorted layout IDs start with @C1@ and @C2@.
        for item in graph["objects"]:
            if item.get("pos"):
                x, y = map(float, item["pos"].split(","))
                item["pos"] = f"{x if item['name'] == first_child else x + 1200},{y}"
        left, bottom, right, top = map(float, graph["bb"].split(","))
        graph["bb"] = f"{left},{bottom},{right + 1200},{top}"
        graph["edges"] = []  # Provisional splines are just routing hints.
        completed.stdout = json.dumps(graph)
        return completed

    monkeypatch.setattr(family_grid.subprocess, "run", widen)
    return layout


@pytest.mark.parametrize("engine", ["family_grid", "family_grid_fast"])
def test_wide_gap_closes_and_child_routes_attach_to_new_boxes(wide_sibling_placement, engine):
    layout = replace(wide_sibling_placement, options=replace(wide_sibling_placement.options, engine=engine))
    original = family_grid.layout_graph_family_grid(layout, _compact_siblings=False)
    result = layout_graph(layout)
    before, after = dict(original.node_rects), dict(result.node_rects)
    assert before["@C2@"].x - before["@C1@"].x > 1000
    assert 40 - 0.02 <= after["@C2@"].x - after["@C1@"].x - after["@C1@"].width < 150
    assert after["@C1@"].y == before["@C1@"].y
    assert all(after[parent] == before[parent] for parent in ("@P1@", "@P2@"))
    assert {route.edge_id for route in result.routes} == {edge.edge_id for edge in layout.edges}
    assert len(result.family_junctions) == 1
    for route in result.routes:
        if route.edge_id.endswith("-c1"):
            assert route.points[0] == result.family_junctions[0].point
            child, entry = after["@C1@"], route.points[-1]
            assert abs(entry.y - child.y) < 0.02
            assert child.x < entry.x < child.x + child.width
            assert all(b.y >= a.y for a, b in zip(route.points, route.points[1:]))


def test_sibling_gap_with_intervening_person_is_preserved():
    layout = _family_layout()
    original = family_grid.layout_graph_family_grid(layout, _compact_siblings=False)
    rects = dict(original.node_rects)
    left = rects["@C1@"]
    rects["@C2@"] = replace(rects["@C2@"], x=left.x + 1200)
    rects["@OTHER@"] = LayoutRect(left.x + 600, left.y, 100, left.height)
    before = dict(rects)
    hub = LayoutPoint(left.x + 1500, original.family_junctions[0].point.y)
    # Even a box assigned to another rank must block the sweep if its actual
    # rectangle occupies the corridor.
    family_grid._compact_leaf_siblings(
        layout, rects, {"@C1@": 1, "@C2@": 1},
        [("hub", "@F@", ("@P1@", "@P2@"), ("@C1@", "@C2@"))], {"hub": hub}, 40,
    )
    assert rects == before


def test_rejected_compact_placement_uses_original_routes(wide_sibling_placement, monkeypatch):
    layout = wide_sibling_placement
    original = family_grid.layout_graph_family_grid(layout, _compact_siblings=False)
    original_x = dict(original.node_rects)["@C1@"].x
    route = family_grid._route_to_child
    rejected = []
    attempts = []

    def reject_moved_child(start, child, rects, *args, **kwargs):
        if child == "@C1@" and rects[child].x > original_x + 100:
            rejected.append(child)
            return ()
        return route(start, child, rects, *args, **kwargs)

    monkeypatch.setattr(family_grid, "_route_to_child", reject_moved_child)
    result = layout_graph(layout, progress=lambda attempt, _: attempts.append(attempt))
    assert rejected == ["@C1@"]
    assert result == original
    assert list(dict.fromkeys(attempts)) == [1, 2]
    assert len(result.routing_attempt_seconds) == 2
    assert all(seconds > 0 for seconds in result.routing_attempt_seconds)


def test_routing_time_includes_fast_pass_before_stable_fallback(monkeypatch):
    layout = _family_layout()
    layout = replace(layout, options=replace(layout.options, engine='family_grid_fast'))
    route = family_grid._route_to_child

    def reject_fast(start, child, rects, ignored, options, reserved, owner,
                    fast=False, *args, **kwargs):
        if fast:
            return ()
        return route(start, child, rects, ignored, options, reserved, owner,
                     fast, *args, **kwargs)

    monkeypatch.setattr(family_grid, '_route_to_child', reject_fast)
    result = layout_graph(layout)
    assert len(result.routing_attempt_seconds) >= 2
    assert all(seconds > 0 for seconds in result.routing_attempt_seconds)
    assert all(route.points for route in result.routes)


@pytest.mark.parametrize("indexed", [False, True])
def test_family_exit_must_not_lie_on_foreign_perpendicular_line(indexed):
    owner = ("a", "b")
    # The origin lies on its own vertical partner arm, which crosses a foreign
    # horizontal partner rail. A parallel-only throat check accepts the dot.
    hub = LayoutPoint(100, 100)
    partner_path = (LayoutPoint(0, 60), LayoutPoint(100, 60), LayoutPoint(100, 160))
    rects = {"child": LayoutRect(90, 250, 40, 40)}
    reserved = [(owner, a, b) for a, b in zip(partner_path, partner_path[1:])]
    reserved.append((("c", "d"), LayoutPoint(20, 100), LayoutPoint(180, 100)))
    if indexed:
        reserved, rects = IndexedLines(reserved), IndexedBoxes(rects)
    chosen = family_grid._family_exit_on_partner_line(
        hub, partner_path, owner, {"child"}, rects, 12, reserved, 16, owner)
    assert chosen is not None
    assert chosen.x == hub.x
    assert abs(chosen.y - hub.y) > 3.9
