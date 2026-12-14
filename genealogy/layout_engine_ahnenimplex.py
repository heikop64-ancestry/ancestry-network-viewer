"""Reconstruction of the embedded AhnenImplex HTML tree layout.

The executable contains readable JavaScript for a recursive, generation-layered
tree: child subtrees reserve horizontal spans, parents are centered over family
groups, and family paths meet at shared joins. This Python implementation adapts
those ideas to the generator's immutable LayoutInput/LayoutResult contract.
"""
from __future__ import annotations
from i18n import tr

from collections import defaultdict
from statistics import median

from .layout_model import (
    LayoutFamilyJunction, LayoutInput, LayoutPoint, LayoutRect, LayoutResult,
    LayoutRoute,
)
from .birth_cohorts import cohort_y_positions

_PARENT_CHILD = {
    "biological_parent_child", "adoptive_parent_child", "social_parent_child",
}


def _size(label: str, scale: float = 1.0) -> tuple[float, float]:
    lines = (label or "").splitlines() or [""]
    return (max(80.0, max(map(len, lines)) * 7.0 + 24.0) * scale,
            max(36.0, 18.0 * len(lines) + 16.0) * scale)


def layout_graph_ahnenimplex(layout: LayoutInput) -> LayoutResult:
    """Place nodes in generations and route each visible family through a hub."""
    if not layout.nodes:
        return LayoutResult((), (), 0.0, 0.0)

    # Use the shared generation and cycle policy; only geometry differs.
    from .layout_engine import (
        _allocate_family_rails, _couple_anchor, _family_rail_route,
        _resolve_box_overlaps,
        _partner_routes, _ranks,
    )
    ranks, diagnostics = _ranks(layout)
    nodes = {node.xref: node for node in layout.nodes}
    layers: dict[int, list[str]] = defaultdict(list)
    for xref, rank in ranks.items():
        layers[rank].append(xref)
    for members in layers.values():
        members.sort()
    sizes = {xref: _size(node.label, layout.options.node_scale)
             for xref, node in nodes.items()}
    gap_x = max(8.0, layout.options.horizontal_gap)
    clearance = layout.options.vertical_object_clearance
    parallel = layout.options.parallel_line_spacing

    # Repeated barycentric ordering is the DAG-safe equivalent of the source's
    # recursive subtree spans when pedigree collapse gives a person two paths.
    parent_edges = [edge for edge in layout.edges if edge.relationship_type in _PARENT_CHILD]
    for _ in range(6):
        position = {xref: i for members in layers.values() for i, xref in enumerate(members)}
        changed = False
        for rank in sorted(layers):
            if rank == min(layers):
                continue
            incoming: dict[str, list[float]] = defaultdict(list)
            for edge in parent_edges:
                if ranks[edge.target_xref] == rank:
                    incoming[edge.target_xref].append(position[edge.source_xref])
            old = list(layers[rank])
            layers[rank].sort(key=lambda x: (
                sum(incoming[x]) / len(incoming[x]) if incoming.get(x) else position[x], x
            ))
            changed |= old != layers[rank]
        if not changed:
            break

    # Keep uniquely partnered parents adjacent within the barycentric ordering.
    partner_neighbors: dict[str, set[str]] = defaultdict(set)
    for edge in layout.edges:
        if edge.relationship_type in {"marriage", "partnership"}:
            partner_neighbors[edge.source_xref].add(edge.target_xref)
            partner_neighbors[edge.target_xref].add(edge.source_xref)
    partner_units: dict[int, list[tuple[str, ...]]] = {}
    for rank, members in layers.items():
        member_set = set(members)
        order = {xref: index for index, xref in enumerate(members)}
        claimed: set[str] = set()
        units = []
        for xref in members:
            if xref in claimed:
                continue
            candidates = partner_neighbors.get(xref, set()) & member_set
            if len(candidates) == 1:
                partner = next(iter(candidates))
                if len(partner_neighbors.get(partner, ())) == 1:
                    unit = tuple(sorted((xref, partner), key=order.__getitem__))
                else:
                    unit = (xref,)
            else:
                unit = (xref,)
            claimed.update(unit)
            units.append(unit)
        units.sort(key=lambda unit: sum(order[xref] for xref in unit) / len(unit))
        partner_units[rank] = units
        layers[rank] = [xref for unit in units for xref in unit]

    # Pack each generation using measured box widths. Parents are nudged toward
    # the midpoint of their children, then partner units are repacked intact.
    row_widths = {}
    for rank, members in layers.items():
        row_widths[rank] = sum(sizes[x][0] for x in members) + gap_x * max(0, len(members) - 1)
    canvas_width = max(row_widths.values(), default=0.0) + 32.0
    x_by_id: dict[str, float] = {}
    for rank, members in layers.items():
        x = (canvas_width - row_widths[rank]) / 2.0
        for xref in members:
            x_by_id[xref] = x
            x += sizes[xref][0] + gap_x
    children: dict[str, list[str]] = defaultdict(list)
    for edge in parent_edges:
        children[edge.source_xref].append(edge.target_xref)
    for _ in range(3):
        for rank in sorted(layers, reverse=True):
            for xref in layers[rank]:
                descendants = sorted(set(children.get(xref, ())), key=lambda item: x_by_id[item])
                if descendants:
                    target_center = sum(x_by_id[item] + sizes[item][0] / 2 for item in descendants) / len(descendants)
                    x_by_id[xref] = target_center - sizes[xref][0] / 2
        # Repack in current order while maintaining the centering preference.
        for rank, units in partner_units.items():
            units.sort(key=lambda unit: sum(x_by_id[xref] + sizes[xref][0] / 2
                                            for xref in unit) / len(unit))
            cursor = min(x_by_id[x] for x in layers[rank])
            for unit in units:
                for xref in unit:
                    x_by_id[xref] = max(cursor, x_by_id[xref])
                    cursor = x_by_id[xref] + sizes[xref][0] + gap_x
        canvas_width = max(canvas_width, max(
            (x_by_id[x] + sizes[x][0] for members in layers.values() for x in members),
            default=0.0,
        ) + 16.0)

    # Trade some width for cleaner branch separation when crossing reduction
    # matters more than compactness. Apply this before family lane assignment so
    # the router sees and can use the widened horizontal intervals.
    profile = layout.options.profile
    crossing_weight = profile.crossing_minimization
    width_weight = profile.width_minimization
    spread_ratio = (crossing_weight / (crossing_weight + width_weight)
                    if crossing_weight + width_weight else 0.0)
    horizontal_scale = 1.0 + 0.30 * spread_ratio
    if horizontal_scale > 1.0:
        center_x = canvas_width / 2.0
        for rank, units in partner_units.items():
            for unit in units:
                left = min(x_by_id[xref] for xref in unit)
                right = max(x_by_id[xref] + sizes[xref][0] for xref in unit)
                unit_center = (left + right) / 2.0
                shift = (unit_center - center_x) * (horizontal_scale - 1.0)
                for xref in unit:
                    x_by_id[xref] += shift
        canvas_width = max(
            canvas_width * horizontal_scale,
            max((x_by_id[x] + sizes[x][0] for members in layers.values() for x in members),
                default=0.0) + 16.0,
        )

    families: dict[str, list] = defaultdict(list)
    for edge in parent_edges:
        families[edge.family_xref or f"__edge__:{edge.edge_id}"].append(edge)

    # Family bus intervals that overlap need distinct lanes; disjoint buses can
    # share a lane when they have at least the configured clearance between them.
    family_intervals: dict[str, tuple[tuple[int, int], float, float]] = {}
    by_transition: dict[tuple[int, int], list[tuple[float, float, str]]] = defaultdict(list)
    for family, edges in families.items():
        parents = {edge.source_xref for edge in edges}
        kids = {edge.target_xref for edge in edges}
        transition = (max(ranks[x] for x in parents), min(ranks[x] for x in kids))
        endpoints = [x_by_id[x] + sizes[x][0] / 2 for edge in edges
                     for x in (edge.source_xref, edge.target_xref)]
        left, right = min(endpoints), max(endpoints)
        family_intervals[family] = (transition, left, right)
        by_transition[transition].append((left, right, family))
    family_slots: dict[str, tuple[int, int]] = {}
    for intervals in by_transition.values():
        lane_ends: list[float] = []
        assignments = {}
        for left, right, family in sorted(intervals):
            lane = next((index for index, end in enumerate(lane_ends)
                         if end + parallel <= left), None)
            if lane is None:
                lane = len(lane_ends)
                lane_ends.append(right)
            else:
                lane_ends[lane] = right
            assignments[family] = lane
        count = max(1, len(lane_ends))
        family_slots.update({family: (slot, count)
                             for family, slot in assignments.items()})

    # Birth-year cohorts define the vertical levels across genealogical ranks.
    target_y = cohort_y_positions(
        nodes, ranks, sizes, layout.options, layout.edges
    )

    incoming_families: dict[str, set[str]] = defaultdict(set)
    for family, edges in families.items():
        for edge in edges:
            incoming_families[edge.target_xref].add(family)
    y_by_id: dict[str, float] = {}
    placed_ids: list[str] = []
    collision_adjustments = 0
    node_gap = 4.0
    for rank in sorted(layers):
        members = sorted(layers[rank], key=lambda item: (target_y[item], item))
        candidates: dict[str, float] = {}
        for xref in members:
            candidates[xref] = target_y[xref]
        # A uniquely partnered couple is one visual unit. If only one partner
        # has a parent route requiring extra clearance, align the other partner
        # to that row instead of drawing an outer, stepped partnership route.
        members_set = set(members)
        handled: set[str] = set()
        partner_edges = [edge for edge in layout.edges
                         if edge.relationship_type in {"marriage", "partnership"}]
        partner_neighbors: dict[str, set[str]] = defaultdict(set)
        for edge in partner_edges:
            partner_neighbors[edge.source_xref].add(edge.target_xref)
            partner_neighbors[edge.target_xref].add(edge.source_xref)
        for xref in members:
            if xref in handled:
                continue
            unit = (xref,)
            partners = partner_neighbors.get(xref, set()) & members_set
            if len(partners) == 1:
                partner = next(iter(partners))
                if len(partner_neighbors.get(partner, ())) == 1:
                    unit = (xref, partner)
            unit_y = max(candidates[item] for item in unit)
            unit_x = min(x_by_id[item] for item in unit)
            unit_origin = unit_x
            unit_offsets = {item: x_by_id[item] - unit_origin for item in unit}
            # Generation rows can have different x spans, so row packing alone
            # does not prevent a box in one cohort from covering another. Keep
            # cohort y fixed and move the whole partner unit sideways instead.
            while True:
                colliding_rights = []
                for item in unit:
                    left = unit_x + unit_offsets[item]
                    right = left + sizes[item][0]
                    top, bottom = unit_y, unit_y + sizes[item][1]
                    for other in placed_ids:
                        other_left = x_by_id[other]
                        other_right = other_left + sizes[other][0]
                        other_top = y_by_id[other]
                        other_bottom = other_top + sizes[other][1]
                        if (max(left, other_left) < min(right, other_right)
                                and max(top, other_top) < min(bottom, other_bottom)):
                            colliding_rights.append(other_right)
                if not colliding_rights:
                    break
                unit_x = max(colliding_rights) + layout.options.horizontal_gap
                collision_adjustments += len(unit)
            for item in unit:
                x_by_id[item] = unit_x + unit_offsets[item]
                y_by_id[item] = unit_y
                placed_ids.append(item)
            handled.update(unit)

    rects = {xref: LayoutRect(x_by_id[xref], y_by_id[xref], *sizes[xref])
             for xref in nodes}
    pre_collision_rects = rects
    rects = _resolve_box_overlaps(layout, rects)
    collision_adjustments += sum(
        rects[xref].x != pre_collision_rects[xref].x
        for xref in rects
    )
    hubs: dict[str, LayoutFamilyJunction] = {}
    routes: dict[str, LayoutRoute] = {}
    family_data = []
    for family, edges in sorted(families.items()):
        transition, _left, _right = family_intervals[family]
        slot, slot_count = family_slots[family]
        if transition[1] > transition[0]:
            # Final box x coordinates may have changed during collision
            # resolution; rail intervals must be recomputed from those boxes.
            family_data.append((family, edges, slot, slot_count, None))
    rects, allocated_rails, channel_expansions = _allocate_family_rails(
        layout, family_data, rects
    )
    for family, edges in sorted(families.items()):
        parents = sorted({e.source_xref for e in edges})
        kids = sorted({e.target_xref for e in edges}, key=lambda x: (rects[x].x, x))
        rail_assignment = allocated_rails.get(family)
        if rail_assignment is None:
            continue
        rail_y, _rail_left, _rail_right = rail_assignment
        anchor = _couple_anchor(layout, family, set(parents), rects)
        if anchor is not None:
            junction_x = anchor.x
        else:
            junction_x = sum(rects[x].x + rects[x].width / 2.0
                             for x in parents) / len(parents)
        hubs[family] = LayoutFamilyJunction(
            family, edges[0].relationship_type, LayoutPoint(junction_x, rail_y), rail_y,
            tuple(parents), tuple(kids), False,
        )
        for edge in edges:
            routes[edge.edge_id] = LayoutRoute(
                edge.edge_id,
                _family_rail_route(edge, rects, rail_y, clearance),
            )

    partner_routes = _partner_routes(
        layout, rects, clearance, layout.options.parallel_line_spacing
    )
    partner_edges = [e for e in layout.edges if e.relationship_type in {"marriage", "partnership"}]
    for edge in partner_edges:
        # Partner links use side ports; top and bottom centre ports belong to
        # parent/child stems. This avoids making a marriage line look like an
        # extension of an ancestor or descendant route.
        routes[edge.edge_id] = LayoutRoute(
            edge.edge_id,
            _simplify(partner_routes[edge.edge_id]),
        )

    # Preserve uncommon relationship types in the same geometry contract.
    for edge in layout.edges:
        if edge.edge_id in routes:
            continue
        a, b = rects[edge.source_xref], rects[edge.target_xref]
        start = LayoutPoint(a.x + a.width / 2, a.y + a.height)
        end = LayoutPoint(b.x + b.width / 2, b.y)
        lane = (start.y + end.y) / 2.0
        routes[edge.edge_id] = LayoutRoute(
            edge.edge_id,
            _simplify((start, LayoutPoint(start.x, lane), LayoutPoint(end.x, lane), end)),
        )

    # Shift outward partner tracks into the visible canvas instead of allowing
    # negative coordinates to be clipped by SVG/PDF page bounds.
    min_x = min((min(rect.x for rect in rects.values()),
                 min((point.x for route in routes.values() for point in route.points),
                     default=0.0)))
    if min_x < 0.0:
        shift_x = -min_x + 16.0
        rects = {xref: LayoutRect(rect.x + shift_x, rect.y, rect.width, rect.height)
                 for xref, rect in rects.items()}
        hubs = {family: LayoutFamilyJunction(
            hub.family_xref, hub.relationship_type,
            LayoutPoint(hub.point.x + shift_x, hub.point.y), hub.child_lane_y,
            hub.parent_xrefs, hub.child_xrefs, hub.child_lane_blocked,
        ) for family, hub in hubs.items()}
        routes = {edge_id: LayoutRoute(
            route.edge_id, tuple(LayoutPoint(point.x + shift_x, point.y)
                                 for point in route.points),
        ) for edge_id, route in routes.items()}
        canvas_width += shift_x
    canvas_height = max((rect.y + rect.height for rect in rects.values()), default=0.0)
    canvas_height = max(canvas_height, max((p.y for route in routes.values() for p in route.points), default=0.0))
    canvas_width = max(
        canvas_width,
        max((rect.x + rect.width for rect in rects.values()), default=0.0) + 16.0,
        max((point.x for route in routes.values() for point in route.points), default=0.0) + 16.0,
    )
    spacing_diagnostics = list(diagnostics)
    if channel_expansions:
        spacing_diagnostics.append(
            tr('{0} vertikale Kohortenabstände wurden erweitert, damit Familienkanäle kollisionsfrei passen.', f'{channel_expansions}')
        )
    if collision_adjustments:
        spacing_diagnostics.append(
            tr('{0} Personenbox(en) wurden zur Vermeidung von Überdeckungen innerhalb ihrer Geburtsjahr-Kohorte seitlich verschoben.', f'{collision_adjustments}')
        )
    largest_required = 0.0
    for family, (_transition, _left, _right) in family_intervals.items():
        _slot, lane_count = family_slots[family]
        route_corridor = 2 * clearance + max(0, lane_count - 1) * parallel
        minimum_clear = route_corridor + layout.options.minimum_generation_gap
        largest_required = max(largest_required, minimum_clear)
    if largest_required > layout.options.maximum_generation_gap:
        spacing_diagnostics.append(
            tr('Maximaler Generationenabstand {0} pt liegt unter dem für die eingestellten Linien- und Objektabstände erforderlichen Freiraum (bis {1} pt); der Linienfreiraum hat Vorrang.', f'{layout.options.maximum_generation_gap:g}', f'{largest_required:g}')
        )
    return LayoutResult(tuple(sorted(rects.items())), tuple(sorted(routes.values())),
                        canvas_width, canvas_height, tuple(dict.fromkeys(spacing_diagnostics)),
                        tuple(sorted(hubs.values())))


def _simplify(points: tuple[LayoutPoint, ...]) -> tuple[LayoutPoint, ...]:
    result: list[LayoutPoint] = []
    for point in points:
        if result and point == result[-1]:
            continue
        result.append(point)
        while len(result) >= 3:
            a, b, c = result[-3:]
            if (a.x == b.x == c.x) or (a.y == b.y == c.y):
                result.pop(-2)
            else:
                break
    return tuple(result)
