"""Graphviz layout adapted from ``stammbaum_to_pdf_working_okay.py``.

This module deliberately accepts only the finished, genealogy-neutral layout
graph. It does not read GEDCOM data or infer people, families, or relationships.
Graphviz's ``dot`` engine places the supplied people and routes their edges.
"""
from __future__ import annotations
from i18n import tr

from collections import defaultdict
import json
import os
import shutil
import subprocess

from .layout_model import (
    LayoutFamilyJunction, LayoutInput, LayoutPoint, LayoutRect, LayoutResult,
    LayoutRoute,
)

_PARENT_CHILD_TYPES = {
    "biological_parent_child", "adoptive_parent_child",
    "social_parent_child",
}


def _start_generation_ranks(layout: LayoutInput):
    """Rank from selected starts: ancestors up, descendants down.

    Generation metadata is relative to each selected person. The layout never
    starts every disconnected ancestor tip at rank zero; it retains the
    start-rooted generation layers and reconciles multiple paths deterministically.
    """
    from .layout_engine import _ranks

    topology_ranks, diagnostics = _ranks(layout)
    node_ids = {node.xref for node in layout.nodes}
    observed: dict[str, list[int]] = defaultdict(list)
    for node in layout.nodes:
        observed[node.xref].extend(generation for _start, generation in node.generations)
        if node.is_start:
            observed[node.xref].append(0)

    hints = {xref: round(sum(values) / len(values))
             for xref, values in observed.items() if values}
    # Fill added display-context people from their existing parent, child, or
    # partner edge. This only assigns visual levels to already-calculated data.
    for _ in range(len(node_ids)):
        changed = False
        for edge in layout.edges:
            first, second = edge.source_xref, edge.target_xref
            if edge.relationship_type in _PARENT_CHILD_TYPES:
                delta = 1  # child generation is one step below parent
            elif edge.relationship_type in {"marriage", "partnership"}:
                delta = 0
            else:
                continue
            if first in hints and second not in hints:
                hints[second] = hints[first] + delta
                changed = True
            elif second in hints and first not in hints:
                hints[first] = hints[second] - delta
                changed = True
        if not changed:
            break

    # Any remaining disconnected display-only component uses its internal
    # topological order as a stable fallback, offset away from the start roots.
    maximum_hint = max(hints.values(), default=0)
    maximum_topology = max(topology_ranks.values(), default=0)
    for xref in node_ids - set(hints):
        hints[xref] = maximum_hint + maximum_topology - topology_ranks[xref]

    # Couple and co-parent units share one visual generation. Then enforce the
    # hard parent-above-child order if multi-start paths disagree on a rank.
    representative = {xref: xref for xref in node_ids}

    def find(xref: str) -> str:
        while representative[xref] != xref:
            representative[xref] = representative[representative[xref]]
            xref = representative[xref]
        return xref

    def union(first: str, second: str) -> None:
        left, right = find(first), find(second)
        if left != right:
            representative[max(left, right)] = min(left, right)

    for edge in layout.edges:
        if edge.relationship_type in {"marriage", "partnership"}:
            union(edge.source_xref, edge.target_xref)
    parents_by_family: dict[str, set[str]] = defaultdict(set)
    children_by_family: dict[str, set[str]] = defaultdict(set)
    for edge in layout.edges:
        if edge.relationship_type in _PARENT_CHILD_TYPES and edge.family_xref:
            parents_by_family[edge.family_xref].add(edge.source_xref)
            children_by_family[edge.family_xref].add(edge.target_xref)
    for parents in parents_by_family.values():
        parents = sorted(parents)
        for parent in parents[1:]:
            union(parents[0], parent)
    # All children recorded in the same family occupy the same visual
    # generation. Multi-start path observations can otherwise assign one
    # sibling a different rank from the others, forcing a shared family bus
    # through an intervening person row and making the child look unrelated.
    for children in children_by_family.values():
        children = sorted(children)
        for child in children[1:]:
            union(children[0], child)

    unit_members: dict[str, list[str]] = defaultdict(list)
    for xref in node_ids:
        unit_members[find(xref)].append(xref)
    unit_rank = {
        unit: round(sum(hints[xref] for xref in members) / len(members))
        for unit, members in unit_members.items()
    }
    unit_edges = {
        (find(edge.source_xref), find(edge.target_xref))
        for edge in layout.edges
        if edge.relationship_type in _PARENT_CHILD_TYPES
        and find(edge.source_xref) != find(edge.target_xref)
    }
    for _ in range(max(1, len(unit_members))):
        changed = False
        for parent, child in sorted(unit_edges):
            if unit_rank[child] <= unit_rank[parent]:
                unit_rank[child] = unit_rank[parent] + 1
                changed = True
        if not changed:
            break

    person_ranks = {xref: unit_rank[find(xref)] for xref in node_ids}
    minimum = min(person_ranks.values(), default=0)
    return ({xref: rank - minimum for xref, rank in person_ranks.items()}, diagnostics)


def _dot_executable() -> str | None:
    found = shutil.which("dot")
    if found:
        return found
    if os.name == "nt":
        for root in (os.environ.get("ProgramFiles"),
                     os.environ.get("ProgramFiles(x86)")):
            if root:
                candidate = os.path.join(root, "Graphviz", "bin", "dot.exe")
                if os.path.isfile(candidate):
                    return candidate
    return None


def _points(raw: str, min_x: float, max_y: float) -> tuple[LayoutPoint, ...]:
    result: list[LayoutPoint] = []
    for token in raw.split():
        parts = token.split(",")
        if len(parts) < 2:
            continue
        try:
            x, y = float(parts[-2]), float(parts[-1])
        except ValueError:
            continue
        point = LayoutPoint(x - min_x, max_y - y)
        if not result or abs(point.x - result[-1].x) + abs(point.y - result[-1].y) > 0.05:
            result.append(point)
    return tuple(result)


def _orient(points: tuple[LayoutPoint, ...], source: LayoutPoint,
            target: LayoutPoint) -> tuple[LayoutPoint, ...]:
    """Graphviz JSON point order is normalized to the directed edge order."""
    if len(points) < 2:
        return points
    direct = (abs(points[0].x - source.x) + abs(points[0].y - source.y)
              + abs(points[-1].x - target.x) + abs(points[-1].y - target.y))
    reverse = (abs(points[-1].x - source.x) + abs(points[-1].y - source.y)
               + abs(points[0].x - target.x) + abs(points[0].y - target.y))
    return points if direct <= reverse else tuple(reversed(points))


def _join(first: tuple[LayoutPoint, ...], second: tuple[LayoutPoint, ...],
          junction: LayoutPoint) -> tuple[LayoutPoint, ...]:
    joined = list(first)
    if not joined or abs(joined[-1].x - junction.x) + abs(joined[-1].y - junction.y) > .05:
        joined.append(junction)
    tail = second[1:] if second and abs(second[0].x - junction.x) + abs(second[0].y - junction.y) < .05 else second
    joined.extend(tail)
    # Remove consecutive duplicates and collinear intermediate points only.
    clean: list[LayoutPoint] = []
    for point in joined:
        if clean and abs(point.x - clean[-1].x) + abs(point.y - clean[-1].y) < 0.05:
            continue
        revisit = next((index for index, prior in enumerate(clean)
                        if abs(prior.x - point.x) + abs(prior.y - point.y) < 0.05),
                       None)
        if revisit is not None:
            # Family legs can share a hub, but a single visible edge must not
            # loop back through a coordinate it already visited.
            del clean[revisit + 1:]
            continue
        clean.append(point)
        while len(clean) >= 3:
            a, b, c = clean[-3:]
            if (abs(a.x - b.x) < .05 and abs(b.x - c.x) < .05) or (
                    abs(a.y - b.y) < .05 and abs(b.y - c.y) < .05):
                clean.pop(-2)
            else:
                break
    return tuple(clean)


def _center_top_entry(points: tuple[LayoutPoint, ...], target_xref: str,
                      rects: dict[str, LayoutRect], clearance: float
                      ) -> tuple[LayoutPoint, ...]:
    """Prefer a centered top entry when its short approach is box-clear.

    Graphviz's ``headport=n`` selects the north side but, with orthogonal
    splines, can still choose a point near a corner. Re-route only the final
    approach to the center; if that corridor is blocked, keep Graphviz's valid
    top-side port.
    """
    if len(points) < 2:
        return points
    target = rects[target_xref]
    top_center = LayoutPoint(target.x + target.width / 2.0, target.y)
    if abs(points[-1].x - top_center.x) < 0.1:
        return points
    previous = points[-2]
    approach_y = target.y - max(0.5, clearance)
    approach_from = LayoutPoint(previous.x, approach_y)
    approach_center = LayoutPoint(top_center.x, approach_y)
    added = (approach_from, approach_center, top_center)

    def clear(first: LayoutPoint, second: LayoutPoint) -> bool:
        for xref, rect in rects.items():
            if xref == target_xref:
                continue
            left, right = rect.x - clearance, rect.x + rect.width + clearance
            upper, lower = rect.y - clearance, rect.y + rect.height + clearance
            if abs(first.x - second.x) < 0.05:
                low_y, high_y = sorted((first.y, second.y))
                if left < first.x < right and max(low_y, upper) < min(high_y, lower):
                    return False
            elif abs(first.y - second.y) < 0.05:
                low_x, high_x = sorted((first.x, second.x))
                if upper < first.y < lower and max(low_x, left) < min(high_x, right):
                    return False
            else:
                return False
        return True

    candidate = _join(points[:-1], (previous, *added), previous)
    if all(clear(first, second) for first, second in zip(candidate[-4:], candidate[-3:])):
        return candidate
    return points


def _marriage_anchor(points: tuple[LayoutPoint, ...]) -> LayoutPoint:
    """Choose a point on one real horizontal couple segment.

    Do not combine disjoint segments that happen to share a y coordinate:
    taking the midpoint of their combined x extent can put a child branch in
    empty space, making unrelated routes appear to join there.
    """
    horizontal = []
    for first, second in zip(points, points[1:]):
        if abs(first.y - second.y) < 0.1 and abs(first.x - second.x) > 0.1:
            length = abs(first.x - second.x)
            midpoint = LayoutPoint((first.x + second.x) / 2.0,
                                   (first.y + second.y) / 2.0)
            horizontal.append((length, midpoint))
    if horizontal:
        return max(horizontal, key=lambda item: item[0])[1]
    if len(points) >= 2:
        return LayoutPoint((points[0].x + points[-1].x) / 2.0,
                           (points[0].y + points[-1].y) / 2.0)
    return points[0]


def layout_graph_working_okay(layout: LayoutInput) -> LayoutResult:
    """Place and route the supplied graph with the legacy script's dot model.

    Visible parent/child relationships are routed as parent -> invisible family
    junction -> child. Each edge still gets a complete route and keeps its
    original edge ID; repeated family segments are merged by the renderer.
    """
    if not layout.nodes:
        return LayoutResult((), (), 0.0, 0.0)
    from .layout_engine import _family_key
    dot = _dot_executable()
    if not dot:
        raise RuntimeError(
            tr('Die Engine aus stammbaum_to_pdf_working_okay benötigt Graphviz (dot.exe), das auf diesem Rechner nicht gefunden wurde.')
        )

    nodes = {node.xref: node for node in layout.nodes}
    ordered_ids = sorted(nodes)
    person_dot_ids = {xref: f"P{index}" for index, xref in enumerate(ordered_ids)}
    dot_person_xrefs = {value: key for key, value in person_dot_ids.items()}

    families: dict[tuple[str, str], list] = defaultdict(list)
    partner_edges = [edge for edge in layout.edges
                     if edge.relationship_type in {"marriage", "partnership"}]
    for edge in layout.edges:
        if edge.relationship_type in _PARENT_CHILD_TYPES:
            key = _family_key(edge)
            families[key].append(edge)
    family_dot_ids = {key: f"F{index}" for index, key in enumerate(sorted(families))}
    family_key_by_dot = {value: key for key, value in family_dot_ids.items()}
    source_leg_ids: dict[tuple[tuple[str, str], str], str] = {}
    child_leg_ids: dict[tuple[tuple[str, str], str], str] = {}
    source_leg_nodes: dict[str, tuple[str, str]] = {}
    child_leg_nodes: dict[str, tuple[str, str]] = {}
    leg_id_by_endpoints: dict[tuple[str, str], str] = {}
    direct_id_by_endpoints: dict[tuple[str, str], list[str]] = defaultdict(list)
    visible_direct_ids = {edge.edge_id: f"V{index}" for index, edge in enumerate(
        sorted((e for e in layout.edges if e.relationship_type not in _PARENT_CHILD_TYPES),
               key=lambda e: e.edge_id))}

    def q(value: str) -> str:
        return json.dumps(value, ensure_ascii=False)

    opts = layout.options
    gap_x = max(
        opts.horizontal_gap + opts.parallel_line_spacing,
        2.0 * opts.vertical_object_clearance + opts.parallel_line_spacing,
    )
    gap_y = (
        max(opts.minimum_generation_gap,
            min(opts.vertical_gap, opts.maximum_generation_gap))
        + 2.0 * opts.vertical_object_clearance
        + opts.parallel_line_spacing
    )
    # Graphviz expresses distances in inches; LayoutOptions distances are points.
    lines = [
        "digraph FamilyTree {",
        ("graph [rankdir=TB, splines=ortho, concentrate=false, "
         f'nodesep="{gap_x / 72.0:.4f}", ranksep="{gap_y / 72.0:.4f}", '
         'pad="0.20", outputorder=edgesfirst];'),
        ('node [shape=box, fixedsize=true, style="filled", fillcolor="#f4f6f8", '
         'color="#526273", penwidth=0.8, fontname="Arial", fontsize=11, margin="0.08,0.05"];'),
        'edge [dir=none, arrowhead=none, color="#607487", penwidth=0.8];',
    ]
    from .layout_engine import _node_size
    ranks, diagnostics = _start_generation_ranks(layout)
    for xref in ordered_ids:
        node = nodes[xref]
        width, height = _node_size(node.label, opts.node_scale)
        lines.append(
            f"{person_dot_ids[xref]} [label={q(node.label or xref)}, "
            f'width="{width / 72.0:.4f}", height="{height / 72.0:.4f}"];'
        )

    # Keep people in their already-computed generation ranks. This is only a
    # visual constraint; it neither calculates nor modifies genealogy.
    rank_map = {xref: rank * 2 for xref, rank in ranks.items()}
    for rank in sorted(set(rank_map.values())):
        members = [person_dot_ids[xref] for xref in ordered_ids if rank_map[xref] == rank]
        if len(members) > 1:
            lines.append("{ rank=same; " + "; ".join(members) + "; }")

    junction_meta = {}
    for family_key, edges in sorted(families.items()):
        family_id = family_dot_ids[family_key]
        lines.append(f'{family_id} [shape=point, label="", width="0.02", height="0.02", style=invis];')
        parents = sorted({edge.source_xref for edge in edges})
        children = sorted({edge.target_xref for edge in edges})
        for index, parent in enumerate(parents):
            leg_id = f"S{len(source_leg_ids)}"
            source_leg_ids[(family_key, parent)] = leg_id
            source_leg_nodes[leg_id] = (parent, family_id)
            leg_id_by_endpoints[(person_dot_ids[parent], family_id)] = leg_id
            lines.append(
                f'{person_dot_ids[parent]} -> {family_id} '
                f'[id={q(leg_id)}, style=invis, tailport=s, minlen=1, weight=8];'
            )
        for child in children:
            leg_id = f"C{len(child_leg_ids)}"
            child_leg_ids[(family_key, child)] = leg_id
            child_leg_nodes[leg_id] = (family_id, child)
            leg_id_by_endpoints[(family_id, person_dot_ids[child])] = leg_id
            lines.append(
                f'{family_id} -> {person_dot_ids[child]} '
                f'[id={q(leg_id)}, style=invis, headport=n, minlen=1, weight=8];'
            )
        junction_meta[family_key] = (parents, children)

    for edge in sorted(layout.edges, key=lambda item: item.edge_id):
        if edge.relationship_type in _PARENT_CHILD_TYPES:
            continue
        edge_id = visible_direct_ids[edge.edge_id]
        color = "#7b5aa6" if edge.relationship_type in {"marriage", "partnership"} else "#607487"
        style = ("dashed" if edge.relationship_type == "partnership"
                 and opts.dash_unmarried_partnerships else "solid")
        lines.append(
            f'{person_dot_ids[edge.source_xref]} -> {person_dot_ids[edge.target_xref]} '
            f'[id={q(edge_id)}, color={q(color)}, style={q(style)}, '
            f'constraint={str(edge.relationship_type not in {"marriage", "partnership"}).lower()}];'
        )
        direct_id_by_endpoints[(person_dot_ids[edge.source_xref],
                                person_dot_ids[edge.target_xref])].append(edge_id)
    lines.append("}")

    completed = subprocess.run(
        [dot, "-Tjson"], input="\n".join(lines), text=True,
        encoding="utf-8", capture_output=True, check=True, timeout=90,
    )
    graph = json.loads(completed.stdout)
    min_x, min_y, max_x, max_y = map(float, graph["bb"].split(","))
    rects: dict[str, LayoutRect] = {}
    hub_points: dict[tuple[str, str], LayoutPoint] = {}
    for item in graph.get("objects", ()):
        if not item.get("pos"):
            continue
        name = item.get("name")
        center_x, center_y = map(float, item["pos"].split(","))
        if name in family_key_by_dot:
            hub_points[family_key_by_dot[name]] = LayoutPoint(center_x - min_x,
                                                               max_y - center_y)
            continue
        xref = dot_person_xrefs.get(name)
        if xref is None:
            continue
        width, height = float(item["width"]) * 72.0, float(item["height"]) * 72.0
        rects[xref] = LayoutRect(center_x - min_x - width / 2.0,
                                 max_y - center_y - height / 2.0,
                                 width, height)

    routed_legs: dict[str, tuple[LayoutPoint, ...]] = {}
    routed_visible: dict[str, tuple[LayoutPoint, ...]] = {}
    object_name_by_gvid = {
        item.get("_gvid"): item.get("name")
        for item in graph.get("objects", ()) if item.get("name") is not None
    }

    def center_of(dot_id: str) -> LayoutPoint:
        if dot_id in dot_person_xrefs:
            rect = rects[dot_person_xrefs[dot_id]]
            return LayoutPoint(rect.x + rect.width / 2.0,
                               rect.y + rect.height / 2.0)
        return hub_points[family_key_by_dot[dot_id]]

    # Graphviz's direct partner routes are useful for placement, but their
    # selected box ports are not suitable for the final drawing: a partner
    # edge can attach at the top of a person box. Rebuild those visible edges
    # with the shared side-port router used by the standard engine.
    from .layout_engine import _partner_routes
    partner_diagnostics: list[str] = []
    side_partner_routes = _partner_routes(
        layout, rects, opts.vertical_object_clearance,
        opts.parallel_line_spacing,
        diagnostics=partner_diagnostics,
    )

    for item in graph.get("edges", ()):
        leg_id = item.get("id", "")
        if leg_id not in source_leg_nodes and leg_id not in child_leg_nodes:
            tail = object_name_by_gvid.get(item.get("tail"))
            head = object_name_by_gvid.get(item.get("head"))
            leg_id = leg_id_by_endpoints.get((tail, head), leg_id)
        raw = item.get("pos", "")
        if not raw:
            continue
        points = _points(raw, min_x, max_y)
        if leg_id in source_leg_nodes or leg_id in child_leg_nodes:
            start, end = (source_leg_nodes.get(leg_id) or child_leg_nodes[leg_id])
            routed_legs[leg_id] = _orient(
                points,
                center_of(person_dot_ids.get(start, start)),
                center_of(person_dot_ids.get(end, end)),
            )
        else:
            if leg_id not in visible_direct_ids.values():
                tail = object_name_by_gvid.get(item.get("tail"))
                head = object_name_by_gvid.get(item.get("head"))
                candidates = direct_id_by_endpoints.get((tail, head), ())
                for candidate in candidates:
                    routed_visible[candidate] = points
            else:
                routed_visible[leg_id] = points

    routes: dict[str, LayoutRoute] = {}
    marriage_points: set[LayoutPoint] = set()
    for edge in sorted(layout.edges,
                       key=lambda item: item.relationship_type in _PARENT_CHILD_TYPES):
        if edge.relationship_type not in _PARENT_CHILD_TYPES:
            if edge.relationship_type in {"marriage", "partnership"}:
                points = side_partner_routes.get(edge.edge_id, ())
            else:
                points = routed_visible.get(visible_direct_ids[edge.edge_id], ())
            if len(points) < 2:
                raise RuntimeError(tr('Keine gültige Route für Kante {0}.', f'{edge.edge_id}'))
            rect_a, rect_b = rects[edge.source_xref], rects[edge.target_xref]
            a = LayoutPoint(rect_a.x + rect_a.width / 2.0, rect_a.y + rect_a.height / 2.0)
            b = LayoutPoint(rect_b.x + rect_b.width / 2.0, rect_b.y + rect_b.height / 2.0)
            routes[edge.edge_id] = LayoutRoute(edge.edge_id, _orient(points, a, b))
            continue
        family_key = _family_key(edge)
        child_leg = routed_legs.get(child_leg_ids[(family_key, edge.target_xref)], ())
        child_leg = _center_top_entry(
            child_leg, edge.target_xref, rects,
            opts.vertical_object_clearance,
        )
        parents = tuple(sorted({item.source_xref for item in families[family_key]}))
        partner = next((item for item in partner_edges
                        if tuple(sorted((item.source_xref, item.target_xref))) == parents
                        and (item.family_xref == family_key[0]
                             or not item.family_xref)), None) if len(parents) == 2 else None
        if partner is not None:
            partner_route = routes.get(partner.edge_id)
            if partner_route is None or len(child_leg) < 2:
                raise RuntimeError(
                    tr('Graphviz lieferte keinen Familienweg am Paaranschluss für {0}.', f'{edge.edge_id}')
                )
            anchor = _marriage_anchor(partner_route.points)
            marriage_points.add(anchor)
            hub = hub_points[family_key]
            trunk = [anchor]
            if abs(anchor.x - hub.x) > 0.05 and abs(anchor.y - hub.y) > 0.05:
                trunk.append(LayoutPoint(anchor.x, hub.y))
            trunk.append(hub)
            points = _join(tuple(trunk), child_leg, hub)
            routes[edge.edge_id] = LayoutRoute(edge.edge_id, points)
            continue

        parent_leg = routed_legs.get(source_leg_ids[(family_key, edge.source_xref)], ())
        if len(parent_leg) < 2 or len(child_leg) < 2:
            raise RuntimeError(
                tr('Graphviz lieferte keinen vollständigen Familienweg für {0}.', f'{edge.edge_id}')
            )
        points = _join(parent_leg, child_leg, hub_points[family_key])
        if len(points) < 2:
            raise RuntimeError(tr('Graphviz lieferte keinen vollständigen Familienweg für {0}.', f'{edge.edge_id}'))
        routes[edge.edge_id] = LayoutRoute(edge.edge_id, points)

    hubs = []
    for family_key, (parents, children) in junction_meta.items():
        point = hub_points.get(family_key)
        if point is not None:
            hubs.append(LayoutFamilyJunction(
                family_key[0], families[family_key][0].relationship_type,
                point, point.y,
                tuple(parents), tuple(children), False,
            ))

    canvas_width = max_x - min_x
    canvas_height = max_y - min_y
    canvas_width = max(canvas_width, max((r.x + r.width for r in rects.values()), default=0.0) + 16.0)
    canvas_height = max(canvas_height, max((r.y + r.height for r in rects.values()), default=0.0) + 16.0)
    if gap_y > opts.maximum_generation_gap:
        diagnostics = diagnostics + (
            tr('Für den konfigurierten Linien- und Objektabstand benötigt Graphviz mindestens {0} pt Rangabstand; der eingestellte Maximalwert beträgt {1} pt.', f'{gap_y:g}', f'{opts.maximum_generation_gap:g}'),
        )
    diagnostics = diagnostics + tuple(partner_diagnostics)
    result = LayoutResult(
        tuple(sorted(rects.items())),
        tuple(routes[key] for key in sorted(routes)),
        canvas_width, canvas_height, diagnostics, tuple(sorted(hubs)),
        tuple(sorted(marriage_points)),
    )
    # dot places the generation ranks, but its invisible family hubs do not
    # reserve enough room when many families share a generation gap. Run the
    # shared lane allocator afterward; it expands only the affected child and
    # lower rows until every family receives its own configured channel.
    from .layout_engine import _repair_standard_family_channels
    return _repair_standard_family_channels(layout, result, ranks)
