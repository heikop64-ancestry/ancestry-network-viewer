"""Utilities for drawing shared portions of distinct relationship routes."""
from __future__ import annotations
from i18n import tr

from collections import defaultdict

from .layout_model import (
    LayoutFamilyJunction, LayoutInput, LayoutResult, LayoutPoint, LayoutRect,
)


def mrca_route_edge_ids(layout: LayoutInput) -> frozenset[str]:
    """Return edges on selected-start-to-MRCA paths when highlighting is on."""
    if not layout.options.highlight_mrca_connections:
        return frozenset()
    common_filter_active = any(
        any(source.startswith("mrca_filter:") for source in edge.provenance)
        for edge in layout.edges
    )
    wanted_provenance = ("mrca_all_common:" if common_filter_active else "mrca:")
    highlighted = {
        edge.edge_id for edge in layout.edges
        if (edge.relationship_type in {
                "biological_parent_child", "adoptive_parent_child",
                "social_parent_child",
            }
            and any(source.startswith(wanted_provenance)
                    for source in edge.provenance))
    }
    # A family junction belongs to both parent-child routes and its partner
    # connector. Carry the MRCA style over that connector so the partner color
    # cannot mask an MRCA path that passes through the family.
    highlighted_families = {
        edge.family_xref for edge in layout.edges
        if edge.edge_id in highlighted and edge.family_xref
    }
    highlighted.update(
        edge.edge_id for edge in layout.edges
        if edge.family_xref in highlighted_families
        and edge.relationship_type in {"marriage", "partnership"}
    )
    return frozenset(highlighted)


def mrca_secondary_route_edge_ids(layout: LayoutInput) -> frozenset[str]:
    """Return non-common pairwise MRCA routes for the green-blue style."""
    if not layout.options.highlight_mrca_connections:
        return frozenset()
    common_filter_active = any(
        any(source.startswith("mrca_filter:") for source in edge.provenance)
        for edge in layout.edges
    )
    if not common_filter_active:
        return frozenset()
    parent_types = {
        "biological_parent_child", "adoptive_parent_child", "social_parent_child",
    }
    pairwise_edges = {
        edge.edge_id for edge in layout.edges
        if edge.relationship_type in parent_types
        and any(source.startswith("mrca_filter:") for source in edge.provenance)
    }
    common_edges = {
        edge.edge_id for edge in layout.edges
        if any(source.startswith("mrca_all_common:") for source in edge.provenance)
    }
    secondary = pairwise_edges - common_edges
    common_families = {
        edge.family_xref for edge in layout.edges
        if edge.edge_id in common_edges and edge.family_xref
    }
    secondary_families = {
        edge.family_xref for edge in layout.edges
        if edge.edge_id in secondary and edge.family_xref
    } - common_families
    secondary.update(
        edge.edge_id for edge in layout.edges
        if edge.family_xref in secondary_families
        and edge.relationship_type in {"marriage", "partnership"}
    )
    return frozenset(secondary)


def partnership_route_segment_keys(layout: LayoutInput,
                                   geometry: LayoutResult) -> frozenset[tuple]:
    """Return geometric segments owned by partner connectors.

    A parent-child route can coincide with one arm of a couple connector.
    Edge-level styling alone would then paint that shared segment red/teal.
    Treat the partnership geometry as the visible owner through the family
    junction, so MRCA emphasis starts on the outgoing child branch instead.
    """
    partner_ids = {
        edge.edge_id for edge in layout.edges
        if edge.relationship_type in {"marriage", "partnership"}
    }
    all_lines = []
    partner_lines = []
    for route in geometry.routes:
        for first, second in zip(route.points, route.points[1:]):
            a = (round(first.x, 3), round(first.y, 3))
            b = (round(second.x, 3), round(second.y, 3))
            if a == b:
                continue
            all_lines.append((a, b))
            if route.edge_id in partner_ids:
                partner_lines.append((a, b))

    all_by_lane = defaultdict(list)
    for first, second in all_lines:
        if abs(first[1] - second[1]) < 0.01:
            all_by_lane[("h", round(first[1], 2))].append((first, second))
        elif abs(first[0] - second[0]) < 0.01:
            all_by_lane[("v", round(first[0], 2))].append((first, second))

    keys = set()
    for first, second in partner_lines:
        horizontal = abs(first[1] - second[1]) < 0.01
        vertical = abs(first[0] - second[0]) < 0.01
        if not (horizontal or vertical):
            keys.add(tuple(sorted((first, second))))
            continue
        axis = 0 if horizontal else 1
        fixed = first[1] if horizontal else first[0]
        low, high = sorted((first[axis], second[axis]))
        cuts = {low, high}
        lane_key = ("h" if horizontal else "v", round(fixed, 2))
        for other_first, other_second in all_by_lane.get(lane_key, ()):
            if horizontal:
                cuts.update(value for value in (other_first[0], other_second[0])
                            if low + 0.001 < value < high - 0.001)
            else:
                cuts.update(value for value in (other_first[1], other_second[1])
                            if low + 0.001 < value < high - 0.001)
        ordered = sorted(cuts)
        for start, end in zip(ordered, ordered[1:]):
            if end - start <= 0.001:
                continue
            a = (start, fixed) if horizontal else (fixed, start)
            b = (end, fixed) if horizontal else (fixed, end)
            keys.add(tuple(sorted((a, b))))
    return frozenset(keys)


def _split_segments_at_partner_bounds(segments, partner_keys):
    """Split line pieces at partnership boundaries for deterministic styling."""
    partner_by_lane = defaultdict(list)
    for first, second in partner_keys:
        partner_first, partner_second = tuple(sorted((first, second)))
        if abs(partner_first[1] - partner_second[1]) < 0.01:
            partner_by_lane[("h", round(partner_first[1], 2))].append(
                (partner_first, partner_second)
            )
        elif abs(partner_first[0] - partner_second[0]) < 0.01:
            partner_by_lane[("v", round(partner_first[0], 2))].append(
                (partner_first, partner_second)
            )
    output = []
    for color, dashed, first, second, edge_ids in segments:
        horizontal = abs(first.y - second.y) < 0.01
        vertical = abs(first.x - second.x) < 0.01
        if not (horizontal or vertical):
            output.append((color, dashed, first, second, edge_ids))
            continue
        axis = "x" if horizontal else "y"
        fixed = first.y if horizontal else first.x
        low, high = sorted((getattr(first, axis), getattr(second, axis)))
        cuts = {low, high}
        lane_key = ("h" if horizontal else "v", round(fixed, 2))
        for partner_first, partner_second in partner_by_lane.get(lane_key, ()):
            if horizontal:
                cuts.update(value for value in (partner_first[0], partner_second[0])
                            if low + 0.001 < value < high - 0.001)
            else:
                cuts.update(value for value in (partner_first[1], partner_second[1])
                            if low + 0.001 < value < high - 0.001)
        ordered = sorted(cuts)
        for start, end in zip(ordered, ordered[1:]):
            if end - start <= 0.001:
                continue
            a = LayoutPoint(start, fixed) if horizontal else LayoutPoint(fixed, start)
            b = LayoutPoint(end, fixed) if horizontal else LayoutPoint(fixed, end)
            output.append((color, dashed, a, b, edge_ids))
    return tuple(output)


def node_fill_color(layout: LayoutInput, node) -> str:
    """Resolve box fill by selected-start priority, then GEDCOM sex."""
    options = layout.options
    if node.is_start:
        return options.start_node_fill
    sex = (getattr(node, "sex", "U") or "U").upper()
    if sex == "F":
        return options.female_node_fill
    if sex == "M":
        return options.male_node_fill
    return options.neutral_node_fill


def _style_visible_segments(layout, geometry, segments):
    partner_keys = partnership_route_segment_keys(layout, geometry)
    grouped = {}
    for _old_color, dashed, first, second, edge_ids in segments:
        key = tuple(sorted((
            (round(first.x, 3), round(first.y, 3)),
            (round(second.x, 3), round(second.y, 3)),
        )))
        color = (layout.options.partner_edge_color if key in partner_keys
                 else layout.options.child_edge_color)
        group_key = (color, dashed, key)
        if group_key not in grouped:
            grouped[group_key] = [first, second, set()]
        grouped[group_key][2].update(edge_ids)
    return tuple(
        (color, dashed, grouped[(color, dashed, key)][0],
         grouped[(color, dashed, key)][1],
         tuple(sorted(grouped[(color, dashed, key)][2])))
        for color, dashed, key in sorted(grouped)
    )


def mrca_partner_segment_styles(layout: LayoutInput, geometry: LayoutResult):
    """Return geometric partner segments covered by common/secondary MRCA routes."""
    return frozenset(), frozenset()


def visible_route_segments(layout: LayoutInput, geometry: LayoutResult):
    """Return unique styled line segments while retaining all edge provenance.

    Layout routes stay edge-specific. A family with two parents and several
    children therefore retains every parent-child edge, while identical
    geometric portions are painted once instead of being overdrawn. Partner
    edges retain their own style and are never inferred from child routes.
    """
    if geometry.visible_segments:
        segments = _split_segments_at_partner_bounds(
            geometry.visible_segments,
            partnership_route_segment_keys(layout, geometry),
        )
        return _style_visible_segments(layout, geometry, segments)
    edges = {edge.edge_id: edge for edge in layout.edges}
    routes = {route.edge_id: route for route in geometry.routes}
    rects = dict(geometry.node_rects)
    grouped = defaultdict(set)
    points_by_key = {}
    occupied_segments = []
    last_route_conflict = {}
    parent_types = {"biological_parent_child", "adoptive_parent_child",
                    "social_parent_child"}
    parallel = layout.options.parallel_line_spacing
    reserved_vertical = []
    # Engines provide placement hints; this renderer owns visible family
    # topology so one couple receives one shared hub.

    def scope_family(scope, edge_ids):
        if scope and scope[0] == "family":
            return scope[1]
        if scope and scope[0] == "partner":
            return f"partner:{scope[1]}"
        return next((edges[edge_id].family_xref for edge_id in edge_ids
                     if edge_id in edges and edges[edge_id].family_xref), "")

    def add_segment(color, dashed, first, second, edge_ids, scope):
        a = (round(first.x, 2), round(first.y, 2))
        b = (round(second.x, 2), round(second.y, 2))
        if a == b:
            return
        # A child route may briefly follow its own couple connector when the
        # generation corridor is cramped. Coalesce the shared portion into the
        # existing partner line and draw only the part that continues beyond it.
        if scope and scope[0] == "family":
            horizontal = abs(a[1] - b[1]) < 0.05
            low, high = sorted((a[0], b[0])) if horizontal else sorted((a[1], b[1]))
            overlaps = []
            for existing_key, existing_ids in grouped.items():
                existing_scope, _color, _dashed, first_key, second_key = existing_key
                if not existing_scope or existing_scope != ("partner", scope[1]):
                    continue
                other_horizontal = abs(first_key[1] - second_key[1]) < 0.05
                if horizontal != other_horizontal:
                    continue
                same_lane = (abs(a[1] - first_key[1]) < 0.05 if horizontal
                             else abs(a[0] - first_key[0]) < 0.05)
                if not same_lane:
                    continue
                other_low, other_high = (sorted((first_key[0], second_key[0]))
                                         if horizontal else
                                         sorted((first_key[1], second_key[1])))
                start, stop = max(low, other_low), min(high, other_high)
                if stop - start <= 0.01:
                    continue
                overlaps.append((start, stop, existing_ids))
            if overlaps:
                for start, stop, existing_ids in overlaps:
                    existing_ids.update(edge_ids)
                remaining = [(low, high)]
                for start, stop, _existing_ids in sorted(overlaps):
                    next_remaining = []
                    for first_value, second_value in remaining:
                        if stop <= first_value or start >= second_value:
                            next_remaining.append((first_value, second_value))
                            continue
                        if start > first_value + 0.01:
                            next_remaining.append((first_value, start))
                        if stop < second_value - 0.01:
                            next_remaining.append((stop, second_value))
                    remaining = next_remaining
                occupied_segments.append((LayoutPoint(*a), LayoutPoint(*b),
                                          scope_family(scope, edge_ids)))
                for first_value, second_value in remaining:
                    if horizontal:
                        segment_first = LayoutPoint(first_value, a[1])
                        segment_second = LayoutPoint(second_value, a[1])
                    else:
                        segment_first = LayoutPoint(a[0], first_value)
                        segment_second = LayoutPoint(a[0], second_value)
                    add_segment(color, dashed, segment_first, segment_second,
                                edge_ids, scope)
                return
        key = (scope, color, dashed, *sorted((a, b)))
        grouped[key].update(edge_ids)
        points_by_key[key] = (LayoutPoint(*a), LayoutPoint(*b))
        occupied_segments.append((LayoutPoint(*a), LayoutPoint(*b),
                                  scope_family(scope, edge_ids)))

    # Engines choose channels and place boxes. Shared rails are reused only
    # when they are clear; otherwise the complete engine routes are retained.
    from .layout_engine import (
        _horizontal_clear, _orthogonalize, _partner_route,
        _route_around_objects,
    )

    edges_by_family = defaultdict(list)
    partner_pair_by_family = {}
    for edge in layout.edges:
        if edge.relationship_type in parent_types:
            edges_by_family[edge.family_xref or edge.edge_id].append(edge)
        elif edge.relationship_type in {"marriage", "partnership"} and edge.family_xref:
            partner_pair_by_family[edge.family_xref] = tuple(sorted((
                edge.source_xref, edge.target_xref,
            )))

    # Several GEDCOM FAM records can describe the same parental pair. Treat
    # them as one visual family unit, while retaining every underlying edge.
    parent_groups = defaultdict(list)
    family_xrefs_by_parents = defaultdict(set)
    junctions_by_parents = defaultdict(list)
    family_owner_by_edge = {}
    for family_xref, family_edges in edges_by_family.items():
        recorded_parents = {edge.source_xref for edge in family_edges}
        documented_pair = partner_pair_by_family.get(family_xref)
        # Some legacy/partial GEDCOM records expose only one parent-child edge
        # even though this same FAM record documents both spouses. Use that
        # FAM's explicit pair to form the visual family unit; do not invent a
        # second genealogical edge or its provenance.
        parents = (documented_pair if documented_pair
                   and recorded_parents.issubset(documented_pair)
                   else tuple(sorted(recorded_parents)))
        parent_groups[parents].extend(family_edges)
        owner = "couple:" + "|".join(parents)
        for edge in family_edges:
            family_owner_by_edge[edge.edge_id] = owner
        if family_xref.startswith("@"):
            family_xrefs_by_parents[parents].add(family_xref)
    for junction in geometry.family_junctions:
        junctions_by_parents[tuple(sorted(junction.parent_xrefs))].append(junction)

    # A partner edge may be repeated once per FAM record. Render it only once
    # for the pair and attach all partner edge IDs as provenance.
    partner_groups = defaultdict(list)
    for edge in layout.edges:
        if edge.relationship_type in {"marriage", "partnership"}:
            pair = tuple(sorted((edge.source_xref, edge.target_xref)))
            partner_groups[pair].append(edge)
    rendered_partner_ids = set()
    partner_route_by_pair = {}

    # Keep vertical trunks from unrelated branches apart. Retain partner
    # connector tracks: they are real occupied channels that family trunks
    # must route around.
    parallel = layout.options.parallel_line_spacing

    def point_on_person_border(point):
        return any(
            ((abs(point.x - rect.x) < 0.03
              or abs(point.x - rect.x - rect.width) < 0.03)
             and rect.y - 0.03 <= point.y <= rect.y + rect.height + 0.03)
            or ((abs(point.y - rect.y) < 0.03
                 or abs(point.y - rect.y - rect.height) < 0.03)
                and rect.x - 0.03 <= point.x <= rect.x + rect.width + 0.03)
            for rect in rects.values()
        )

    def path_clears_person_boxes(points, ignored=(), clearance=None,
                                relaxed_clearance_ids=()):
        """Reject route segments that enter a person box or its clear zone."""
        ignored = set(ignored)
        relaxed = set(relaxed_clearance_ids)
        margin = (layout.options.vertical_object_clearance
                  if clearance is None else clearance)
        for first, second in zip(points, points[1:]):
            for xref, rect in rects.items():
                if xref in ignored:
                    continue
                box_margin = 0.0 if xref in relaxed else margin
                left, right = rect.x - box_margin, rect.x + rect.width + box_margin
                top, bottom = rect.y - box_margin, rect.y + rect.height + box_margin
                if abs(first.x - second.x) < 0.05:
                    low, high = sorted((first.y, second.y))
                    if left < first.x < right and max(low, top) < min(high, bottom):
                        return False
                elif abs(first.y - second.y) < 0.05:
                    low, high = sorted((first.x, second.x))
                    if top < first.y < bottom and max(low, left) < min(high, right):
                        return False
                else:
                    return False
        return True

    def path_conflicts_with_existing(points, family_xref,
                                     allowed_junctions=()):
        """Reject unconnected crossings and close parallel tracks."""
        allowed = {(round(point.x, 2), round(point.y, 2))
                   for point in allowed_junctions}

        for first, second in zip(points, points[1:]):
            for other_first, other_second, other_family in occupied_segments:
                if other_family and other_family == family_xref:
                    continue
                own_partner = other_family == f"partner:{family_xref}"
                first_horizontal = abs(first.y - second.y) < 0.05
                other_horizontal = abs(other_first.y - other_second.y) < 0.05
                if first_horizontal == other_horizontal:
                    if first_horizontal:
                        overlap_left = max(min(first.x, second.x),
                                           min(other_first.x, other_second.x))
                        overlap_right = min(max(first.x, second.x),
                                            max(other_first.x, other_second.x))
                        overlap = overlap_right - overlap_left
                        if (abs(first.y - other_first.y)
                                < max(0.01, parallel - 0.01)
                                and overlap > 0.01):
                            # The couple connector is the parent stem for this
                            # family. A child route may share any portion of
                            # that same connector; add_segment() coalesces the
                            # overlap and preserves both edge provenances.
                            if own_partner:
                                continue
                            last_route_conflict[family_xref] = (
                                "horizontal", other_family, first, second,
                                other_first, other_second,
                            )
                            return True
                    else:
                        overlap_low = max(min(first.y, second.y),
                                          min(other_first.y, other_second.y))
                        overlap_high = min(max(first.y, second.y),
                                           max(other_first.y, other_second.y))
                        overlap = overlap_high - overlap_low
                        if (abs(first.x - other_first.x)
                                < max(0.01, parallel - 0.01)
                                and overlap > 0.01):
                            if own_partner:
                                continue
                        last_route_conflict[family_xref] = (
                            "vertical", other_family, first, second,
                            other_first, other_second,
                        )
                        return True
                    continue
                horizontal = (first, second) if first_horizontal else (other_first, other_second)
                vertical = (other_first, other_second) if first_horizontal else (first, second)
                crossing = LayoutPoint(vertical[0].x, horizontal[0].y)
                if own_partner and (round(crossing.x, 2),
                                    round(crossing.y, 2)) in allowed:
                    continue
                intersects = (
                    min(horizontal[0].x, horizontal[1].x) - 0.01
                    <= crossing.x <= max(horizontal[0].x, horizontal[1].x) + 0.01
                    and min(vertical[0].y, vertical[1].y) - 0.01
                    <= crossing.y <= max(vertical[0].y, vertical[1].y) + 0.01
                )
                if not intersects or point_on_person_border(crossing):
                    continue
                # Perpendicular intersections are crossings, not shared
                # family branches. Occupied segments are stored individually,
                # so a bend endpoint cannot be distinguished from a true route
                # endpoint here. The explicit family hub owns real branches;
                # allowing the crossing keeps unrelated line ends from being
                # mistaken for parent-child connections.
        return False

    def parallel_overlap_with_existing(points, family_xref):
        """Detect coincident/too-close parallel tracks; crossings are distinct."""
        min_gap = max(0.01, parallel - 0.01)
        for first, second in zip(points, points[1:]):
            horizontal = abs(first.y - second.y) < 0.05
            for other_first, other_second, owner in occupied_segments:
                if owner and owner == family_xref:
                    continue
                other_horizontal = abs(other_first.y - other_second.y) < 0.05
                if horizontal != other_horizontal:
                    continue
                if horizontal:
                    overlaps = (min(max(first.x, second.x),
                                    max(other_first.x, other_second.x))
                                > max(min(first.x, second.x),
                                      min(other_first.x, other_second.x)) + 0.01)
                    too_close = abs(first.y - other_first.y) < min_gap
                else:
                    overlaps = (min(max(first.y, second.y),
                                    max(other_first.y, other_second.y))
                                > max(min(first.y, second.y),
                                      min(other_first.y, other_second.y)) + 0.01)
                    too_close = abs(first.x - other_first.x) < min_gap
                if overlaps and too_close:
                    return True
        return False

    def route_around_existing_lines(start, end, family_xref, ignored,
                                    relaxed_clearance_ids=(),
                                    allowed_junctions=(),
                                    clearance_override=None):
        """Route around people; perpendicular line crossings remain legal.

        Parallel overlap and false T-junctions are rejected by
        ``path_conflicts_with_existing`` after pathfinding. Turning every
        existing line into a rectangular obstacle incorrectly forbade legal
        crossings and made dense family graphs appear unroutable.
        """
        routing_rects = dict(rects)
        relaxed = set(relaxed_clearance_ids)
        route_clearance = (layout.options.vertical_object_clearance
                           if clearance_override is None
                           else max(0.0, clearance_override))
        route = _route_around_objects(
            start, end, routing_rects, ignored,
            route_clearance,
            relaxed_clearance_ids=relaxed,
        )
        # If the shortest box-clear route overlaps parallel tracks, add only
        # those tracks as temporary obstacles and retry. Perpendicular
        # crossings stay legal, while required line spacing remains enforced.
        # The route search may legally run exactly on an obstacle boundary.
        # Reserve the full configured spacing on each side, plus a small
        # margin, so the resulting track is not rejected again by the final
        # parallel-distance check.
        half_gap = max(1.0, parallel + 0.5)
        for attempt in range(3):
            if not path_conflicts_with_existing(
                    route, family_xref, allowed_junctions):
                return route
            route_left = min(point.x for point in route) - parallel
            route_right = max(point.x for point in route) + parallel
            route_top = min(point.y for point in route) - parallel
            route_bottom = max(point.y for point in route) + parallel
            added = 0
            for index, (first, second, owner) in enumerate(occupied_segments):
                if owner and owner in {family_xref, f"partner:{family_xref}"}:
                    continue
                if (max(first.x, second.x) < route_left
                        or min(first.x, second.x) > route_right
                        or max(first.y, second.y) < route_top
                        or min(first.y, second.y) > route_bottom):
                    continue
                horizontal = abs(first.y - second.y) < 0.05
                conflicts = False
                for route_first, route_second in zip(route, route[1:]):
                    route_horizontal = abs(route_first.y - route_second.y) < 0.05
                    if horizontal != route_horizontal:
                        continue
                    if horizontal:
                        overlaps = (
                            min(max(route_first.x, route_second.x),
                                max(first.x, second.x))
                            > max(min(route_first.x, route_second.x),
                                  min(first.x, second.x)) + 0.01
                        )
                        conflicts = (overlaps and
                                     abs(route_first.y - first.y)
                                     < max(0.01, parallel - 0.01))
                    else:
                        overlaps = (
                            min(max(route_first.y, route_second.y),
                                max(first.y, second.y))
                            > max(min(route_first.y, route_second.y),
                                  min(first.y, second.y)) + 0.01
                        )
                        conflicts = (overlaps and
                                     abs(route_first.x - first.x)
                                     < max(0.01, parallel - 0.01))
                    if conflicts:
                        break
                if not conflicts:
                    continue
                obstacle_id = f"__parallel_route_obstacle_{attempt}_{index}"
                if horizontal:
                    obstacle = LayoutRect(
                        min(first.x, second.x), first.y - half_gap,
                        max(0.5, abs(first.x - second.x)), 2.0 * half_gap,
                    )
                else:
                    obstacle = LayoutRect(
                        first.x - half_gap, min(first.y, second.y),
                        2.0 * half_gap, max(0.5, abs(first.y - second.y)),
                    )
                routing_rects[obstacle_id] = obstacle
                relaxed.add(obstacle_id)
                added += 1
            if not added:
                break
            route = _route_around_objects(
                start, end, routing_rects, ignored,
                route_clearance,
                relaxed_clearance_ids=relaxed,
            )
        return route

    # Engine routes for different unions were previously drawn verbatim. If
    # one person has several partners, Graphviz/AhnenImplex can assign two
    # distinct unions the same side port and overlapping corridor. Route the
    # unions in stable order and treat each accepted path as occupied, just as
    # we do for parent-child family routes. The visible and child-junction
    # routes must be the same path.
    for pair, partner_edges in sorted(partner_groups.items()):
        representative = min(partner_edges, key=lambda edge: (
            edge.relationship_type != "marriage", edge.edge_id
        ))
        source_route = routes.get(representative.edge_id)
        if source_route is None or len(source_route.points) < 2:
            continue
        owner = "couple:" + "|".join(pair)
        points = source_route.points
        if path_conflicts_with_existing(points, owner):
            start, end = points[0], points[-1]
            rerouted = ()
            try:
                rerouted = tuple(route_around_existing_lines(
                    start, end, owner, set(pair),
                    relaxed_clearance_ids=pair,
                ))
            except RuntimeError:
                pass
            if rerouted and not path_conflicts_with_existing(rerouted, owner):
                points = rerouted
            else:
                # A path can begin exactly on an already occupied channel;
                # in that case the visibility grid treats its start as sealed.
                # Rebuild the partner path from alternate side stubs, moving
                # each endpoint outward in parallel-spacing increments.
                # This is still a partner edge between the same two boxes.
                clearance = layout.options.vertical_object_clearance
                spacing = max(layout.options.parallel_line_spacing, 1.0)
                candidate_offsets = [(clearance + step * spacing,
                                      clearance + step * spacing)
                                     for step in range(1, 9)]
                candidate_offsets.extend(
                    (clearance + step * spacing, clearance)
                    for step in range(1, 9)
                )
                candidate_offsets.extend(
                    (clearance, clearance + step * spacing)
                    for step in range(1, 9)
                )
                for first_offset, second_offset in candidate_offsets:
                    try:
                        candidate = _partner_route(
                            representative,
                            rects,
                            clearance,
                            {
                                pair[0]: first_offset,
                                pair[1]: second_offset,
                            },
                        )
                    except RuntimeError:
                        continue
                    if not path_conflicts_with_existing(candidate, owner):
                        points = tuple(candidate)
                        break
                else:
                    # Rendering must not abort the whole preview because an
                    # exceptionally dense component has no free partner
                    # channel. Keep the engine's connected route as a
                    # last-resort display; all children still use this same
                    # visible connector as their family anchor.
                    points = source_route.points
        route = type(source_route)(representative.edge_id, tuple(points))
        partner_route_by_pair[pair] = route
        dashed = (representative.relationship_type == "partnership"
                  and layout.options.dash_unmarried_partnerships)
        edge_ids = tuple(sorted(edge.edge_id for edge in partner_edges))
        rendered_partner_ids.update(edge_ids)
        for first, second in zip(route.points, route.points[1:]):
            add_segment("#7b5aa6", dashed, first, second, edge_ids,
                        ("partner", owner))
            if abs(first.x - second.x) < 0.05 and abs(first.y - second.y) > 0.05:
                reserved_vertical.append((
                    first.x, min(first.y, second.y), max(first.y, second.y),
                    owner,
                ))

    # A family is drawn as a shared parent stem, one child rail and separate
    # child entries. When a documented couple exists, the stem branches from
    # its partner connector; a single-parent family starts at that parent's
    # bottom port.
    consumed_parent_edges = set()
    ordered_parent_groups = sorted(
        parent_groups.items(),
        key=lambda item: (len(item[0]) != 1, item[0]),
    )
    for parent_tuple, family_edges in ordered_parent_groups:
        family_owner = "couple:" + "|".join(parent_tuple)
        family_xrefs = family_xrefs_by_parents.get(parent_tuple, set())
        candidates = junctions_by_parents.get(parent_tuple, ())
        junction = min(candidates, key=lambda item: item.family_xref) if candidates else None
        inferred_junction = junction is None
        parents = {edge.source_xref for edge in family_edges}
        children = {edge.target_xref for edge in family_edges}
        if len(parents) not in {1, 2} or not children:
            continue
        parent_ids = tuple(sorted(edge.edge_id for edge in family_edges))
        parent_rects = [rects[xref] for xref in parents]
        if len(parents) == 1:
            parent = parent_rects[0]
            anchor = LayoutPoint(parent.x + parent.width / 2.0,
                                 parent.y + parent.height)
            anchor_options = [anchor]
        else:
            # Use exactly the representative route already painted for this
            # couple. Selecting an arbitrary FAM-specific partner edge here
            # could attach the children to an invisible duplicate union line.
            partner_route = partner_route_by_pair.get(tuple(sorted(parents)))
            if partner_route is None:
                anchor = LayoutPoint(
                    sum(rect.x + rect.width / 2.0 for rect in parent_rects) / 2.0,
                    sum(rect.y + rect.height / 2.0 for rect in parent_rects) / 2.0,
                )
                anchor_options = [anchor]
            else:
                left_parent, right_parent = sorted(
                    parent_rects, key=lambda rect: rect.x + rect.width / 2.0
                )
                expected_x = ((left_parent.x + left_parent.width) + right_parent.x) / 2.0
                expected_y = sum(rect.y + rect.height / 2.0
                                 for rect in parent_rects) / 2.0
                clear_candidates = []
                for first, second in zip(partner_route.points,
                                         partner_route.points[1:]):
                    midpoint = LayoutPoint((first.x + second.x) / 2.0,
                                           (first.y + second.y) / 2.0)
                    inside_box = any(
                        rect.x + 0.01 < midpoint.x < rect.x + rect.width - 0.01
                        and rect.y + 0.01 < midpoint.y < rect.y + rect.height - 0.01
                        for rect in rects.values()
                    )
                    if inside_box:
                        continue
                    length = abs(first.x - second.x) + abs(first.y - second.y)
                    clear_candidates.append((
                        # A branch should leave the horizontal couple link.
                        # Choosing a point on a vertical spouse detour made
                        # the child trunk reuse that detour and look like a
                        # doubled/overlapping connection.
                        0 if abs(first.y - second.y) < 0.05 else 1,
                        abs(midpoint.x - expected_x) + abs(midpoint.y - expected_y),
                        -length, midpoint,
                    ))
                if clear_candidates:
                    anchor_options = [item[3] for item in sorted(
                        clear_candidates, key=lambda candidate: candidate[:3]
                    )]
                    anchor = min(clear_candidates,
                                 key=lambda candidate: candidate[:3])[3]
                else:
                    anchor = LayoutPoint(expected_x, expected_y)
                    anchor_options = [anchor]
        if junction is None:
            # Some layout engines/legacy inputs do not provide a family hub.
            # Reconstruct only the visual junction from the existing pair and
            # child boxes; this does not add or alter genealogical edges.
            parent_bottom_hint = max(
                rects[xref].y + rects[xref].height for xref in parents
            )
            child_top_hint = min(rects[xref].y for xref in children)
            # Keep the family grouped even if the nominal clearance cannot
            # fit into this generation gap. Dropping it here would let each
            # parent-child edge fall through to its independent engine route.
            inferred_y = (parent_bottom_hint + child_top_hint) / 2.0
            junction = LayoutFamilyJunction(
                min(family_xrefs, default=""), "biological_parent_child",
                LayoutPoint(sum(rect.x + rect.width / 2.0 for rect in parent_rects)
                            / len(parent_rects), inferred_y),
                inferred_y, tuple(sorted(parents)), tuple(sorted(children)), False,
            )
        rail_y = junction.child_lane_y
        family_scope = ("family", family_owner)
        clearance = layout.options.vertical_object_clearance
        child_rects = [rects[xref] for xref in children]
        child_entry_hints = {}
        if inferred_junction:
            # Preserve an engine-selected side port when a legacy layout has
            # no explicit family hub. This is still routed from the shared
            # couple hub, but avoids discarding a deliberate box entry.
            for edge in family_edges:
                route = routes.get(edge.edge_id)
                rect = rects.get(edge.target_xref)
                if route is None or rect is None or not route.points:
                    continue
                endpoint = route.points[-1]
                if ((abs(endpoint.x - rect.x) < 0.03
                     or abs(endpoint.x - rect.x - rect.width) < 0.03)
                        and rect.y + 0.03 < endpoint.y
                        < rect.y + rect.height - 0.03):
                    child_entry_hints.setdefault(edge.target_xref, endpoint)

        def child_entry(child):
            rect = rects[child]
            return child_entry_hints.get(
                child, LayoutPoint(rect.x + rect.width / 2.0, rect.y)
            )
        child_xs = sorted(rect.x + rect.width / 2.0 for rect in child_rects)
        parent_bottom = max(rect.y + rect.height for rect in parent_rects)
        child_top = min(rect.y for rect in child_rects)
        rail_low = parent_bottom + clearance
        rail_high = child_top - clearance
        rail_y = min(max(junction.child_lane_y, rail_low), rail_high)
        if len(parents) == 2 and partner_route is not None:
            # Choose a real point on the couple connector whose first
            # downward channel is not already occupied by another family.
            # Always using the geometric midpoint made several nearby couples
            # leave through the same vertical track in dense generations.
            parent_bottom_for_anchor = max(
                rects[xref].y + rects[xref].height for xref in parents
            )
            anchor_floor = parent_bottom_for_anchor + clearance + 0.1
            anchor_candidates = []
            for first, second in zip(partner_route.points,
                                     partner_route.points[1:]):
                if abs(first.y - second.y) >= 0.05 or abs(first.x - second.x) < 0.05:
                    continue
                left, right = sorted((first.x, second.x))
                # Include the connector ends. In narrow partner links every
                # interior point can lie within the clearance of a different
                # couple's vertical route; choosing the closest interior
                # point then makes both family exits appear to share a node.
                for fraction in (0.0, 0.2, 0.35, 0.5, 0.65, 0.8, 1.0):
                    point = LayoutPoint(left + (right - left) * fraction,
                                        first.y)
                    inside_box = any(
                        rect.x + 0.01 < point.x < rect.x + rect.width - 0.01
                        and rect.y + 0.01 < point.y < rect.y + rect.height - 0.01
                        for rect in rects.values()
                    )
                    if inside_box:
                        continue
                    down = (point, LayoutPoint(point.x, anchor_floor))
                    conflict = parallel_overlap_with_existing(
                        down, family_owner
                    )
                    anchor_candidates.append((
                        conflict,
                        abs(point.x - anchor.x),
                        point.x,
                        point,
                    ))
            if anchor_candidates:
                anchor = min(anchor_candidates,
                             key=lambda item: item[:3])[3]
        rail_left = min([anchor.x, *child_xs])
        rail_right = max([anchor.x, *child_xs])
        # Graphviz's invisible junctions can share a y-coordinate even when
        # their visible buses belong to different couples. Reallocate the
        # rendered hub within the actual generation gap before routing any
        # legs, so separate family outputs never inherit a colliding lane.
        lane_gap = max(1.0, parallel)
        rail_candidates = {rail_y}
        if rail_low <= rail_high:
            rail_candidates.update((rail_low, rail_high))
            for first, second, _owner in occupied_segments:
                if abs(first.y - second.y) >= 0.05:
                    continue
                left, right = sorted((first.x, second.x))
                if min(rail_right, right) <= max(rail_left, left) + 0.01:
                    continue
                step_count = int((rail_high - rail_low) / lane_gap) + 1
                for offset in range(1, step_count + 1):
                    rail_candidates.add(first.y - offset * lane_gap)
                    rail_candidates.add(first.y + offset * lane_gap)
        usable_rails = [candidate for candidate in rail_candidates
                        if rail_low <= candidate <= rail_high
                        and _horizontal_clear(candidate, rail_left, rail_right,
                                              rects, set(), clearance)
                        and not parallel_overlap_with_existing(
                            (LayoutPoint(rail_left, candidate),
                             LayoutPoint(rail_right, candidate)), family_owner)]
        if usable_rails:
            rail_y = min(usable_rails, key=lambda candidate: (
                abs(candidate - junction.child_lane_y), candidate
            ))

        # A child bus must leave the couple connector vertically before it
        # travels sideways. If the allocated child rail is on the same y as
        # the partner connector, a child left of the hub reuses the partner
        # line and creates a second apparent junction at a spouse port.
        # Keep the family marker on the couple connector and place the child
        # bus a short distance below it; the existing clearance and collision
        # checks below still decide whether that lane is usable.
        family_exit_drop = max(1.0, min(parallel, 8.0))
        first_downward_rail = anchor.y + family_exit_drop
        if rail_y < first_downward_rail - 0.01:
            lane_step = max(1.0, parallel)
            downward_rails = {first_downward_rail, rail_high}
            lane_y = first_downward_rail + lane_step
            while lane_y <= rail_high + 0.01:
                downward_rails.add(lane_y)
                lane_y += lane_step
            for first, second, _owner in occupied_segments:
                if abs(first.y - second.y) >= 0.05:
                    continue
                downward_rails.update((first.y - lane_step,
                                       first.y + lane_step))
            usable_downward_rails = [
                candidate for candidate in downward_rails
                if first_downward_rail - 0.01 <= candidate <= rail_high
                and _horizontal_clear(candidate, rail_left, rail_right,
                                      rects, set(), clearance)
                and not parallel_overlap_with_existing(
                    (LayoutPoint(rail_left, candidate),
                     LayoutPoint(rail_right, candidate)), family_owner)
            ]
            rail_y = (min(usable_downward_rails,
                          key=lambda candidate: (
                              abs(candidate - first_downward_rail), candidate
                          ))
                      if usable_downward_rails else first_downward_rail)

        def emit_collision_avoiding_detours():
            """Keep one couple exit and one shared junction in fallback routes."""
            nonlocal rail_y
            step = max(1.0, parallel, clearance, 8.0)
            selected_hub = None
            trunk_path = ()
            selected_anchor = None
            selected_rail = rail_y
            for candidate_anchor in anchor_options:
                relevant_tracks = [track for track in reserved_vertical
                                   if track[3] != family_owner
                                   and min(max(candidate_anchor.y, rail_y), track[2])
                                       > max(min(candidate_anchor.y, rail_y), track[1]) + 0.01]
                max_offset = len(relevant_tracks) + 2
                hub_candidates = [candidate_anchor.x]
                for offset in range(1, max_offset + 1):
                    hub_candidates.extend((candidate_anchor.x - offset * step,
                                           candidate_anchor.x + offset * step))
                for hub_x in hub_candidates:
                    if not 0.0 <= hub_x <= geometry.canvas_width:
                        continue
                    candidate_hub = LayoutPoint(hub_x, rail_y)
                    try:
                        candidate_path = route_around_existing_lines(
                            candidate_anchor, candidate_hub, family_owner, set(),
                            relaxed_clearance_ids=parents,
                            allowed_junctions=(candidate_anchor, candidate_hub),
                        )
                    except RuntimeError:
                        continue
                    if path_conflicts_with_existing(
                            candidate_path, family_owner,
                            (candidate_anchor, candidate_hub)):
                        continue
                    selected_anchor = candidate_anchor
                    selected_hub, trunk_path = candidate_hub, candidate_path
                    break
                if selected_hub is not None:
                    break
            if selected_hub is None:
                # If the configured clearance leaves no free track, retain
                # the one-couple/one-hub topology with a zero-clearance route
                # around actual boxes. This is preferable to aborting or
                # reverting to separate edge-specific exits.
                rail_candidates = {rail_y}
                rail_min = parent_bottom + 0.1
                rail_max = child_top - 0.1
                if rail_min <= rail_max:
                    rail_candidates.update((rail_min, rail_max))
                    for first, second, owner in occupied_segments:
                        if owner == family_owner or abs(first.y - second.y) >= 0.05:
                            continue
                        if min(rail_right, max(first.x, second.x)) <= max(
                                rail_left, min(first.x, second.x)) + 0.01:
                            continue
                        rail_candidates.update((
                            first.y - parallel - 0.5,
                            first.y + parallel + 0.5,
                        ))
                    rail_candidates = {
                        candidate for candidate in rail_candidates
                        if rail_min <= candidate <= rail_max
                    }
                ordered_rails = sorted(
                    rail_candidates,
                    key=lambda candidate: (abs(candidate - rail_y), candidate),
                )
                for candidate_anchor in anchor_options:
                    for candidate_rail in ordered_rails:
                        if candidate_rail < candidate_anchor.y + family_exit_drop:
                            continue
                        relevant_tracks = [track for track in reserved_vertical
                                           if track[3] != family_owner
                                           and min(max(candidate_anchor.y, candidate_rail), track[2])
                                               > max(min(candidate_anchor.y, candidate_rail), track[1]) + 0.01]
                        max_offset = len(relevant_tracks) + 2
                        hub_xs = [candidate_anchor.x]
                        for offset in range(1, max_offset + 1):
                            hub_xs.extend((candidate_anchor.x - offset * step,
                                           candidate_anchor.x + offset * step))
                        for hub_x in hub_xs:
                            if not 0.0 <= hub_x <= geometry.canvas_width:
                                continue
                            candidate_hub = LayoutPoint(hub_x, candidate_rail)
                            try:
                                candidate_path = route_around_existing_lines(
                                    candidate_anchor, candidate_hub, family_owner, set(),
                                    relaxed_clearance_ids=parents,
                                    allowed_junctions=(candidate_anchor, candidate_hub),
                                    clearance_override=0.0,
                                )
                            except RuntimeError:
                                candidate_path = ()
                            candidates_to_check = [candidate_path] if candidate_path else []
                            # The visibility-grid search can be sealed by a
                            # dense set of line obstacles even when the couple
                            # has a clear downward throat between its boxes.
                            # Try that deterministic throat first, then move
                            # laterally only below the parent boxes.
                            safe_step = max(parallel + 0.5, 1.0)
                            safe_y_values = {
                                parent_bottom + clearance + 0.1,
                                parent_bottom + 0.1,
                            }
                            safe_y = parent_bottom + safe_step
                            while safe_y < candidate_rail - 0.01:
                                safe_y_values.add(safe_y)
                                safe_y += safe_step
                            for line_start, line_end, owner in occupied_segments:
                                if (owner == family_owner
                                        or abs(line_start.y - line_end.y) >= 0.05):
                                    continue
                                if max(line_start.x, line_end.x) < min(
                                        candidate_anchor.x, hub_x) or min(
                                        line_start.x, line_end.x) > max(
                                            candidate_anchor.x, hub_x):
                                    continue
                                safe_y_values.update((
                                    line_start.y - safe_step,
                                    line_start.y + safe_step,
                                ))
                            safe_y_values = sorted(
                                (y for y in safe_y_values
                                 if candidate_anchor.y < y <= candidate_rail),
                                key=lambda y: (abs(y - (parent_bottom + clearance)), y),
                            )
                            for safe_y in safe_y_values:
                                manual = _orthogonalize((
                                    candidate_anchor,
                                    LayoutPoint(candidate_anchor.x, safe_y),
                                    LayoutPoint(hub_x, safe_y),
                                    candidate_hub,
                                ))
                                if manual not in candidates_to_check:
                                    candidates_to_check.append(manual)
                            for checked_path in candidates_to_check:
                                if (path_conflicts_with_existing(
                                        checked_path, family_owner,
                                        (candidate_anchor, candidate_hub))
                                        or not path_clears_person_boxes(
                                            checked_path,
                                            relaxed_clearance_ids=parents,
                                            clearance=0.0)):
                                    continue
                                selected_anchor = candidate_anchor
                                selected_hub, trunk_path = candidate_hub, checked_path
                                selected_rail = candidate_rail
                                break
                            if selected_hub is not None:
                                break
                        if selected_hub is not None:
                            break
                    if selected_hub is not None:
                        break
                if selected_hub is None:
                    # The layout can leave no legal lower trunk channel even
                    # after trying all generation lanes. Put the single
                    # family hub directly on the visible couple connector;
                    # all child routes still start there. This preserves the
                    # one-output/one-hub topology without inventing separate
                    # parent exits or drawing through a person box.
                    selected_anchor = anchor_options[0]
                    selected_hub = selected_anchor
                    trunk_path = ()
                    selected_rail = selected_anchor.y
            anchor = selected_anchor
            hub = selected_hub
            rail_y = selected_rail

            for first, second in zip(trunk_path, trunk_path[1:]):
                add_segment("#607487", False, first, second,
                            parent_ids, family_scope)
                if abs(first.x - second.x) < 0.05 and abs(first.y - second.y) > 0.05:
                    reserved_vertical.append((
                        first.x, min(first.y, second.y), max(first.y, second.y),
                        family_owner,
                    ))

            # Every child branch starts at the same family hub. This avoids
            # the former fallback that emitted a separate couple-to-child path
            # for each child, creating multiple exits and apparent parentage.
            for child in sorted(children):
                child_rect = rects[child]
                target = child_entry(child)
                try:
                    branch = route_around_existing_lines(
                        hub, target, family_owner, {child},
                        relaxed_clearance_ids=parents,
                        allowed_junctions=(hub,),
                    )
                except RuntimeError:
                    branch = ()
                if (not branch or path_conflicts_with_existing(
                        branch, family_owner, (hub,))):
                    # Try short, explicit orthogonal variants in the free
                    # generation gap. This preserves the one-hub family
                    # topology while separating parallel exits from other
                    # couples. Perpendicular interior crossings remain valid.
                    center_x = target.x
                    port_step = max(parallel, clearance, 8.0)
                    inset = min(max(1.0, clearance / 2.0), child_rect.width / 4.0)
                    ports = [center_x]
                    port_count = int(max(0.0, child_rect.width / 2.0 - inset)
                                     / port_step)
                    for offset in range(1, port_count + 1):
                        ports.extend((center_x - offset * port_step,
                                      center_x + offset * port_step))
                    ports = [x for x in ports
                             if child_rect.x + inset <= x
                             <= child_rect.x + child_rect.width - inset]
                    lower = max(
                        max(rects[xref].y + rects[xref].height for xref in parents)
                        + clearance + 0.1,
                        hub.y + 0.1,
                    )
                    upper = child_rect.y - clearance - 0.1
                    lanes = {rail_y, lower, upper}
                    for first, second, owner in occupied_segments:
                        if (owner != family_owner
                                and abs(first.y - second.y) < 0.05
                                and min(max(first.x, second.x), max(hub.x, center_x))
                                    > max(min(first.x, second.x), min(hub.x, center_x))):
                            lane_steps = int(max(0.0, upper - lower)
                                             / max(port_step, 1.0)) + 1
                            for offset in range(1, lane_steps + 1):
                                lanes.update((first.y - offset * port_step,
                                              first.y + offset * port_step))
                    lanes = sorted((y for y in lanes if lower <= y <= upper),
                                   key=lambda y: (abs(y - rail_y), y))
                    box_clear_candidates = 0
                    line_conflict_candidates = 0
                    branch = ()
                    for lane_y in lanes:
                        for port_x in ports:
                            candidate = _orthogonalize((
                                hub, LayoutPoint(hub.x, lane_y),
                                LayoutPoint(port_x, lane_y),
                                LayoutPoint(port_x, child_rect.y),
                            ))
                            if not path_clears_person_boxes(
                                    candidate, {child},
                                    relaxed_clearance_ids=parents):
                                continue
                            box_clear_candidates += 1
                            if path_conflicts_with_existing(
                                    candidate, family_owner, (hub,)):
                                line_conflict_candidates += 1
                                continue
                            else:
                                branch = candidate
                                break
                        if branch:
                            break
                    if not branch:
                        for port_x in ports[:5]:
                            alternate_target = LayoutPoint(port_x, child_rect.y)
                            try:
                                candidate = route_around_existing_lines(
                                    hub, alternate_target,
                                    family_owner, {child},
                                    relaxed_clearance_ids=parents,
                                    allowed_junctions=(hub,),
                                )
                            except RuntimeError:
                                continue
                            if not path_conflicts_with_existing(
                                    candidate, family_owner, (hub,)):
                                branch = candidate
                                break
                if not branch:
                    # Top entry is preferred, but a blocked cohort corridor
                    # may leave no clear vertical port. Probe several legal
                    # side ports and route to the box boundary itself.
                    side_inset = min(max(1.0, clearance / 2.0),
                                     child_rect.height / 4.0)
                    side_ys = sorted({
                        child_rect.y + side_inset,
                        child_rect.y + child_rect.height / 2.0,
                        child_rect.y + child_rect.height - side_inset,
                    })
                    side_ports = [LayoutPoint(side_x, side_y)
                                  for side_x in (child_rect.x,
                                                 child_rect.x + child_rect.width)
                                  for side_y in side_ys]
                    for alternate_target in side_ports:
                        try:
                            candidate = route_around_existing_lines(
                                hub, alternate_target, family_owner, {child},
                                relaxed_clearance_ids=parents,
                                allowed_junctions=(hub,),
                            )
                        except RuntimeError:
                            continue
                        if (not path_conflicts_with_existing(
                                candidate, family_owner, (hub,))
                                and path_clears_person_boxes(
                                    candidate, {child},
                                    relaxed_clearance_ids=parents)):
                            branch = candidate
                            break
                if not branch:
                    # Use zero padding only as the final fallback. The route
                    # still avoids person interiors and starts at the shared
                    # couple hub, but may pass closer to other boxes/lines.
                    # It must never turn back into independent parent exits.
                    targets = (
                        LayoutPoint(child_rect.x + child_rect.width / 2.0,
                                    child_rect.y),
                        LayoutPoint(child_rect.x,
                                    child_rect.y + child_rect.height / 2.0),
                        LayoutPoint(child_rect.x + child_rect.width,
                                    child_rect.y + child_rect.height / 2.0),
                    )
                    for target in targets:
                        try:
                            candidate = route_around_existing_lines(
                                hub, target, family_owner, {child},
                                relaxed_clearance_ids=parents,
                                allowed_junctions=(hub,),
                                clearance_override=0.0,
                            )
                        except RuntimeError:
                            continue
                        if path_clears_person_boxes(
                                candidate, {child}, clearance=0.0,
                                relaxed_clearance_ids=parents) and not path_conflicts_with_existing(
                                    candidate, family_owner, (hub,)):
                            branch = candidate
                            break
                if not branch or path_conflicts_with_existing(
                        branch, family_owner, (hub,)):
                    raise RuntimeError(
                        tr('Der Kinderabzweig kollidiert mit einer anderen Route ({0}, {1}; freie Boxkanäle: {2}, Linienkonflikte: {3}; letzter Linienkonflikt: {4}).', f'{family_owner}', f'{child}', f'{box_clear_candidates}', f'{line_conflict_candidates}', f'{last_route_conflict.get(family_owner)}')
                    )
                edge_ids = tuple(sorted(
                    edge.edge_id for edge in family_edges
                    if edge.target_xref == child
                ))
                for first, second in zip(branch, branch[1:]):
                    add_segment("#607487", False, first, second,
                                edge_ids, family_scope)
                    if abs(first.x - second.x) < 0.05 and abs(first.y - second.y) > 0.05:
                        reserved_vertical.append((
                            first.x, min(first.y, second.y), max(first.y, second.y),
                            family_owner,
                        ))

        parent_bottom = max(rect.y + rect.height for rect in parent_rects)
        child_top = min(rect.y for rect in child_rects)
        rail_in_generation_gap = (
            parent_bottom + clearance <= rail_y <= child_top - clearance
        )
        rail_clear = _horizontal_clear(
            rail_y, rail_left, rail_right,
            rects, set(), clearance,
        ) and rail_in_generation_gap and not junction.child_lane_blocked
        if not rail_clear:
            emit_collision_avoiding_detours()
            consumed_parent_edges.update(parent_ids)
            continue
        anchor_x, anchor_y = anchor.x, anchor.y
        step = max(parallel, 4.0)
        candidates = [anchor_x]
        relevant_tracks = [
            track for track in reserved_vertical
            if track[3] != family_owner
            and min(max(anchor_y, rail_y), track[2])
                > max(min(anchor_y, rail_y), track[1]) + 0.01
        ]
        # Only the tracks whose vertical interval overlaps this trunk can
        # constrain its x channel. Searching one slot beyond their count is
        # sufficient to find a free neighboring lane without quadratic
        # scans across the entire canvas.
        max_offset = len(relevant_tracks) + 1 if parallel > 0 else 0
        for offset in range(1, max_offset + 1):
            candidates.extend((anchor_x - offset * step,
                               anchor_x + offset * step))

        def clear_segment(first, second):
            for xref, rect in rects.items():
                padding = 0.0 if xref in parents else clearance
                left, right = rect.x - padding, rect.x + rect.width + padding
                top, bottom = rect.y - padding, rect.y + rect.height + padding
                if abs(first.x - second.x) < 0.05:
                    if left < first.x < right and max(min(first.y, second.y), top) < min(max(first.y, second.y), bottom):
                        return False
                elif abs(first.y - second.y) < 0.05:
                    if top < first.y < bottom and max(min(first.x, second.x), left) < min(max(first.x, second.x), right):
                        return False
                else:
                    return False
            return True

        selected_x = None
        for candidate_x in candidates:
            if (not clear_segment(anchor, LayoutPoint(candidate_x, anchor_y))
                    or not clear_segment(LayoutPoint(candidate_x, anchor_y),
                                         LayoutPoint(candidate_x, rail_y))):
                continue
            bus_left = min(candidate_x, *child_xs)
            bus_right = max(candidate_x, *child_xs)
            if not _horizontal_clear(rail_y, bus_left, bus_right, rects,
                                     set(), clearance):
                continue
            candidate_trunk = [anchor, LayoutPoint(candidate_x, anchor_y),
                               LayoutPoint(candidate_x, rail_y)]
            if path_conflicts_with_existing(candidate_trunk,
                                            family_owner, (anchor,)):
                continue
            selected_x = candidate_x
            break
        if selected_x is None:
            emit_collision_avoiding_detours()
            consumed_parent_edges.update(parent_ids)
            continue
        junction_point = LayoutPoint(selected_x, rail_y)
        trunk_points = [anchor]
        if abs(selected_x - anchor_x) > 0.05:
            trunk_points.append(LayoutPoint(selected_x, anchor_y))
        trunk_points.append(junction_point)
        trunk = tuple(trunk_points)
        if child_xs:
            branch_plans = []
            use_original_family_routes = False
            for rect in sorted(child_rects,
                               key=lambda item: item.x + item.width / 2.0):
                center_x = rect.x + rect.width / 2.0
                target_ids = {xref for xref in children if rects[xref] == rect}
                hinted_target = child_entry(next(iter(target_ids)))
                side_entry = hinted_target.x in {rect.x, rect.x + rect.width}
                approach_y = hinted_target.y if side_entry else rect.y - clearance
                branch_low, branch_high = sorted((rail_y, rect.y))
                inset = min(max(1.0, clearance / 2.0), rect.width / 4.0)
                relevant_tracks = [
                    track for track in reserved_vertical
                    if track[3] != family_owner
                    and min(branch_high, track[2])
                        > max(branch_low, track[1]) + 0.01
                ]
                in_box_offsets = (int(max(0.0, rect.width / 2.0 - inset)
                                      / parallel) if parallel > 0 else 0)
                channel_offsets = (max(in_box_offsets, len(relevant_tracks) + 1)
                                   if parallel > 0 else 0)
                channel_candidates = [center_x]
                for offset in range(1, channel_offsets + 1):
                    channel_candidates.extend((center_x - offset * step,
                                               center_x + offset * step))
                selected_channel = None
                selected_branch = None
                for channel_x in channel_candidates:
                    if not 0.0 <= channel_x <= geometry.canvas_width:
                        continue
                    start = LayoutPoint(channel_x, rail_y)
                    approach = LayoutPoint(channel_x, approach_y)
                    if not clear_segment(start, approach):
                        continue
                    else:
                        candidate_branch = (start, approach)
                    candidate_branch = tuple(candidate_branch) + (
                        LayoutPoint(channel_x, approach_y),
                    )
                    port_x = (hinted_target.x if side_entry else
                              (channel_x if rect.x + inset <= channel_x
                               <= rect.x + rect.width - inset else center_x))
                    port_approach = LayoutPoint(port_x, approach_y)
                    if abs(port_x - channel_x) > 0.05:
                        if not clear_segment(approach, port_approach):
                            continue
                        candidate_branch += (port_approach,)
                    candidate_branch += (hinted_target if side_entry
                                         else LayoutPoint(port_x, rect.y),)
                    if path_conflicts_with_existing(
                            candidate_branch, family_owner):
                        continue
                    vertical_parts = [
                        (first.x, min(first.y, second.y), max(first.y, second.y))
                        for first, second in zip(candidate_branch, candidate_branch[1:])
                        if abs(first.x - second.x) < 0.05
                        and abs(first.y - second.y) > 0.05
                    ]
                    conflicts = any(
                        owner != family_owner
                        and abs(x - other_x) < parallel - 0.01
                        and min(bottom, other_bottom) > max(top, other_top) + 0.01
                        for x, top, bottom in vertical_parts
                        for other_x, other_top, other_bottom, owner in reserved_vertical
                    )
                    for candidate_x, candidate_low, candidate_high in vertical_parts:
                        for plan in branch_plans:
                            for first, second in zip(plan[5], plan[5][1:]):
                                if (abs(first.x - second.x) < 0.05
                                        and abs(first.y - second.y) > 0.05):
                                    plan_low, plan_high = sorted((first.y, second.y))
                                    if (abs(candidate_x - first.x) < parallel - 0.01
                                            and min(candidate_high, plan_high)
                                                > max(candidate_low, plan_low) + 0.01):
                                        conflicts = True
                                        break
                            if conflicts:
                                break
                        if conflicts:
                            break
                    if conflicts:
                        continue
                    bus_left = min(selected_x, channel_x,
                                   *(plan[0] for plan in branch_plans))
                    bus_right = max(selected_x, channel_x,
                                    *(plan[0] for plan in branch_plans))
                    if not _horizontal_clear(rail_y, bus_left, bus_right, rects,
                                             set(), clearance):
                        continue
                    selected_channel = channel_x
                    selected_branch = candidate_branch
                    break
                if selected_channel is None:
                    port_x = center_x
                    try:
                        selected_branch = route_around_existing_lines(
                            LayoutPoint(selected_x, rail_y),
                            LayoutPoint(port_x, rect.y),
                            family_owner,
                            {xref for xref in children if rects[xref] == rect},
                        )
                    except RuntimeError:
                        selected_branch = None
                    if path_conflicts_with_existing(
                            selected_branch or (), family_owner):
                        selected_branch = None
                    if selected_branch is None:
                        side_inset = min(max(1.0, clearance / 2.0),
                                         rect.height / 4.0)
                        side_ys = sorted({
                            rect.y + side_inset,
                            rect.y + rect.height / 2.0,
                            rect.y + rect.height - side_inset,
                        })
                        target_ids = {xref for xref in children
                                      if rects[xref] == rect}
                        for side_x in (rect.x, rect.x + rect.width):
                          for side_y in side_ys:
                            try:
                                candidate_branch = route_around_existing_lines(
                                    LayoutPoint(selected_x, rail_y),
                                    LayoutPoint(side_x, side_y),
                                    family_owner,
                                    target_ids,
                                )
                            except RuntimeError:
                                continue
                            if (not path_conflicts_with_existing(
                                    candidate_branch, family_owner)
                                    and path_clears_person_boxes(
                                        candidate_branch, target_ids,
                                        relaxed_clearance_ids=parents)):
                                selected_branch = candidate_branch
                                break
                          if selected_branch is not None:
                            break
                    if selected_branch is None:
                        use_original_family_routes = True
                        break
                    selected_channel = selected_branch[0].x
                branch_plans.append((selected_channel, branch_low, branch_high,
                                     approach_y, rect, selected_branch))

            if use_original_family_routes:
                emit_collision_avoiding_detours()
                consumed_parent_edges.update(parent_ids)
                continue

            rail_left = min([selected_x, *(plan[0] for plan in branch_plans)])
            rail_right = max([selected_x, *(plan[0] for plan in branch_plans)])
            candidate_shared_segments = list(zip(trunk_points, trunk_points[1:]))
            if rail_left < rail_right:
                candidate_shared_segments.append((
                    LayoutPoint(rail_left, rail_y),
                    LayoutPoint(rail_right, rail_y),
                ))
            candidate_shared_segments.extend(
                segment for plan in branch_plans
                for segment in zip(plan[5], plan[5][1:])
            )
            if any(path_conflicts_with_existing((first, second),
                                                family_owner,
                                                (anchor,))
                   for first, second in candidate_shared_segments):
                emit_collision_avoiding_detours()
                consumed_parent_edges.update(parent_ids)
                continue
            reserved_vertical.append((
                selected_x, min(anchor_y, rail_y), max(anchor_y, rail_y),
                family_owner,
            ))
            for first, second in zip(trunk, trunk[1:]):
                add_segment("#607487", False, first, second,
                            parent_ids, family_scope)
            # The sibling rail reaches each allocated child approach channel;
            # its vertical stem enters the box through that allocated top port.
            if rail_left < rail_right:
                # Make the family hub and every child branch an explicit
                # segment endpoint. A single unsplit bus visually crossed
                # these joins but hid their topology from the black-dot pass.
                bus_xs = sorted({rail_left, selected_x, rail_right,
                                 *(plan[0] for plan in branch_plans)})
                for bus_start, bus_end in zip(bus_xs, bus_xs[1:]):
                    add_segment("#607487", False,
                                LayoutPoint(bus_start, rail_y),
                                LayoutPoint(bus_end, rail_y),
                                parent_ids, family_scope)
            for channel_x, branch_low, branch_high, approach_y, rect, branch in branch_plans:
                child_edge_ids = tuple(sorted(
                    edge.edge_id for edge in family_edges
                    if abs(rects[edge.target_xref].x
                           + rects[edge.target_xref].width / 2.0
                           - (rect.x + rect.width / 2.0)) < 0.01
                ))
                for first, second in zip(branch, branch[1:]):
                    add_segment("#607487", False, first, second,
                                child_edge_ids or parent_ids, family_scope)
                    if abs(first.x - second.x) < 0.05 and abs(first.y - second.y) > 0.05:
                        reserved_vertical.append((
                            first.x, min(first.y, second.y), max(first.y, second.y),
                            family_owner,
                        ))
        consumed_parent_edges.update(parent_ids)

    for edge_id, edge in edges.items():
        if edge_id in consumed_parent_edges or edge_id in rendered_partner_ids:
            continue
        route = routes.get(edge_id)
        if route is None:
            continue
        color = "#7b5aa6" if edge.relationship_type in {"marriage", "partnership"} else "#607487"
        dashed = (edge.relationship_type == "partnership"
                  and layout.options.dash_unmarried_partnerships)
        family_scope = (("family", family_owner_by_edge.get(edge_id,
                                                             "couple:" + edge.source_xref))
                        if edge.relationship_type in parent_types else ("edge", edge_id))
        for first, second in zip(route.points, route.points[1:]):
            add_segment(color, dashed, first, second, (edge_id,), family_scope)
    raw_segments = [
        (key, points_by_key[key][0], points_by_key[key][1], edge_ids)
        for key, edge_ids in sorted(grouped.items())
    ]
    # A horizontal family bus must be split at every actual branch endpoint.
    # Otherwise it only looks connected: the renderer cannot place a black
    # junction dot at an interior point of one unsplit segment.
    endpoints = {point for _key, first, second, _ids in raw_segments
                 for point in (first, second)}
    endpoints.update(junction.point for junction in geometry.family_junctions)
    segments = []
    for key, first, second, edge_ids in raw_segments:
        horizontal = abs(first.y - second.y) < 0.05
        vertical = abs(first.x - second.x) < 0.05
        split_points = [first, second]
        if horizontal:
            split_points.extend(
                point for point in endpoints
                if abs(point.y - first.y) < 0.03
                and min(first.x, second.x) + 0.01 < point.x
                < max(first.x, second.x) - 0.01
            )
            split_points.sort(key=lambda point: point.x,
                              reverse=first.x > second.x)
        elif vertical:
            split_points.extend(
                point for point in endpoints
                if abs(point.x - first.x) < 0.03
                and min(first.y, second.y) + 0.01 < point.y
                < max(first.y, second.y) - 0.01
            )
            split_points.sort(key=lambda point: point.y,
                              reverse=first.y > second.y)
        else:
            split_points = [first, second]
        color, dashed = key[1:3]
        segments.extend(
            (color, dashed, start, end, tuple(sorted(edge_ids)))
            for start, end in zip(split_points, split_points[1:])
            if start != end
        )
    split = _split_segments_at_partner_bounds(
        tuple(segments), partnership_route_segment_keys(layout, geometry)
    )
    return _style_visible_segments(layout, geometry, split)


def visible_branch_points(segments):
    """Mark connected T-junctions, not arbitrary points on busy bus lines.

    Coincident or partially overlapping line segments used to inflate a raw
    degree count and place dots in the middle of a visually straight line.
    Count unique directions instead, and require the joining routes to share
    relationship provenance or a documented family.
    """
    lines = [(first, second, set(edge_ids))
             for _color, _dashed, first, second, edge_ids in segments]
    candidates = {(round(point.x, 2), round(point.y, 2))
                  for first, second, _edge_ids in lines
                  for point in (first, second)}
    tolerance = 0.03
    def family_ids(edge_ids):
        result = set()
        for edge_id in edge_ids:
            parts = edge_id.split(":", 2)
            if len(parts) > 1 and parts[0] in {"parent", "partner"}:
                result.add(parts[1])
        return result

    def same_relationship(first_ids, second_ids):
        return bool(first_ids & second_ids or
                    family_ids(first_ids) & family_ids(second_ids))

    branches = []
    for x, y in candidates:
        arms = set()
        endpoint_ids = []
        crossing_ids = []
        for first, second, edge_ids in lines:
            at_endpoint = (
                (abs(x - first.x) < tolerance and abs(y - first.y) < tolerance)
                or (abs(x - second.x) < tolerance and abs(y - second.y) < tolerance)
            )
            if abs(first.y - second.y) < tolerance:
                if (abs(y - first.y) < tolerance
                        and min(first.x, second.x) - tolerance <= x
                        <= max(first.x, second.x) + tolerance):
                    low, high = sorted((first.x, second.x))
                    if x > low + tolerance:
                        arms.add(("h", -1))
                    if x < high - tolerance:
                        arms.add(("h", 1))
            elif abs(first.x - second.x) < tolerance:
                if (abs(x - first.x) < tolerance
                        and min(first.y, second.y) - tolerance <= y
                        <= max(first.y, second.y) + tolerance):
                    low, high = sorted((first.y, second.y))
                    if y > low + tolerance:
                        arms.add(("v", -1))
                    if y < high - tolerance:
                        arms.add(("v", 1))
            else:
                continue
            if at_endpoint:
                endpoint_ids.append(edge_ids)
            elif ((abs(first.x - second.x) < tolerance
                   and abs(x - first.x) < tolerance)
                  or (abs(first.y - second.y) < tolerance
                      and abs(y - first.y) < tolerance)):
                crossing_ids.append(edge_ids)
        connected = (
            any(same_relationship(endpoint, crossing)
                for endpoint in endpoint_ids for crossing in crossing_ids)
            or any(same_relationship(endpoint_ids[first], endpoint_ids[second])
                   for first in range(len(endpoint_ids))
                   for second in range(first + 1, len(endpoint_ids)))
        )
        # Only an actual T-junction is marked. Four-way line crossings and
        # coincident dead-end overlaps must not be mistaken for branch nodes.
        if len(arms) == 3 and connected:
            branches.append((x, y))
    from .layout_model import LayoutPoint
    return tuple(LayoutPoint(x, y) for x, y in sorted(branches))


def visible_connection_points(layout: LayoutInput, geometry: LayoutResult,
                             segments=None):
    """Return true branch joins and child-box entry ports for every renderer."""
    segments = (visible_route_segments(layout, geometry)
                if segments is None else segments)
    points = set(visible_branch_points(segments))
    points.update(geometry.junction_points)
    points.update(geometry.marriage_points)
    edges = {edge.edge_id: edge for edge in layout.edges}
    rects = dict(geometry.node_rects)
    parent_types = {"biological_parent_child", "adoptive_parent_child",
                    "social_parent_child"}

    def on_box_boundary(point, rect, tolerance=0.75):
        inside_x = rect.x - tolerance <= point.x <= rect.x + rect.width + tolerance
        inside_y = rect.y - tolerance <= point.y <= rect.y + rect.height + tolerance
        return (
            (inside_x and abs(point.y - rect.y) <= tolerance)
            or (inside_x and abs(point.y - (rect.y + rect.height)) <= tolerance)
            or (inside_y and abs(point.x - rect.x) <= tolerance)
            or (inside_y and abs(point.x - (rect.x + rect.width)) <= tolerance)
        )

    for _color, _dashed, first, second, edge_ids in segments:
        for point in (first, second):
            if any(
                edge_id in edges
                and edges[edge_id].relationship_type in parent_types
                and on_box_boundary(
                    point, rects[edges[edge_id].target_xref]
                )
                for edge_id in edge_ids
            ):
                points.add(point)
    # Marriage/family metadata points are only hints from the placement
    # engine. A fallback route may no longer pass through those coordinates;
    # derive junction dots from the rendered segment topology instead.
    # Never paint any marker inside a person box. Border markers remain valid
    # child-entry indicators.
    def strictly_inside_box(point, rect, tolerance=0.1):
        return (rect.x + tolerance < point.x < rect.x + rect.width - tolerance
                and rect.y + tolerance < point.y < rect.y + rect.height - tolerance)

    points = {
        point for point in points
        if not any(strictly_inside_box(point, rect) for rect in rects.values())
    }
    return tuple(sorted(points))
