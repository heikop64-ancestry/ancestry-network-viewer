import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import re

import xml.etree.ElementTree as ET

from PySide6.QtWidgets import QApplication

from genealogy.layout_engine import _partner_route, layout_graph

from genealogy.layout_engine_working_okay import (
    _center_top_entry, _marriage_anchor, _start_generation_ranks,
)

from genealogy.layout_model import (LayoutEdge, LayoutFamilyJunction, LayoutInput, LayoutNode, LayoutOptions,
                                    LayoutPoint, LayoutProfile, LayoutRect,
                                    LayoutResult, LayoutRoute)

from genealogy.pdf_renderer import write_pdf

from genealogy.route_rendering import (mrca_route_edge_ids,
                                       visible_branch_points, visible_connection_points,
                                       visible_route_segments)

from genealogy.svg_renderer import render_svg, write_svg

def test_mrca_highlight_includes_partner_arms_to_family_hub():
    layout = LayoutInput(
        (
            LayoutNode("@P1@", "Parent 1"), LayoutNode("@P2@", "Parent 2"),
            LayoutNode("@C@", "Child"),
        ),
        (
            LayoutEdge("partner", "@P1@", "@P2@", "marriage", "@F@"),
            LayoutEdge("parent-1", "@P1@", "@C@", "biological_parent_child",
                       "@F@", provenance=("mrca:@START1@",)),
            LayoutEdge("parent-2", "@P2@", "@C@", "biological_parent_child",
                       "@F@", provenance=("mrca:@START2@",)),
        ),
        LayoutOptions(highlight_mrca_connections=True),
    )

    assert mrca_route_edge_ids(layout) == {"partner", "parent-1", "parent-2"}

def _fixture():
    nodes = (
        LayoutNode("@A@", "Ancestor & Parent"),
        LayoutNode("@B@", "Child <Person>", True),
        LayoutNode("@C@", "Grandchild"),
    )
    edges = (
        LayoutEdge("e1", "@A@", "@B@", "biological_parent_child", "@F1@"),
        LayoutEdge("e2", "@B@", "@C@", "biological_parent_child", "@F2@"),
        LayoutEdge("e3", "@A@", "@C@", "biological_parent_child", "@F3@"),
    )
    return LayoutInput(nodes, edges)

def _segment_intersects_box(first, second, box):
    # Test only orthogonal routes. A segment ending at an endpoint node is legal.
    if first.x == second.x:
        if first.x <= box.x or first.x >= box.x + box.width:
            return False
        low, high = sorted((first.y, second.y))
        return max(low, box.y) < min(high, box.y + box.height)
    if first.y == second.y:
        if first.y <= box.y or first.y >= box.y + box.height:
            return False
        low, high = sorted((first.x, second.x))
        return max(low, box.x) < min(high, box.x + box.width)
    return False

def test_long_edges_route_around_intermediate_person_boxes():
    layout = _fixture()
    geometry = layout_graph(layout)
    rects = dict(geometry.node_rects)
    edge_ends = {edge.edge_id: {edge.source_xref, edge.target_xref} for edge in layout.edges}
    for route in geometry.routes:
        for first, second in zip(route.points, route.points[1:]):
            assert first.x == second.x or first.y == second.y
            for xref, box in rects.items():
                if xref not in edge_ends[route.edge_id]:
                    assert not _segment_intersects_box(first, second, box)

def test_branch_dot_requires_three_unique_arms_and_related_routes():
    # A short overlapping horizontal segment is not a branch point.
    overlap = (
        ("#607487", False, LayoutPoint(0, 0), LayoutPoint(20, 0), ("e1",)),
        ("#607487", False, LayoutPoint(5, 0), LayoutPoint(12, 0), ("e2",)),
    )
    assert visible_branch_points(overlap) == ()

    # A connected T joining routes from the same family is a branch.
    tee = (
        ("#607487", False, LayoutPoint(0, 0), LayoutPoint(20, 0),
         ("parent:@F1@:@P@:@C@:father",)),
        ("#607487", False, LayoutPoint(10, -10), LayoutPoint(10, 0),
         ("parent:@F1@:@P@:@C@:father",)),
    )
    assert visible_branch_points(tee) == (LayoutPoint(10, 0),)

    # A geometric crossing with an unrelated route is not a family branch.
    crossing = (
        ("#607487", False, LayoutPoint(0, 0), LayoutPoint(20, 0),
         ("parent:@F1@:@P1@:@C1@:father",)),
        ("#607487", False, LayoutPoint(10, -10), LayoutPoint(10, 10),
         ("parent:@F2@:@P2@:@C2@:father",)),
    )
    assert visible_branch_points(crossing) == ()

def test_marriage_anchor_uses_a_real_segment_not_gap_between_disjoint_stubs():
    route = (
        LayoutPoint(0, 0), LayoutPoint(10, 0), LayoutPoint(10, 20),
        LayoutPoint(90, 20), LayoutPoint(90, 0), LayoutPoint(100, 0),
    )
    # The two short stubs share y=0 but are disconnected. Their combined
    # midpoint (50, 0) is empty space; the real couple track is y=20.
    assert _marriage_anchor(route) == LayoutPoint(50, 20)

def test_working_okay_child_entry_is_centered_on_clear_top_edge():
    rects = {
        "@P@": LayoutRect(90, -30, 30, 20),
        "@C@": LayoutRect(10, 100, 100, 30),
    }
    original = (LayoutPoint(110, 0), LayoutPoint(110, 80),
                LayoutPoint(20, 80), LayoutPoint(20, 100))
    route = _center_top_entry(original, "@C@", rects, 12)
    assert route[-1] == LayoutPoint(60, 100)
    assert route[-2].x == 60
    assert route[-2].y == 88
    assert all(first.x == second.x or first.y == second.y
               for first, second in zip(route, route[1:]))

def test_blocked_same_row_partner_detour_runs_below_the_couple():
    edge = LayoutEdge("partner", "@P1@", "@P2@", "marriage", "@F@")
    rects = {
        "@P1@": LayoutRect(0, 0, 40, 40),
        "@P2@": LayoutRect(120, 0, 40, 40),
        "@BLOCK@": LayoutRect(60, -2, 40, 44),
    }
    route = _partner_route(edge, rects, clearance=5)
    assert min(point.y for point in route) >= 20
    assert max(point.y for point in route) > 40
    assert route[0].y == route[-1].y == 20

def test_svg_renderer_escapes_labels_and_retains_all_relationships(tmp_path):
    layout = _fixture()
    geometry = layout_graph(layout)
    svg = render_svg(layout, geometry, "Ahnentafel & Familie")
    root = ET.fromstring(svg)
    namespace = {"s": "http://www.w3.org/2000/svg"}
    assert root.find("s:title", namespace).text == "Ahnentafel & Familie"
    assert len(root.findall(".//s:line", namespace)) >= len(layout.edges)
    rendered_metadata = " ".join(item.text or "" for item in root.findall(".//s:title", namespace))
    assert all(edge.edge_id in rendered_metadata for edge in layout.edges)
    assert "Child &lt;Person&gt;" in svg
    path = write_svg(tmp_path / "preview.svg", layout, geometry)
    assert ET.parse(path).getroot().tag.endswith("svg")

def test_pdf_renderer_writes_valid_pdf_from_existing_geometry(tmp_path):
    QApplication.instance() or QApplication([])
    layout = _fixture()
    geometry = layout_graph(layout)
    path = write_pdf(tmp_path / "tree.pdf", layout, geometry)
    assert path.read_bytes().startswith(b"%PDF-")


def test_family_grid_svg_uses_the_canonical_visible_segments():
    layout = _fixture()
    geometry = layout_graph(layout)
    expected = visible_route_segments(layout, geometry)
    root = ET.fromstring(render_svg(layout, geometry))
    namespace = {'s': 'http://www.w3.org/2000/svg'}
    assert expected and geometry.visible_segments == expected
    assert len(root.findall('.//s:line', namespace)) == len(expected)
    assert len(root.findall('.//s:rect', namespace)) >= len(layout.nodes)


def test_oversized_pdf_is_exported_as_one_page(tmp_path):
    nodes = tuple(LayoutNode(f'@DEMO{i}@', f'Fictional node {i}') for i in range(24))
    layout = LayoutInput(nodes, (), LayoutOptions(engine='family_grid'))
    geometry = layout_graph(layout)
    target = write_pdf(tmp_path / 'wide.pdf', layout, geometry)
    assert target.read_bytes().startswith(b'%PDF-')
    assert len(re.findall(rb'/Type\s*/Page(?!s)', target.read_bytes())) == 1
