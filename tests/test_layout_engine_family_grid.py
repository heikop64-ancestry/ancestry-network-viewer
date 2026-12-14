from genealogy.layout_engine import layout_graph
from genealogy.layout_model import (LayoutEdge, LayoutInput, LayoutNode,
                                    LayoutOptions, LayoutPoint)
from genealogy.route_rendering import visible_connection_points, visible_route_segments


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
