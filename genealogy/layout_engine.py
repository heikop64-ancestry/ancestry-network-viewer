"""Deterministic first-stage layered layout for completed result graphs."""
from __future__ import annotations
from i18n import tr

from bisect import bisect_left, bisect_right
from collections import defaultdict, deque
import heapq
import json
import os
import re
import shutil
import subprocess

from .layout_model import (
    LayoutFamilyJunction, LayoutInput, LayoutOptions, LayoutPoint, LayoutRect,
    LayoutResult, LayoutRoute,
)
from .birth_cohorts import cohort_y_positions

_PARENT_CHILD_TYPES = {
    "biological_parent_child", "adoptive_parent_child", "social_parent_child",
}


def _family_key(edge) -> tuple[str, str]:
    """Return one visual family key, regardless of child relationship type.

    A GEDCOM family has one couple-to-children junction. Relationship types
    stay attached to their individual edges, but must not split that shared
    visual junction into multiple exits and hubs.
    """
    if edge.family_xref:
        return edge.family_xref, "__family__"
    return f"__edge__:{edge.edge_id}", edge.relationship_type


def _ranks(layout: LayoutInput) -> tuple[dict[str, int], tuple[str, ...]]:
    """Rank family units using parent-child edges; partner links are not ranks."""
    ids = {node.xref for node in layout.nodes}
    children: dict[str, set[str]] = defaultdict(set)
    indegree = {xref: 0 for xref in ids}
    for edge in layout.edges:
        if edge.relationship_type not in _PARENT_CHILD_TYPES:
            continue
        if edge.target_xref not in children[edge.source_xref]:
            children[edge.source_xref].add(edge.target_xref)
            indegree[edge.target_xref] += 1

    queue = deque(sorted(xref for xref, degree in indegree.items() if degree == 0))
    ranks = {xref: 0 for xref in queue}
    visited: list[str] = []
    while queue:
        source = queue.popleft()
        visited.append(source)
        for target in sorted(children.get(source, ())):
            ranks[target] = max(ranks.get(target, 0), ranks[source] + 1)
            indegree[target] -= 1
            if indegree[target] == 0:
                queue.append(target)

    cyclic = tuple(sorted(ids - set(visited)))
    diagnostics: tuple[str, ...] = ()
    if cyclic:
        # Keep every node and edge; use signed generation metadata for a
        # stable fallback placement, without treating non-parent edges as errors.
        diagnostics = (tr('Zyklus im genealogischen Eltern-Kind-Teilgraphen: ')
                       + ", ".join(cyclic),)
        nodes = {node.xref: node for node in layout.nodes}
        distinct = sorted({
            min((generation for _start, generation in nodes[xref].generations), default=0)
            for xref in ids
        })
        fallback_rank = {generation: index for index, generation in enumerate(distinct)}
        ranks = {
            xref: fallback_rank[min(
                (generation for _start, generation in nodes[xref].generations),
                default=0,
            )]
            for xref in ids
        }
        return ranks, diagnostics

    # Partners belong to the same visual generation even when one partner has
    # a longer documented ancestor path. Contract partner links for ranking,
    # but retain and later render every original relationship edge unchanged.
    representative = {xref: xref for xref in ids}

    def find(xref: str) -> str:
        while representative[xref] != xref:
            representative[xref] = representative[representative[xref]]
            xref = representative[xref]
        return xref

    for edge in layout.edges:
        if edge.relationship_type in {"marriage", "partnership"}:
            first, second = find(edge.source_xref), find(edge.target_xref)
            if first != second:
                representative[max(first, second)] = min(first, second)

    co_parents: dict[str, set[str]] = defaultdict(set)
    for edge in layout.edges:
        if edge.relationship_type in _PARENT_CHILD_TYPES and edge.family_xref:
            co_parents[edge.family_xref].add(edge.source_xref)
    for parent_ids in co_parents.values():
        parent_ids = sorted(parent_ids)
        for other in parent_ids[1:]:
            first, second = find(parent_ids[0]), find(other)
            if first != second:
                representative[max(first, second)] = min(first, second)

    component_of = {xref: find(xref) for xref in ids}
    component_children: dict[str, set[str]] = defaultdict(set)
    component_indegree = {component: 0 for component in set(component_of.values())}
    for edge in layout.edges:
        if edge.relationship_type not in _PARENT_CHILD_TYPES:
            continue
        source, target = component_of[edge.source_xref], component_of[edge.target_xref]
        if source != target and target not in component_children[source]:
            component_children[source].add(target)
            component_indegree[target] += 1
    component_queue = deque(sorted(
        component for component, degree in component_indegree.items() if degree == 0
    ))
    component_ranks = {component: 0 for component in component_queue}
    component_visited = 0
    while component_queue:
        source = component_queue.popleft()
        component_visited += 1
        for target in sorted(component_children.get(source, ())):
            component_ranks[target] = max(component_ranks.get(target, 0),
                                          component_ranks[source] + 1)
            component_indegree[target] -= 1
            if component_indegree[target] == 0:
                component_queue.append(target)
    # A marriage contracted across an ancestor/descendant path can make the
    # component graph cyclic without a genealogical parent-child cycle. In
    # that exceptional case, keep the valid original parent-child ranks.
    if component_visited == len(component_indegree):
        ranks = {xref: component_ranks[component_of[xref]] for xref in ids}
    return ranks, diagnostics


def _node_size(label: str, scale: float = 1.0) -> tuple[float, float]:
    """Conservative deterministic text estimate, independent of a renderer."""
    lines = (label or "").splitlines() or [""]
    return (max(80.0, max(map(len, lines)) * 7.0 + 24.0) * scale,
            max(36.0, len(lines) * 18.0 + 16.0) * scale)


def _orthogonalize(points: tuple[LayoutPoint, ...] | list[LayoutPoint]) -> tuple[LayoutPoint, ...]:
    """Snap a routed polyline to horizontal/vertical segments and remove noise."""
    if len(points) < 2:
        return tuple(points)
    routed = [points[0]]
    for point in points[1:]:
        previous = routed[-1]
        dx, dy = point.x - previous.x, point.y - previous.y
        if abs(dx) < 0.5:
            candidate = LayoutPoint(previous.x, point.y)
            if abs(candidate.x - previous.x) + abs(candidate.y - previous.y) > 0.05:
                routed.append(candidate)
        elif abs(dy) < 0.5:
            candidate = LayoutPoint(point.x, previous.y)
            if abs(candidate.x - previous.x) + abs(candidate.y - previous.y) > 0.05:
                routed.append(candidate)
        else:
            elbow = LayoutPoint(point.x, previous.y)
            if abs(elbow.x - previous.x) + abs(elbow.y - previous.y) > 0.05:
                routed.append(elbow)
            routed.append(point)

    simplified: list[LayoutPoint] = []
    for point in routed:
        if simplified and abs(point.x - simplified[-1].x) + abs(point.y - simplified[-1].y) <= 0.05:
            continue
        revisit = next((index for index, prior in enumerate(simplified)
                        if abs(prior.x - point.x) + abs(prior.y - point.y) <= 0.05),
                       None)
        if revisit is not None:
            # A route that returns to an earlier coordinate contains a loop;
            # erase the loop instead of drawing a visible out-and-back spur.
            del simplified[revisit + 1:]
            continue
        simplified.append(point)
        while len(simplified) >= 3:
            first, middle, last = simplified[-3:]
            vertical = abs(first.x - middle.x) < 0.1 and abs(middle.x - last.x) < 0.1
            horizontal = abs(first.y - middle.y) < 0.1 and abs(middle.y - last.y) < 0.1
            if vertical or horizontal:
                simplified.pop(-2)
            else:
                break
    return tuple(simplified)


def _family_slots(layout: LayoutInput, ranks: dict[str, int],
                  rects: dict[str, LayoutRect] | None = None):
    families: dict[tuple[str, str], list] = defaultdict(list)
    for edge in layout.edges:
        if edge.relationship_type in _PARENT_CHILD_TYPES:
            family_key = _family_key(edge)
            families[family_key].append(edge)
    by_transition: dict[tuple[int, int], list[tuple[str, str]]] = defaultdict(list)
    for key, edges in families.items():
        parent_rank = max(ranks[edge.source_xref] for edge in edges)
        child_rank = min(ranks[edge.target_xref] for edge in edges)
        by_transition[(parent_rank, child_rank)].append(key)
    slots = {}
    for transition, keys in by_transition.items():
        if rects:
            # Families whose horizontal runs are disjoint can share a lane.
            # Only overlapping family buses need parallel vertical channels.
            intervals = []
            for key in keys:
                endpoints = [
                    rects[xref].x + rects[xref].width / 2.0
                    for edge in families[key]
                    for xref in (edge.source_xref, edge.target_xref)
                ]
                intervals.append((min(endpoints), max(endpoints), key))
            lane_ends: list[float] = []
            assigned = {}
            for left, right, key in sorted(intervals):
                lane_index = next((index for index, lane_end in enumerate(lane_ends)
                                   if lane_end + layout.options.parallel_line_spacing <= left), None)
                if lane_index is None:
                    lane_index = len(lane_ends)
                    lane_ends.append(right)
                else:
                    lane_ends[lane_index] = right
                assigned[key] = lane_index
            lane_count = max(1, len(lane_ends))
            for key, lane_index in assigned.items():
                slots[key] = (transition[0], transition[1], lane_index, lane_count)
        else:
            ordered = sorted(keys)
            for index, key in enumerate(ordered):
                slots[key] = (transition[0], transition[1], index, len(ordered))
    return families, slots


def _group_graphviz_partners(layout: LayoutInput, ranks: dict[str, int],
                             rects: dict[str, LayoutRect], horizontal_gap: float,
                             canvas_width: float) -> tuple[dict[str, LayoutRect], float]:
    """Pack unique partner pairs next to each other within their rank."""
    partners: dict[str, set[str]] = defaultdict(set)
    for edge in layout.edges:
        if edge.relationship_type in {"marriage", "partnership"}:
            partners[edge.source_xref].add(edge.target_xref)
            partners[edge.target_xref].add(edge.source_xref)
    layers: dict[int, list[str]] = defaultdict(list)
    for xref, rank in ranks.items():
        layers[rank].append(xref)
    units_by_rank = {}
    widest = 0.0
    for rank, members in layers.items():
        member_set = set(members)
        claimed = set()
        units = []
        for xref in members:
            if xref in claimed:
                continue
            candidates = partners.get(xref, set()) & member_set
            if len(candidates) == 1:
                partner = next(iter(candidates))
                if len(partners.get(partner, ())) == 1:
                    unit = tuple(sorted((xref, partner),
                                        key=lambda item: rects[item].x))
                else:
                    unit = (xref,)
            else:
                unit = (xref,)
            claimed.update(unit)
            units.append(unit)
        units.sort(key=lambda unit: sum(rects[xref].x + rects[xref].width / 2.0
                                        for xref in unit) / len(unit))
        units_by_rank[rank] = units
        rank_width = (sum(rects[xref].width for unit in units for xref in unit)
                      + horizontal_gap * max(0, sum(map(len, units)) - 1))
        widest = max(widest, rank_width)

    canvas_width = max(canvas_width, widest + 32.0)
    result = dict(rects)
    for rank, units in units_by_rank.items():
        rank_width = (sum(rects[xref].width for unit in units for xref in unit)
                      + horizontal_gap * max(0, sum(map(len, units)) - 1))
        x = (canvas_width - rank_width) / 2.0
        for unit in units:
            for xref in unit:
                rect = rects[xref]
                result[xref] = LayoutRect(x, rect.y, rect.width, rect.height)
                x += rect.width + horizontal_gap
    return result, canvas_width


def _spread_rects_by_profile(layout: LayoutInput, ranks: dict[str, int],
                             rects: dict[str, LayoutRect],
                             canvas_width: float) -> tuple[dict[str, LayoutRect], float]:
    """Trade horizontal width for crossing reduction, keeping couples intact."""
    crossing = layout.options.profile.crossing_minimization
    width = layout.options.profile.width_minimization
    ratio = crossing / (crossing + width) if crossing + width else 0.0
    scale = 1.0 + 0.30 * ratio
    if scale <= 1.0 or not rects:
        return rects, canvas_width

    partner_neighbors: dict[str, set[str]] = defaultdict(set)
    for edge in layout.edges:
        if edge.relationship_type in {"marriage", "partnership"}:
            partner_neighbors[edge.source_xref].add(edge.target_xref)
            partner_neighbors[edge.target_xref].add(edge.source_xref)
    layers: dict[int, list[str]] = defaultdict(list)
    for xref, rank in ranks.items():
        layers[rank].append(xref)
    center = canvas_width / 2.0
    result = dict(rects)
    for rank, members in layers.items():
        member_set = set(members)
        claimed: set[str] = set()
        units = []
        for xref in sorted(members, key=lambda item: rects[item].x):
            if xref in claimed:
                continue
            possible = partner_neighbors.get(xref, set()) & member_set
            unit = (xref,)
            if len(possible) == 1:
                partner = next(iter(possible))
                if len(partner_neighbors.get(partner, ())) == 1:
                    unit = tuple(sorted((xref, partner), key=lambda item: rects[item].x))
            claimed.update(unit)
            units.append(unit)
        for unit in units:
            left = min(rects[item].x for item in unit)
            right = max(rects[item].x + rects[item].width for item in unit)
            shift = ((left + right) / 2.0 - center) * (scale - 1.0)
            for item in unit:
                rect = rects[item]
                result[item] = LayoutRect(rect.x + shift, rect.y, rect.width, rect.height)
    canvas_width = max(
        canvas_width * scale,
        max((rect.x + rect.width for rect in result.values()), default=0.0) + 16.0,
    )
    return result, canvas_width


def _resolve_box_overlaps(layout: LayoutInput,
                          rects: dict[str, LayoutRect]) -> dict[str, LayoutRect]:
    """Final collision pass; preserve y cohorts and shift boxes horizontally."""
    neighbors: dict[str, set[str]] = defaultdict(set)
    for edge in layout.edges:
        if edge.relationship_type in {"marriage", "partnership"}:
            neighbors[edge.source_xref].add(edge.target_xref)
            neighbors[edge.target_xref].add(edge.source_xref)
    result = dict(rects)
    placed: list[str] = []
    claimed: set[str] = set()
    ordered = sorted(rects, key=lambda x: (rects[x].y, rects[x].x, x))
    for xref in ordered:
        if xref in claimed:
            continue
        partners = [p for p in neighbors.get(xref, ())
                    if p in rects and p not in claimed
                    and len(neighbors.get(p, ())) == 1
                    and abs(rects[p].y - rects[xref].y) < 0.01]
        unit = (xref, partners[0]) if len(partners) == 1 else (xref,)
        origin = min(rects[item].x for item in unit)
        offsets = {item: rects[item].x - origin for item in unit}
        unit_x = origin
        while True:
            blockers = []
            for item in unit:
                rect = rects[item]
                left = unit_x + offsets[item]
                right = left + rect.width
                for other in placed:
                    other_rect = result[other]
                    if (max(rect.y, other_rect.y)
                            < min(rect.y + rect.height,
                                   other_rect.y + other_rect.height)
                            and max(left, other_rect.x)
                            < min(right, other_rect.x + other_rect.width)):
                        blockers.append(other_rect.x + other_rect.width)
            if not blockers:
                break
            unit_x = max(blockers) + layout.options.horizontal_gap
        for item in unit:
            rect = rects[item]
            result[item] = LayoutRect(unit_x + offsets[item], rect.y,
                                      rect.width, rect.height)
            placed.append(item)
            claimed.add(item)
    return result


def _date_adjusted_rects(layout: LayoutInput, rects: dict[str, LayoutRect],
                         ranks: dict[str, int]) -> dict[str, LayoutRect]:
    """Place people in fixed birth-year cohorts; resolve collisions sideways."""
    nodes = {node.xref: node for node in layout.nodes}
    _families, slots = _family_slots(layout, ranks, rects)
    targets = cohort_y_positions(nodes, ranks,
                                 {xref: (rect.width, rect.height)
                                  for xref, rect in rects.items()}, layout.options,
                                 layout.edges)
    adjusted = dict(rects)
    families_by_child: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for family_key, family_edges in _families.items():
        for edge in family_edges:
            families_by_child[edge.target_xref].add(family_key)
    for rank in sorted(set(ranks.values())):
        members = sorted((xref for xref, value in ranks.items() if value == rank),
                         key=lambda xref: (targets[xref], xref))
        candidate_y = {}
        for xref in members:
            candidate_y[xref] = targets[xref]
        partner_neighbors: dict[str, set[str]] = defaultdict(set)
        for edge in layout.edges:
            if edge.relationship_type in {"marriage", "partnership"}:
                partner_neighbors[edge.source_xref].add(edge.target_xref)
                partner_neighbors[edge.target_xref].add(edge.source_xref)
        handled: set[str] = set()
        placed_ids = [xref for xref, value in ranks.items() if value < rank]
        for xref in members:
            if xref in handled:
                continue
            unit = (xref,)
            candidates = partner_neighbors.get(xref, set()) & set(members)
            if len(candidates) == 1:
                partner = next(iter(candidates))
                if len(partner_neighbors.get(partner, ())) == 1:
                    unit = (xref, partner)
            unit_y = max(candidate_y[item] for item in unit)
            unit_x = min(rects[item].x for item in unit)
            while True:
                colliding_rights = []
                for item in unit:
                    offset = rects[item].x - min(rects[x].x for x in unit)
                    left = unit_x + offset
                    right = left + rects[item].width
                    top, bottom = unit_y, unit_y + rects[item].height
                    for other in placed_ids:
                        other_rect = adjusted[other]
                        if (max(left, other_rect.x)
                                < min(right, other_rect.x + other_rect.width)
                                and max(top, other_rect.y)
                                < min(bottom, other_rect.y + other_rect.height)):
                            colliding_rights.append(other_rect.x + other_rect.width)
                if not colliding_rights:
                    break
                unit_x = max(colliding_rights) + layout.options.horizontal_gap
            for item in unit:
                rect = rects[item]
                offset = rect.x - min(rects[x].x for x in unit)
                adjusted[item] = LayoutRect(unit_x + offset, unit_y,
                                            rect.width, rect.height)
                placed_ids.append(item)
            handled.update(unit)
    return adjusted


def _family_channel_x(desired_x: float, top_y: float, bottom_y: float,
                      rects: dict[str, LayoutRect], ignored: set[str],
                      clearance: float,
                      reserved_channels: list[tuple[float, float, float]] | None = None,
                      parallel_spacing: float = 0.0) -> float:
    """Choose a vertical channel that clears boxes and other parallel routes."""
    blockers = [rect for xref, rect in rects.items()
                if xref not in ignored
                and max(top_y, rect.y) < min(bottom_y, rect.y + rect.height)]
    reserved_channels = reserved_channels or []
    if not blockers and not reserved_channels:
        return desired_x
    boundaries = sorted({value for rect in blockers
                         for value in (rect.x - clearance, rect.x + rect.width + clearance)})
    candidates = {desired_x, *boundaries}
    if rects:
        candidates.add(min(rect.x for rect in rects.values()) - clearance - parallel_spacing)
        candidates.add(max(rect.x + rect.width for rect in rects.values())
                       + clearance + parallel_spacing)
    low_y, high_y = sorted((top_y, bottom_y))
    for channel_x, channel_low, channel_high in reserved_channels:
        vertical_distance = max(channel_low - high_y, low_y - channel_high, 0.0)
        if vertical_distance < parallel_spacing:
            candidates.update((channel_x - parallel_spacing,
                               channel_x + parallel_spacing))
    candidates.update((first + second) / 2.0
                      for first, second in zip(boundaries, boundaries[1:]))
    clear = [x for x in candidates if all(
        x <= rect.x - clearance or x >= rect.x + rect.width + clearance for rect in blockers
    ) and all(
        max(channel_low - high_y, low_y - channel_high, 0.0) >= parallel_spacing
        or abs(x - channel_x) >= parallel_spacing
        for channel_x, channel_low, channel_high in reserved_channels
    )]
    return min(clear, key=lambda x: (abs(x - desired_x), x)) if clear else desired_x


def _horizontal_clear(y: float, first_x: float, last_x: float,
                      rects: dict[str, LayoutRect], ignored: set[str],
                      clearance: float) -> bool:
    low_x, high_x = sorted((first_x, last_x))
    return all(
        xref in ignored
        or not (max(low_x, rect.x - clearance) < min(high_x, rect.x + rect.width + clearance)
                and rect.y - clearance < y < rect.y + rect.height + clearance)
        for xref, rect in rects.items()
    )


def _couple_anchor(layout: LayoutInput, family_xref: str,
                   parent_ids: set[str],
                   rects: dict[str, LayoutRect]) -> LayoutPoint | None:
    """Return the midpoint of the documented partner connector for a family."""
    if len(parent_ids) != 2:
        return None
    partner = next((edge for edge in layout.edges
                    if edge.relationship_type in {"marriage", "partnership"}
                    and edge.family_xref == family_xref
                    and {edge.source_xref, edge.target_xref} == parent_ids), None)
    if partner is None:
        return None
    first, second = (rects[xref] for xref in parent_ids)
    first_center = LayoutPoint(first.x + first.width / 2.0,
                               first.y + first.height / 2.0)
    second_center = LayoutPoint(second.x + second.width / 2.0,
                                second.y + second.height / 2.0)
    left, right = sorted((first, second), key=lambda rect: rect.x + rect.width / 2.0)
    x = ((left.x + left.width) + right.x) / 2.0
    return LayoutPoint(x, (first_center.y + second_center.y) / 2.0)


def _choose_family_rail_y(parent_ids: set[str], child_ids: set[str],
                          slot_index: int, slot_count: int,
                          rects: dict[str, LayoutRect], options: LayoutOptions,
                          reserved: list[tuple[float, float, float]],
                          horizontal_interval: tuple[float, float] | None = None
                          ) -> tuple[float, float, float, bool]:
    """Choose a clear shared family rail while keeping its lane spacing."""
    clearance = options.vertical_object_clearance
    # Zero may disable the requested spacing, but unrelated families must
    # never be assigned the exact same output lane.
    lane_spacing = max(1.0, options.parallel_line_spacing)
    parent_bottom = max(rects[x].y + rects[x].height for x in parent_ids)
    child_top = min(rects[x].y for x in child_ids)
    endpoints = [rects[x].x + rects[x].width / 2.0 for x in child_ids]
    left, right = ((min(endpoints), max(endpoints)) if horizontal_interval is None
                   else horizontal_interval)
    lower_y, upper_y = parent_bottom + clearance, child_top - clearance
    desired_y = lower_y + slot_index * lane_spacing
    # The bus itself belongs in the free gap. Participants are already clear
    # by the generation bounds above, so do not exempt their boxes here; an
    # exemption can hide a wrongly placed box intersecting the bus.
    ignored: set[str] = set()
    candidates = {desired_y, lower_y, upper_y}
    # Probe distinct offsets around every already reserved overlapping rail.
    # A fallback onto an occupied y would make unrelated family edges appear
    # as one line, so the chooser must exhaust clear parallel lanes first.
    for other_left, other_right, other_y in reserved:
        if max(other_left - right, left - other_right, 0.0) < lane_spacing:
            steps = max(1, int((upper_y - lower_y) / max(lane_spacing, 1.0)) + 1)
            for step in range(1, steps + 1):
                candidates.update((other_y - step * lane_spacing,
                                   other_y + step * lane_spacing))
    for xref, rect in rects.items():
        if xref in ignored or not (
                max(left, rect.x - clearance)
                < min(right, rect.x + rect.width + clearance)):
            continue
        candidates.update((rect.y - clearance - 0.01,
                           rect.y + rect.height + clearance + 0.01))
    usable = []
    for candidate_y in candidates:
        if not lower_y <= candidate_y <= upper_y:
            continue
        if not _horizontal_clear(candidate_y, left, right, rects, ignored, clearance):
            continue
        too_close = any(
            max(other_left - right, left - other_right, 0.0) < lane_spacing
            and abs(candidate_y - other_y) < lane_spacing
            for other_left, other_right, other_y in reserved
        )
        if not too_close:
            usable.append(candidate_y)
    if usable:
        rail_y = min(usable, key=lambda value: (abs(value - desired_y), value))
        return rail_y, left, right, False
    # Signal that the current cohort gap is insufficient. The allocator uses
    # this result to expand the gap and retries all lanes; renderers never use
    # this placeholder as a final track.
    fallback_y = min(max(desired_y, lower_y), upper_y)
    return fallback_y, left, right, True


def _allocate_family_rails(layout: LayoutInput, family_data,
                           rects: dict[str, LayoutRect]):
    """Reserve all family buses, expanding cohort gaps until every bus fits.

    ``family_data`` contains (key, edges, slot, slot_count, horizontal_interval).
    A failed rail allocation pushes the child row and every lower row down,
    preserving each birth cohort while making real routing room between rows.
    """
    data = tuple(sorted(family_data, key=lambda item: str(item[0])))
    step = max(8.0, layout.options.parallel_line_spacing,
               layout.options.minimum_generation_gap)
    expansions = 0
    max_expansions = max(64, len(data) * 16)
    while expansions <= max_expansions:
        reserved: list[tuple[float, float, float]] = []
        allocated = {}
        blocked = None
        for key, edges, slot, slot_count, horizontal_interval in data:
            parents = {edge.source_xref for edge in edges}
            children = {edge.target_xref for edge in edges}
            if not parents or not children:
                continue
            family_xref = key[0] if isinstance(key, tuple) else key
            anchor = _couple_anchor(layout, family_xref, parents, rects)
            # Reserve the full geometry of every parent-to-child route. Using
            # only the midpoint between a couple hid the outer parent ports;
            # a different family's bus could then be assigned the same y lane
            # while its actual route extended beyond the reserved interval.
            xs = [rects[x].x + rects[x].width / 2.0
                  for x in parents | children]
            if anchor is not None:
                xs.append(anchor.x)
            interval = horizontal_interval or (min(xs), max(xs))
            rail_y, left, right, is_blocked = _choose_family_rail_y(
                parents, children, slot, slot_count, rects, layout.options,
                reserved, interval,
            )
            if is_blocked:
                blocked = (parents, children)
                break
            allocated[key] = (rail_y, left, right)
            reserved.append((left, right, rail_y))
        if blocked is None:
            return rects, allocated, expansions

        parents, children = blocked
        parent_bottom = max(rects[x].y + rects[x].height for x in parents)
        child_top = min(rects[x].y for x in children)
        lower = parent_bottom + layout.options.vertical_object_clearance
        row_tops = [rect.y for rect in rects.values()
                    if lower - 0.01 <= rect.y <= child_top + 0.01]
        boundary = min(row_tops) if row_tops else child_top
        affected = [xref for xref, rect in rects.items()
                    if rect.y >= boundary - 0.01]
        if not affected:
            affected = sorted(children)
        rects = {
            xref: (LayoutRect(rect.x, rect.y + step, rect.width, rect.height)
                   if xref in affected else rect)
            for xref, rect in rects.items()
        }
        expansions += 1
    raise RuntimeError(
        tr('Familienkanäle konnten auch nach Erweiterung der Kohortenabstände nicht kollisionsfrei reserviert werden')
    )


def _repair_standard_family_channels(layout: LayoutInput, geometry: LayoutResult,
                                     ranks: dict[str, int]) -> LayoutResult:
    """Expand blocked standard-engine cohort gaps before route rendering.

    The standard placement engine historically marked a blocked family lane
    and left the preview to draw an independent detour. Rebuild only the
    documented family channels here so the renderer receives real reserved
    lanes and never needs that collision-prone fallback.
    """
    rects = dict(geometry.node_rects)
    groups, slots = _family_slots(layout, ranks, rects)
    family_data = []
    for key, edges in groups.items():
        parents = {edge.source_xref for edge in edges}
        children = {edge.target_xref for edge in edges}
        if not parents or not children:
            continue
        if not all(ranks.get(child, 0) > ranks.get(parent, 0)
                   for child in children for parent in parents):
            continue
        _parent_rank, _child_rank, slot, count = slots[key]
        family_data.append((key, edges, slot, count, None))
    if not family_data:
        return geometry

    rects, rails, expansions = _allocate_family_rails(layout, family_data, rects)
    partner_routes = _partner_routes(
        layout, rects, layout.options.vertical_object_clearance,
        layout.options.parallel_line_spacing,
    )
    allocated_keys = set(rails)
    routes = {}
    original_routes = {route.edge_id: route for route in geometry.routes}

    def route_clears_other_boxes(points, source_xref, target_xref):
        for first, second in zip(points, points[1:]):
            for xref, rect in rects.items():
                if xref in {source_xref, target_xref}:
                    continue
                if abs(first.x - second.x) < 0.05:
                    if (rect.x < first.x < rect.x + rect.width
                            and max(min(first.y, second.y), rect.y)
                            < min(max(first.y, second.y), rect.y + rect.height)):
                        return False
                elif abs(first.y - second.y) < 0.05:
                    if (rect.y < first.y < rect.y + rect.height
                            and max(min(first.x, second.x), rect.x)
                            < min(max(first.x, second.x), rect.x + rect.width)):
                        return False
                else:
                    return False
        return True

    for edge in layout.edges:
        if edge.relationship_type in {"marriage", "partnership"}:
            routes[edge.edge_id] = LayoutRoute(
                edge.edge_id, _orthogonalize(partner_routes[edge.edge_id])
            )
            continue
        family_key = _family_key(edge)
        if family_key in allocated_keys:
            rail_y = rails[family_key][0]
            source, target = rects[edge.source_xref], rects[edge.target_xref]
            source_x = source.x + source.width / 2.0
            target_x = target.x + target.width / 2.0
            start = LayoutPoint(source_x, source.y + source.height)
            end = LayoutPoint(target_x, target.y)
            candidate = _orthogonalize((
                start, LayoutPoint(source_x, rail_y),
                LayoutPoint(target_x, rail_y), end,
            ))
            if route_clears_other_boxes(candidate, edge.source_xref,
                                        edge.target_xref):
                routes[edge.edge_id] = LayoutRoute(edge.edge_id, candidate)
            elif edge.edge_id in original_routes:
                # If the lane's short vertical branch is blocked by a box,
                # keep Graphviz's own box-avoiding route rather than draw
                # through a person.
                routes[edge.edge_id] = original_routes[edge.edge_id]
            continue
        if edge.edge_id in original_routes:
            routes[edge.edge_id] = original_routes[edge.edge_id]

    junctions = []
    for key, edges, _slot, _count, _interval in family_data:
        rail_y, _left, _right = rails[key]
        parents = {edge.source_xref for edge in edges}
        children = {edge.target_xref for edge in edges}
        anchor = _couple_anchor(layout, key[0], parents, rects)
        if anchor is None:
            anchor = LayoutPoint(sum(rects[x].x + rects[x].width / 2.0
                                    for x in parents) / len(parents), rail_y)
        junctions.append(LayoutFamilyJunction(
            key[0], edges[0].relationship_type,
            LayoutPoint(anchor.x, rail_y), rail_y,
            tuple(sorted(parents)), tuple(sorted(children)), False,
        ))

    diagnostics = list(geometry.diagnostics)
    if expansions:
        diagnostics.append(
            tr('{0} vertikale Kohortenabstände wurden erweitert, damit Familienkanäle kollisionsfrei passen.', f'{expansions}')
        )
    width = max(
        geometry.canvas_width,
        max((rect.x + rect.width for rect in rects.values()), default=0.0) + 16.0,
        max((point.x for route in routes.values() for point in route.points), default=0.0) + 16.0,
    )
    height = max(
        max((rect.y + rect.height for rect in rects.values()), default=0.0),
        max((point.y for route in routes.values() for point in route.points), default=0.0),
    )
    return LayoutResult(
        tuple(sorted(rects.items())),
        tuple(routes[key] for key in sorted(routes)),
        width, height, tuple(diagnostics), tuple(sorted(junctions)),
    )


def _route_around_objects(start: LayoutPoint, end: LayoutPoint,
                          rects: dict[str, LayoutRect], ignored: set[str],
                          clearance: float,
                          relaxed_clearance_ids: set[str] | None = None,
                          minimum_y: float | None = None
                          ) -> tuple[LayoutPoint, ...]:
    """Find a short orthogonal path through free visibility-grid channels."""
    padding = max(32.0, clearance * 2.0 + 8.0)
    initial_min_x, initial_max_x = min(start.x, end.x) - padding, max(start.x, end.x) + padding
    initial_min_y, initial_max_y = min(start.y, end.y) - padding, max(start.y, end.y) + padding
    relaxed_clearance_ids = relaxed_clearance_ids or set()
    obstacle_bounds = []
    for xref, rect in rects.items():
        if xref in ignored:
            continue
        obstacle_clearance = 0.0 if xref in relaxed_clearance_ids else clearance
        bounds = (rect.x - obstacle_clearance,
                  rect.x + rect.width + obstacle_clearance,
                  rect.y - obstacle_clearance,
                  rect.y + rect.height + obstacle_clearance)
        if (bounds[1] >= initial_min_x and bounds[0] <= initial_max_x
                and bounds[3] >= initial_min_y and bounds[2] <= initial_max_y):
            obstacle_bounds.append(bounds)
    min_x = min([start.x, end.x] + [item[0] for item in obstacle_bounds]) - padding
    max_x = max([start.x, end.x] + [item[1] for item in obstacle_bounds]) + padding
    # Include free channels above and below both ports. Restricting the grid to
    # the endpoint interval can disconnect it; the old fallback then drew a
    # horizontal segment directly along the source box edge, creating apparent
    # dead ends and coincident family lines.
    min_y = min([start.y, end.y] + [item[2] for item in obstacle_bounds]) - padding
    if minimum_y is not None:
        min_y = max(min_y, minimum_y)
    max_y = max([start.y, end.y] + [item[3] for item in obstacle_bounds]) + padding
    obstacles = []
    obstacles = list(obstacle_bounds)
    xs = {start.x, end.x, min_x, max_x}
    ys = {start.y, end.y, min_y, max_y}
    for left, right, top, bottom in obstacles:
        xs.update((left, right))
        clipped_top = max(min_y, top)
        clipped_bottom = max(min_y, min(max_y, bottom))
        if clipped_top <= clipped_bottom:
            ys.update((clipped_top, clipped_bottom))
    xs = sorted(xs)
    ys = sorted(ys)

    def interval_index(intervals):
        ordered = sorted(intervals)
        starts = []
        prefix_max_end = []
        maximum = float("-inf")
        for first, last in ordered:
            starts.append(first)
            maximum = max(maximum, last)
            prefix_max_end.append(maximum)
        return starts, prefix_max_end

    def point_inside(index, value):
        starts, prefix_max_end = index
        position = bisect_right(starts, value) - 1
        return position >= 0 and prefix_max_end[position] > value

    def interval_overlaps(index, low, high):
        starts, prefix_max_end = index
        position = bisect_left(starts, high) - 1
        return position >= 0 and prefix_max_end[position] > low

    # Routing grids contain O(n²) candidate points. Scanning every obstacle
    # for every point/segment made each route O(n³), then repeated that work
    # for every spouse and family branch. Pre-index active obstacle spans for
    # each grid row/column so occupancy queries are logarithmic instead.
    horizontal_obstacles = {
        y: interval_index((left, right)
                          for left, right, top, bottom in obstacles
                          if top < y < bottom)
        for y in ys
    }
    vertical_obstacles = {
        x: interval_index((top, bottom)
                          for left, right, top, bottom in obstacles
                          if left < x < right)
        for x in xs
    }

    def blocked(x, y):
        return point_inside(vertical_obstacles[x], y)

    def clear_horizontal(y, x1, x2):
        low, high = sorted((x1, x2))
        return not interval_overlaps(horizontal_obstacles[y], low, high)

    def clear_vertical(x, y1, y2):
        low, high = sorted((y1, y2))
        return not interval_overlaps(vertical_obstacles[x], low, high)

    adjacency: dict[tuple[int, int], list[tuple[tuple[int, int], str, float]]] = defaultdict(list)
    for iy, y in enumerate(ys):
        valid = [ix for ix, x in enumerate(xs) if not blocked(x, y)]
        for first_ix, second_ix in zip(valid, valid[1:]):
            x1, x2 = xs[first_ix], xs[second_ix]
            if clear_horizontal(y, x1, x2):
                a, b = (first_ix, iy), (second_ix, iy)
                distance = abs(x2 - x1)
                adjacency[a].append((b, "h", distance))
                adjacency[b].append((a, "h", distance))
    for ix, x in enumerate(xs):
        valid = [iy for iy, y in enumerate(ys) if not blocked(x, y)]
        for first_iy, second_iy in zip(valid, valid[1:]):
            y1, y2 = ys[first_iy], ys[second_iy]
            if clear_vertical(x, y1, y2):
                a, b = (ix, first_iy), (ix, second_iy)
                distance = abs(y2 - y1)
                adjacency[a].append((b, "v", distance))
                adjacency[b].append((a, "v", distance))

    start_node = (xs.index(start.x), ys.index(start.y))
    end_node = (xs.index(end.x), ys.index(end.y))
    initial = (start_node, "")
    distances = {initial: 0.0}
    previous = {}
    queue = [(abs(end.x - start.x) + abs(end.y - start.y), 0.0, initial)]
    goal = None
    while queue:
        _estimate, cost, state = heapq.heappop(queue)
        if cost != distances.get(state):
            continue
        node, previous_direction = state
        if node == end_node:
            goal = state
            break
        for neighbor, direction, length in adjacency.get(node, ()):
            bend_cost = 18.0 if previous_direction and direction != previous_direction else 0.0
            next_cost = cost + length + bend_cost
            next_state = (neighbor, direction)
            if next_cost >= distances.get(next_state, float("inf")):
                continue
            distances[next_state] = next_cost
            previous[next_state] = state
            x, y = xs[neighbor[0]], ys[neighbor[1]]
            heuristic = abs(end.x - x) + abs(end.y - y)
            heapq.heappush(queue, (next_cost + heuristic, next_cost, next_state))
    if goal is None:
        raise RuntimeError(
            tr('Kein hindernisfreier orthogonaler Weg zwischen den Familienanschlüssen gefunden')
        )
    path = []
    while goal != initial:
        node, _direction = goal
        path.append(LayoutPoint(xs[node[0]], ys[node[1]]))
        goal = previous[goal]
    path.append(start)
    path.reverse()
    simplified = []
    for point in path:
        simplified.append(point)
        while len(simplified) >= 3:
            first, middle, last = simplified[-3:]
            if ((first.x == middle.x == last.x)
                    or (first.y == middle.y == last.y)):
                simplified.pop(-2)
            else:
                break
    return tuple(simplified)


def _family_rail_route(edge, rects: dict[str, LayoutRect], lane_y: float,
                       clearance: float) -> tuple[LayoutPoint, ...]:
    """Use straight person spines unless a box blocks one of the segments."""
    source, target = rects[edge.source_xref], rects[edge.target_xref]
    start = LayoutPoint(source.x + source.width / 2.0,
                        source.y + source.height)
    end = LayoutPoint(target.x + target.width / 2.0, target.y)
    approach_y = end.y - clearance
    rail_y = min(lane_y, approach_y)
    rail_points = _orthogonalize((
        start, LayoutPoint(start.x, rail_y),
        LayoutPoint(end.x, rail_y), LayoutPoint(end.x, approach_y), end,
    ))
    ignored = {edge.source_xref, edge.target_xref}
    blocked = False
    for first, second in zip(rail_points, rail_points[1:]):
        for xref, rect in rects.items():
            if xref in ignored:
                continue
            left, right = rect.x - clearance, rect.x + rect.width + clearance
            top, bottom = rect.y - clearance, rect.y + rect.height + clearance
            if first.x == second.x:
                low, high = sorted((first.y, second.y))
                if left < first.x < right and max(low, top) < min(high, bottom):
                    blocked = True
                    break
            else:
                low, high = sorted((first.x, second.x))
                if top < first.y < bottom and max(low, left) < min(high, right):
                    blocked = True
                    break
        if blocked:
            break
    return (_route_around_objects(start, end, rects, ignored, clearance)
            if blocked else rail_points)


def _family_route_hint(edge, rects: dict[str, LayoutRect], lane_y: float,
                       clearance: float) -> tuple[LayoutPoint, ...]:
    """Return a route hint; final family routing is rebuilt as one bus later.

    The standard engine's renderer routes the complete family topology, not
    these per-edge hints. A blocked hint must therefore not abort layout
    generation before the shared family router can find a valid bus.
    """
    try:
        return _family_rail_route(edge, rects, lane_y, clearance)
    except RuntimeError:
        source, target = rects[edge.source_xref], rects[edge.target_xref]
        start = LayoutPoint(source.x + source.width / 2.0,
                            source.y + source.height)
        end = LayoutPoint(target.x + target.width / 2.0, target.y)
        return _orthogonalize((
            start, LayoutPoint(start.x, lane_y),
            LayoutPoint(end.x, lane_y), end,
        ))


def _child_approach_lane(approach_x: float, target_x: float,
                         target_y: float, lane_y: float,
                         rects: dict[str, LayoutRect], ignored: set[str],
                         clearance: float) -> float:
    """Find a clear horizontal approach immediately above the child box."""
    maximum_y = target_y - clearance
    candidates = {maximum_y, lane_y}
    for xref, rect in rects.items():
        if xref in ignored:
            continue
        candidates.add(rect.y - clearance - 0.1)
        candidates.add(rect.y + rect.height + clearance + 0.1)
    valid = [y for y in candidates if lane_y <= y <= maximum_y
             and _horizontal_clear(y, approach_x, target_x,
                                   rects, ignored, clearance)]
    return max(valid, default=maximum_y)


def _partner_route(edge, rects: dict[str, LayoutRect],
                   clearance: float,
                   port_offsets: dict[str, float] | None = None
                   ) -> tuple[LayoutPoint, ...]:
    """Join partners without using a person-centred ancestor/child stem.

    Same-row partners are connected side-to-side when the gap is clear. This
    keeps the marriage line out of the top/bottom ports reserved for family
    branches. If another person occupies that gap, route around the obstacle.
    """
    first, second = rects[edge.source_xref], rects[edge.target_xref]
    port_offsets = port_offsets or {}
    first_offset = port_offsets.get(edge.source_xref, clearance)
    second_offset = port_offsets.get(edge.target_xref, clearance)
    first_y, second_y = first.y + first.height / 2.0, second.y + second.height / 2.0
    first_x, second_x = first.x + first.width / 2.0, second.x + second.width / 2.0
    if (abs(first_y - second_y) < 0.1
            and first_offset <= clearance + 0.01
            and second_offset <= clearance + 0.01):
        left, right = (first, second) if first_x <= second_x else (second, first)
        start = LayoutPoint(left.x + left.width, first_y)
        end = LayoutPoint(right.x, second_y)
        intervening = any(
            xref not in {edge.source_xref, edge.target_xref}
            and max(start.x, rect.x) < min(end.x, rect.x + rect.width)
            and rect.y < first_y < rect.y + rect.height
            for xref, rect in rects.items()
        )
        if not intervening:
            return (start, end)

    # When partners occupy different birth-year rows, routing from the right
    # side of one box to the left side of the other can cross the second box
    # whenever their horizontal projections overlap. Route between clearance
    # ports instead, treating both partner boxes as obstacles. The short stubs
    # connect those ports to the corresponding box sides.
    candidates = []

    def consider_route(route):
        route = _orthogonalize(route)
        for segment_index, (point_a, point_b) in enumerate(zip(route, route[1:])):
            allowed_endpoint = set()
            if segment_index == 0:
                allowed_endpoint.add(edge.source_xref)
            if segment_index == len(route) - 2:
                allowed_endpoint.add(edge.target_xref)
            for xref, rect in rects.items():
                if xref in allowed_endpoint:
                    continue
                left, right = rect.x - clearance, rect.x + rect.width + clearance
                top, bottom = rect.y - clearance, rect.y + rect.height + clearance
                if point_a.x == point_b.x:
                    low, high = sorted((point_a.y, point_b.y))
                    if left < point_a.x < right and max(low, top) < min(high, bottom):
                        return
                else:
                    low, high = sorted((point_a.x, point_b.x))
                    if top < point_a.y < bottom and max(low, left) < min(high, right):
                        return
        length = sum(abs(a.x - b.x) + abs(a.y - b.y)
                     for a, b in zip(route, route[1:]))
        bends = max(0, len(route) - 2)
        candidates.append((length + bends * 18.0, route))

    # Most couples are close together and have a clear direct orthogonal
    # connector. Try inexpensive elbows and a lower-side local detour before
    # constructing the full visibility grid. The latter grows quadratically
    # with the number of boxes and was being rebuilt for every spouse edge.
    # Keep trial detours local to this couple. Using the whole canvas boundary
    # here produced huge U-shaped spouse links; _marriage_anchor then chose
    # their long remote segment as the child branch point, visually joining
    # unrelated families across the page.
    local_left = min(first.x, second.x,
                     first.x - first_offset, second.x - second_offset) - clearance - 1.0
    local_right = max(first.x + first.width, second.x + second.width,
                      first.x + first.width + first_offset,
                      second.x + second.width + second_offset) + clearance + 1.0
    local_bottom = max(first.y + first.height,
                       second.y + second.height) + clearance + 1.0
    for first_side in ("left", "right"):
        for second_side in ("left", "right"):
            def ports(side, rect, offset):
                if side == "left":
                    return (LayoutPoint(rect.x, rect.y + rect.height / 2.0),
                            LayoutPoint(rect.x - offset,
                                        rect.y + rect.height / 2.0))
                return (LayoutPoint(rect.x + rect.width,
                                    rect.y + rect.height / 2.0),
                        LayoutPoint(rect.x + rect.width + offset,
                                    rect.y + rect.height / 2.0))

            first_port, first_outer = ports(first_side, first, first_offset)
            second_port, second_outer = ports(second_side, second, second_offset)
            middle_candidates = (
                (first_outer, LayoutPoint(second_outer.x, first_outer.y), second_outer),
                (first_outer, LayoutPoint(first_outer.x, second_outer.y), second_outer),
                (first_outer, LayoutPoint(local_left, first_outer.y),
                 LayoutPoint(local_left, second_outer.y), second_outer),
                (first_outer, LayoutPoint(local_right, first_outer.y),
                 LayoutPoint(local_right, second_outer.y), second_outer),
                (first_outer, LayoutPoint(first_outer.x, local_bottom),
                 LayoutPoint(second_outer.x, local_bottom), second_outer),
            )
            for middle in middle_candidates:
                consider_route((first_port, *middle, second_port))
    if candidates:
        return min(candidates, key=lambda item: item[0])[1]

    for first_side in ("left", "right"):
        for second_side in ("left", "right"):
            def ports(side, rect, offset):
                if side == "left":
                    return (LayoutPoint(rect.x, rect.y + rect.height / 2.0),
                            LayoutPoint(rect.x - offset,
                                        rect.y + rect.height / 2.0))
                return (LayoutPoint(rect.x + rect.width,
                                    rect.y + rect.height / 2.0),
                        LayoutPoint(rect.x + rect.width + offset,
                                    rect.y + rect.height / 2.0))

            first_port, first_outer = ports(first_side, first, first_offset)
            second_port, second_outer = ports(second_side, second, second_offset)
            try:
                middle = _route_around_objects(
                    first_outer, second_outer, rects, set(), clearance,
                    minimum_y=min(first_outer.y, second_outer.y),
                )
            except RuntimeError:
                continue
            route = _orthogonalize((first_port, *middle, second_port))
            # Reject any attachment stub or route that penetrates a third
            # person's clearance envelope. Partner boxes themselves are
            # allowed only at the route's two boundary ports.
            blocked = False
            for segment_index, (point_a, point_b) in enumerate(zip(route, route[1:])):
                allowed_endpoint = set()
                if segment_index == 0:
                    allowed_endpoint.add(edge.source_xref)
                if segment_index == len(route) - 2:
                    allowed_endpoint.add(edge.target_xref)
                for xref, rect in rects.items():
                    if xref in allowed_endpoint:
                        continue
                    left, right = rect.x - clearance, rect.x + rect.width + clearance
                    top, bottom = rect.y - clearance, rect.y + rect.height + clearance
                    if point_a.x == point_b.x:
                        low, high = sorted((point_a.y, point_b.y))
                        if left < point_a.x < right and max(low, top) < min(high, bottom):
                            blocked = True
                            break
                    else:
                        low, high = sorted((point_a.x, point_b.x))
                        if top < point_a.y < bottom and max(low, left) < min(high, right):
                            blocked = True
                            break
                if blocked:
                    break
            if blocked:
                continue
            length = sum(abs(a.x - b.x) + abs(a.y - b.y)
                         for a, b in zip(route, route[1:]))
            bends = max(0, len(route) - 2)
            candidates.append((length + bends * 18.0, route))
    if candidates:
        return min(candidates, key=lambda item: item[0])[1]

    # This should be rare, but never permit a partner connector to cut through
    # an endpoint box as the previous side-port heuristic did.
    raise RuntimeError(tr('Kein kollisionsfreier Partneranschluss gefunden'))


def _partner_routes(layout: LayoutInput, rects: dict[str, LayoutRect],
                    clearance: float, parallel_spacing: float,
                    diagnostics: list[str] | None = None
                    ) -> dict[str, tuple[LayoutPoint, ...]]:
    """Route multi-partner connections through separate side channels.

    Graphviz can place spouse boxes so tightly around other boxes that the
    requested object clearance leaves no visibility-grid path. Retry the
    complete partner set with progressively smaller *box* clearance before
    failing. Partner lane offsets still use the configured parallel spacing.
    """
    partners: dict[str, list[tuple[str, object]]] = defaultdict(list)
    edges = [edge for edge in layout.edges
             if edge.relationship_type in {"marriage", "partnership"}]
    for edge in edges:
        partners[edge.source_xref].append((edge.target_xref, edge))
        partners[edge.target_xref].append((edge.source_xref, edge))
    partner_slots: dict[str, dict[str, int]] = defaultdict(dict)
    for person_xref, linked in partners.items():
        linked.sort(key=lambda item: (
            rects[item[0]].y + rects[item[0]].height / 2.0,
            rects[item[0]].x + rects[item[0]].width / 2.0,
            item[1].family_xref, item[1].edge_id,
        ))
        for slot, (_other_xref, edge) in enumerate(linked):
            partner_slots[person_xref][edge.edge_id] = slot

    clearances = []
    for candidate in (clearance, min(clearance, 4.0), min(clearance, 1.0), 0.0):
        candidate = max(0.0, candidate)
        if not any(abs(candidate - existing) < 0.01 for existing in clearances):
            clearances.append(candidate)
    result = {}
    minimum_used_clearance = clearance
    for edge in edges:
        last_error = None
        for route_clearance in clearances:
            offsets = {
                edge.source_xref: route_clearance
                + partner_slots[edge.source_xref][edge.edge_id] * parallel_spacing,
                edge.target_xref: route_clearance
                + partner_slots[edge.target_xref][edge.edge_id] * parallel_spacing,
            }
            try:
                result[edge.edge_id] = _partner_route(
                    edge, rects, route_clearance, offsets,
                )
                minimum_used_clearance = min(minimum_used_clearance,
                                             route_clearance)
                break
            except RuntimeError as error:
                last_error = error
        else:
            raise RuntimeError(
                tr('Kein kollisionsfreier Partneranschluss gefunden; auch mit reduziertem Objektabstand war keine Route möglich.')
            ) from last_error
    if minimum_used_clearance + 0.01 < clearance and diagnostics is not None:
        diagnostics.append(
            tr('Für einzelne Partnerkanten war der eingestellte Objektabstand nicht routbar; mindestens eine Route benötigte {0} statt {1} Layoutpunkten.', f'{minimum_used_clearance:g}', f'{clearance:g}')
        )
    return result


def _order_layers(layout: LayoutInput, ranks: dict[str, int],
                  layers: dict[int, list[str]]) -> None:
    """Apply deterministic weighted barycentric and explicit line grouping."""
    profile = layout.options.profile
    if profile.crossing_minimization == 0 and profile.keep_name_line_together == 0 and profile.keep_male_line_together == 0:
        for values in layers.values():
            values.sort()
        return
    nodes = {node.xref: node for node in layout.nodes}
    parents: dict[str, set[str]] = defaultdict(set)
    children: dict[str, set[str]] = defaultdict(set)
    for edge in layout.edges:
        if edge.relationship_type in _PARENT_CHILD_TYPES and ranks.get(edge.target_xref, 0) > ranks.get(edge.source_xref, 0):
            children[edge.source_xref].add(edge.target_xref)
            parents[edge.target_xref].add(edge.source_xref)

    memberships: dict[str, dict[str, set[str]]] = {"name": defaultdict(set), "male": defaultdict(set)}
    for node in layout.nodes:
        for group in node.name_line_ids:
            memberships["name"][group].add(node.xref)
        for group in node.male_line_ids:
            memberships["male"][group].add(node.xref)

    # Alternating sweeps settle on a stable order while preserving all nodes.
    for _ in range(4):
        for rank in sorted(layers)[1:]:
            previous = layers[rank - 1]
            position = {xref: index for index, xref in enumerate(previous)}
            layers[rank] = _sort_one_layer(
                layers[rank], parents, position, nodes, memberships, profile
            )
        for rank in sorted(layers, reverse=True)[:-1]:
            following = layers[rank + 1]
            position = {xref: index for index, xref in enumerate(following)}
            layers[rank] = _sort_one_layer(
                layers[rank], children, position, nodes, memberships, profile
            )
    for rank, values in layers.items():
        position = {xref: index for index, xref in enumerate(values)}
        layers[rank] = _sort_one_layer(values, {}, position, nodes, memberships, profile)

    # Keep documented couples together on the same generation row. Treat
    # uncomplicated pairs as a small ordering unit, then retain the optimized
    # position of each unit. This affects geometry only.
    partner_neighbors: dict[str, set[str]] = defaultdict(set)
    for edge in layout.edges:
        if edge.relationship_type in {"marriage", "partnership"}:
            partner_neighbors[edge.source_xref].add(edge.target_xref)
            partner_neighbors[edge.target_xref].add(edge.source_xref)
    for rank, values in layers.items():
        value_set = set(values)
        claimed: set[str] = set()
        units: list[tuple[float, tuple[str, ...]]] = []
        index_by_id = {xref: index for index, xref in enumerate(values)}
        for xref in values:
            if xref in claimed:
                continue
            candidates = sorted(partner_neighbors.get(xref, set()) & value_set)
            # Only collapse a mutually unique partner pair; people with
            # multiple documented partners remain independently sortable.
            if len(candidates) == 1 and len(partner_neighbors.get(candidates[0], ())) == 1:
                partner = candidates[0]
                unit = tuple(sorted((xref, partner), key=index_by_id.__getitem__))
            else:
                unit = (xref,)
            claimed.update(unit)
            units.append((sum(index_by_id[item] for item in unit) / len(unit), unit))

        # Keep siblings from one GEDCOM family together as a layer-ordering
        # group. Overlapping sibling groups are merged for display ordering;
        # this never adds or removes a person or relationship.
        unit_of = {xref: index for index, (_position, unit) in enumerate(units)
                   for xref in unit}
        parent = list(range(len(units)))

        def find_unit(index: int) -> int:
            while parent[index] != index:
                parent[index] = parent[parent[index]]
                index = parent[index]
            return index

        def union_units(first: int, second: int) -> None:
            first_root, second_root = find_unit(first), find_unit(second)
            if first_root != second_root:
                parent[max(first_root, second_root)] = min(first_root, second_root)

        family_children: dict[str, set[str]] = defaultdict(set)
        for edge in layout.edges:
            if (edge.relationship_type in _PARENT_CHILD_TYPES and edge.family_xref
                    and ranks.get(edge.target_xref) == rank and edge.target_xref in unit_of):
                family_children[edge.family_xref].add(edge.target_xref)
        for children_in_family in family_children.values():
            child_units = sorted({unit_of[xref] for xref in children_in_family})
            for other in child_units[1:]:
                union_units(child_units[0], other)

        clusters: dict[int, list[int]] = defaultdict(list)
        for index, (_position, _unit) in enumerate(units):
            clusters[find_unit(index)].append(index)
        ordered_clusters = sorted(
            clusters.values(),
            key=lambda cluster: (sum(units[index][0] for index in cluster) / len(cluster),
                                 min(units[index][1] for index in cluster)),
        )
        layers[rank] = [xref for cluster in ordered_clusters
                        for unit_index in sorted(cluster, key=lambda i: units[i][0])
                        for xref in units[unit_index][1]]


def _sort_one_layer(xrefs, neighbors, reference_position, nodes, memberships, profile):
    current_position = {xref: index for index, xref in enumerate(xrefs)}
    targets: dict[str, tuple] = {}
    for xref in xrefs:
        adjacent = [reference_position[item] for item in neighbors.get(xref, ())
                    if item in reference_position]
        cross_target = (sum(adjacent) / len(adjacent) if adjacent
                        else float(current_position[xref]))
        terms = [(profile.crossing_minimization, cross_target)]
        node = nodes[xref]
        for field, weight in (("name_line_ids", profile.keep_name_line_together),
                              ("male_line_ids", profile.keep_male_line_together)):
            if weight <= 0:
                continue
            group_positions = [
                current_position[member]
                for group in getattr(node, field)
                for member in memberships["name" if field == "name_line_ids" else "male"][group]
                if member in current_position and member != xref
            ]
            if group_positions:
                terms.append((weight, sum(group_positions) / len(group_positions)))
        total = sum(weight for weight, _target in terms)
        name_groups = tuple(sorted(node.name_line_ids)) if profile.keep_name_line_together else ()
        male_groups = tuple(sorted(node.male_line_ids)) if profile.keep_male_line_together else ()
        targets[xref] = (
            sum(weight * target for weight, target in terms) / total if total else float(current_position[xref]),
            name_groups, male_groups, current_position[xref],
        )
    if max(profile.keep_name_line_together, profile.keep_male_line_together) > profile.crossing_minimization:
        prioritize_name = profile.keep_name_line_together >= profile.keep_male_line_together
        def key(xref):
            node = nodes[xref]
            groups = node.name_line_ids if prioritize_name else node.male_line_ids
            cluster = (0, tuple(sorted(groups))) if groups else (1, ())
            return (cluster, *targets[xref], xref)
        return sorted(xrefs, key=key)
    return sorted(xrefs, key=lambda xref: (*targets[xref], xref))


def _find_graphviz_dot() -> str | None:
    """Locate the optional Graphviz executable on Windows or other platforms."""
    found = shutil.which("dot")
    if found:
        return found
    if os.name == "nt":
        for program_files in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
            if program_files:
                candidate = os.path.join(program_files, "Graphviz", "bin", "dot.exe")
                if os.path.isfile(candidate):
                    return candidate
    return None


def _graphviz_layout(layout: LayoutInput, ranks: dict[str, int],
                     diagnostics: tuple[str, ...]) -> LayoutResult | None:
    """Use Graphviz dot for global family grouping and orthogonal edge routing.

    Family junctions and invisible sibling-order edges influence placement
    only. The returned visible node and edge IDs remain exactly those in the
    immutable LayoutInput.
    """
    dot = _find_graphviz_dot()
    if not dot or diagnostics or layout.options.profile.crossing_minimization <= 0:
        return None

    profile = layout.options.profile
    minimum_channel_gap = (
        2.0 * layout.options.vertical_object_clearance
        + layout.options.parallel_line_spacing
    )
    horizontal_gap = max(
        6.0, minimum_channel_gap,
        layout.options.horizontal_gap /
        (1.0 + profile.compactness * 0.1 + profile.width_minimization * 0.15)
    )
    vertical_gap = layout.options.vertical_gap
    nodes = {node.xref: node for node in layout.nodes}
    ordered_ids = sorted(nodes)
    node_name = {xref: f"P{index}" for index, xref in enumerate(ordered_ids)}
    edge_name = {edge.edge_id: f"E{index}" for index, edge in enumerate(
        sorted(layout.edges, key=lambda item: item.edge_id))}
    node_index_by_name = {name: xref for xref, name in node_name.items()}

    def quote(value: str) -> str:
        return json.dumps(value, ensure_ascii=False)

    # Estimate the same visible boxes that the Qt/SVG/PDF renderers will draw.
    size_by_id = {xref: _node_size(node.label, layout.options.node_scale)
                  for xref, node in nodes.items()}
    lines = [
        "digraph Ahnentafel {",
        ("graph [rankdir=TB, splines=ortho, concentrate=false, "
         f'nodesep="{horizontal_gap / 72.0:.4f}", ranksep="{vertical_gap / 72.0:.4f}", '
         'pad="0.20", outputorder=edgesfirst];'),
        ("node [shape=box, fixedsize=true, style=filled, fillcolor=white, "
         'color="#526273", penwidth=0.8, fontname="Arial", fontsize=11, margin="0.08,0.05"];'),
        ("edge [dir=none, arrowhead=none, color=\"#607487\", penwidth=0.8, "
         'weight="1"];'),
    ]
    for xref in ordered_ids:
        width, height = size_by_id[xref]
        label = nodes[xref].label or xref
        lines.append(
            f"{node_name[xref]} [label={quote(label)}, "
            f'width="{width / 72.0:.4f}", height="{height / 72.0:.4f}"];'
        )

    # Reserve an intermediate rank for every invisible family junction. This
    # keeps person generations aligned while allowing parent -> family -> child
    # routing without contradictory same-rank constraints.
    graphviz_ranks = {xref: rank * 2 for xref, rank in ranks.items()}
    for rank in sorted(set(graphviz_ranks.values())):
        members = [node_name[xref] for xref in ordered_ids if graphviz_ranks[xref] == rank]
        if len(members) > 1:
            lines.append("{ rank=same; " + "; ".join(members) + "; }")

    parent_types = _PARENT_CHILD_TYPES
    edges_by_family: dict[tuple[str, str], list] = defaultdict(list)
    for edge in layout.edges:
        if edge.relationship_type in parent_types:
            family_key = _family_key(edge)
            edges_by_family[family_key].append(edge)
    family_node_names: dict[tuple[str, str], str] = {}
    family_source_route_names: dict[tuple[tuple[str, str], str], str] = {}
    family_child_route_names: dict[tuple[tuple[str, str], str], str] = {}
    family_route_for_edge: dict[str, tuple[tuple[str, str], str, str]] = {}

    # Family junctions replace long direct parent-child lines. They remain
    # invisible layout nodes; visible edge routes are composed through the
    # junction so siblings share only their true family connection.
    for family_index, (family_key, family_edges) in enumerate(sorted(edges_by_family.items())):
        junction = f"F{family_index}"
        family_node_names[family_key] = junction
        lines.append(f'{junction} [shape=point, label="", width="0.02", height="0.02", style=invis];')
        parent_ids = sorted({edge.source_xref for edge in family_edges})
        child_ids = sorted({edge.target_xref for edge in family_edges})
        for parent_index, parent_xref in enumerate(parent_ids):
            route_id = f"HP{family_index}_{parent_index}"
            family_source_route_names[(family_key, parent_xref)] = route_id
            lines.append(
                f"{node_name[parent_xref]} -> {junction} "
                f'[id={quote(route_id)}, style=invis, arrowhead=none, '
                f'tailport=s, weight="8", minlen="1"];'
            )
        for child_index, child_xref in enumerate(child_ids):
            route_id = f"HC{family_index}_{child_index}"
            family_child_route_names[(family_key, child_xref)] = route_id
            lines.append(
                f"{junction} -> {node_name[child_xref]} "
                f'[id={quote(route_id)}, style=invis, arrowhead=none, '
                f'headport=n, weight="8", minlen="1"];'
            )
        for edge in family_edges:
            family_route_for_edge[edge.edge_id] = (family_key, edge.source_xref, edge.target_xref)
        child_rank_values = {graphviz_ranks[xref] for xref in child_ids}
        if len(child_ids) > 1 and len(child_rank_values) == 1:
            child_nodes = [node_name[xref] for xref in child_ids]
            lines.append("{ rank=same; " + "; ".join(child_nodes) + "; }")
            weight = max(1.0, profile.crossing_minimization * 4.0)
            for first, second in zip(child_nodes, child_nodes[1:]):
                lines.append(
                    f'{first} -> {second} [style=invis, arrowhead=none, '
                    f'constraint=false, weight="{weight:.2f}"];'
                )

    # Explicit project line groups are soft ordering hints, never rank rules.
    for field_name, weight in (("name_line_ids", profile.keep_name_line_together),
                               ("male_line_ids", profile.keep_male_line_together)):
        if weight <= 0:
            continue
        groups: dict[tuple[str, int], list[str]] = defaultdict(list)
        for xref, node in nodes.items():
            for group_id in getattr(node, field_name):
                groups[(group_id, ranks[xref])].append(xref)
        for members in groups.values():
            group_nodes = [node_name[xref] for xref in sorted(set(members))]
            for first, second in zip(group_nodes, group_nodes[1:]):
                lines.append(
                    f'{first} -> {second} [style=invis, arrowhead=none, '
                    f'constraint=false, weight="{weight * 3.0:.2f}"];'
                )

    for edge in sorted(layout.edges, key=lambda item: item.edge_id):
        if edge.relationship_type in parent_types:
            continue
        color = "#7b5aa6" if edge.relationship_type in {"marriage", "partnership"} else "#607487"
        style = "dashed" if edge.relationship_type == "partnership" else "solid"
        # Partner links are visual connectors and do not define generations.
        constraint = ("false" if edge.relationship_type in {"marriage", "partnership"}
                      else "true")
        edge_weight = max(0.1, 1.0 + profile.crossing_minimization * 2.0)
        lines.append(
            f"{node_name[edge.source_xref]} -> {node_name[edge.target_xref]} "
            f"[id={quote(edge_name[edge.edge_id])}, color={quote(color)}, "
            f"style={quote(style)}, constraint={constraint}, weight=\"{edge_weight:.2f}\"];"
        )
    lines.append("}")

    try:
        completed = subprocess.run(
            [dot, "-Tjson"], input="\n".join(lines), text=True,
            encoding="utf-8", capture_output=True, check=True, timeout=60,
        )
        result = json.loads(completed.stdout)
        min_x, min_y, max_x, max_y = map(float, result["bb"].split(","))
        canvas_width, canvas_height = max_x - min_x, max_y - min_y
        rects: dict[str, LayoutRect] = {}
        junction_positions: dict[tuple[str, str], LayoutPoint] = {}
        family_key_by_node = {name: key for key, name in family_node_names.items()}
        for item in result.get("objects", ()):
            if not item.get("pos"):
                continue
            object_name = item.get("name")
            center_x, center_y = map(float, item["pos"].split(","))
            if object_name in family_key_by_node:
                junction_positions[family_key_by_node[object_name]] = LayoutPoint(
                    center_x - min_x, max_y - center_y
                )
                continue
            xref = node_index_by_name.get(object_name)
            if xref is None:
                continue
            width, height = map(float, (item["width"], item["height"]))
            width, height = width * 72.0, height * 72.0
            rects[xref] = LayoutRect(
                center_x - min_x - width / 2.0,
                max_y - center_y - height / 2.0,
                width, height,
            )
        rects, canvas_width = _group_graphviz_partners(
            layout, ranks, rects, horizontal_gap, canvas_width
        )
        rects = _date_adjusted_rects(layout, rects, ranks)
        rects, canvas_width = _spread_rects_by_profile(
            layout, ranks, rects, canvas_width
        )
        rects = _resolve_box_overlaps(layout, rects)
        family_groups, family_slots = _family_slots(layout, ranks, rects)
        family_parent_lanes: dict[tuple[str, str], float] = {}
        family_child_lanes: dict[tuple[str, str], float] = {}
        family_child_lane_blocked: dict[tuple[str, str], bool] = {}
        reserved_family_rails: list[tuple[float, float, float]] = []
        blocked_family_rails = 0
        for family_key, family_edges in edges_by_family.items():
            parent_ids = {edge.source_xref for edge in family_edges}
            child_ids = {edge.target_xref for edge in family_edges}
            parent_rank, child_rank, slot_index, slot_count = family_slots[family_key]
            if child_rank <= parent_rank:
                continue
            anchor = _couple_anchor(layout, family_key[0], parent_ids, rects)
            rail_xs = [rects[x].x + rects[x].width / 2.0 for x in child_ids]
            if anchor is not None:
                rail_xs.append(anchor.x)
                junction_x = anchor.x
            else:
                rail_xs.extend(rects[x].x + rects[x].width / 2.0 for x in parent_ids)
                junction_x = sum(rects[x].x + rects[x].width / 2.0
                                 for x in parent_ids) / len(parent_ids)
            parent_lane, rail_left, rail_right, blocked = _choose_family_rail_y(
                parent_ids, child_ids, slot_index, slot_count, rects,
                layout.options, reserved_family_rails,
                (min(rail_xs), max(rail_xs)),
            )
            blocked_family_rails += int(blocked)
            reserved_family_rails.append((rail_left, rail_right, parent_lane))
            junction_positions[family_key] = LayoutPoint(
                junction_x, parent_lane
            )
            family_parent_lanes[family_key] = parent_lane
            family_child_lanes[family_key] = parent_lane
            family_child_lane_blocked[family_key] = blocked
        if blocked_family_rails:
            diagnostics = tuple(diagnostics) + (
                tr('Für {0} Familienverbindung(en) war zwischen den Generationen kein hindernisfreier Familienkanal verfügbar.', f'{blocked_family_rails}'),
            )
        edge_ids = {name: edge_id for edge_id, name in edge_name.items()}
        parsed_routes: dict[str, tuple[LayoutPoint, ...]] = {}
        for item in result.get("edges", ()):
            route_name = item.get("id", "")
            raw_position = item.get("pos", "")
            if not route_name or not raw_position:
                continue
            route_points: list[LayoutPoint] = []
            for token in raw_position.split():
                parts = token.split(",")
                if len(parts) < 2:
                    continue
                try:
                    point_x, point_y = float(parts[-2]), float(parts[-1])
                except ValueError:
                    continue
                point = LayoutPoint(point_x - min_x, max_y - point_y)
                if not route_points or abs(point.x - route_points[-1].x) + abs(point.y - route_points[-1].y) > 0.05:
                    route_points.append(point)
            simplified: list[LayoutPoint] = []
            for point in route_points:
                simplified.append(point)
                while len(simplified) >= 3:
                    first, middle, last = simplified[-3:]
                    vertical = (abs(first.x - middle.x) < 0.1
                                and abs(middle.x - last.x) < 0.1)
                    horizontal = (abs(first.y - middle.y) < 0.1
                                  and abs(middle.y - last.y) < 0.1)
                    if vertical or horizontal:
                        simplified.pop(-2)
                    else:
                        break
            route_points = simplified
            if len(route_points) >= 2:
                parsed_routes[route_name] = tuple(route_points)

        partner_routes = _partner_routes(
            layout, rects, layout.options.vertical_object_clearance,
            layout.options.parallel_line_spacing,
        )
        routes: dict[str, LayoutRoute] = {}
        for edge in layout.edges:
            family_route = family_route_for_edge.get(edge.edge_id)
            if family_route and family_route[0] in family_parent_lanes:
                family_key, parent_xref, child_xref = family_route
                parent_lane = family_parent_lanes[family_key]
                routes[edge.edge_id] = LayoutRoute(
                    edge.edge_id, _family_route_hint(
                        edge, rects, parent_lane,
                        layout.options.vertical_object_clearance,
                    )
                )
            else:
                source, target = rects[edge.source_xref], rects[edge.target_xref]
                if edge.relationship_type in {"marriage", "partnership"}:
                    points = partner_routes[edge.edge_id]
                else:
                    start = LayoutPoint(source.x + source.width / 2.0,
                                        source.y + source.height)
                    end = LayoutPoint(target.x + target.width / 2.0, target.y)
                    middle_y = (start.y + end.y) / 2.0
                    points = (start, LayoutPoint(start.x, middle_y),
                              LayoutPoint(end.x, middle_y), end)
                routes[edge.edge_id] = LayoutRoute(edge.edge_id, _orthogonalize(points))

        if set(rects) != set(nodes) or set(routes) != set(edge_name):
            return None
        canvas_height = max(
            [rect.y + rect.height for rect in rects.values()]
            + [point.y for route in routes.values() for point in route.points]
            + [0.0]
        )
        canvas_width = max(
            canvas_width,
            max((rect.x + rect.width for rect in rects.values()), default=0.0) + 16.0,
            max((point.x for route in routes.values() for point in route.points), default=0.0) + 16.0,
        )
        family_junctions = tuple(sorted(
            LayoutFamilyJunction(
                family_key[0], family_edges[0].relationship_type, point,
                family_child_lanes[family_key],
                tuple(sorted({edge.source_xref for edge in family_edges})),
                tuple(sorted({edge.target_xref for edge in family_edges})),
                family_child_lane_blocked.get(family_key, False),
            )
            for family_key, family_edges in edges_by_family.items()
            if (point := junction_positions.get(family_key)) is not None
        ))
        return LayoutResult(tuple(sorted(rects.items())),
                            tuple(LayoutRoute(key, _orthogonalize(routes[key].points))
                                  for key in sorted(routes)),
                            canvas_width, canvas_height, diagnostics, family_junctions)
    except (OSError, subprocess.SubprocessError, KeyError, ValueError, TypeError, json.JSONDecodeError):
        return None


def _allow_short_diagonal_branches(layout: LayoutInput,
                                   result: LayoutResult) -> LayoutResult:
    """Add a short diagonal at a parent trunk without changing node placement."""
    parent_edge_ids = {edge.edge_id for edge in layout.edges
                       if edge.relationship_type in _PARENT_CHILD_TYPES}
    routes = []
    changed = False
    for route in result.routes:
        points = list(route.points)
        if route.edge_id in parent_edge_ids and len(points) >= 3:
            for index in range(1, len(points) - 1):
                first, corner, following = points[index - 1:index + 2]
                if (abs(first.x - corner.x) < 0.1 and corner.y > first.y
                        and abs(corner.y - following.y) < 0.1
                        and abs(following.x - corner.x) > 0.1):
                    distance = min(8.0, (corner.y - first.y) / 2.0,
                                   abs(following.x - corner.x) / 2.0)
                    direction = 1.0 if following.x > corner.x else -1.0
                    diagonal_end = LayoutPoint(first.x + direction * distance,
                                               first.y + distance)
                    elbow = LayoutPoint(diagonal_end.x, corner.y)
                    points[index:index + 1] = [diagonal_end, elbow, corner]
                    changed = True
                    break
        routes.append(LayoutRoute(route.edge_id, tuple(points)))
    if not changed:
        return result
    return LayoutResult(result.node_rects, tuple(routes), result.canvas_width,
                        result.canvas_height, result.diagnostics,
                        result.family_junctions, result.marriage_points)


def _expand_rows_until_routes_fit(layout: LayoutInput,
                                  geometry: LayoutResult) -> LayoutResult:
    """Add real generation space when the final family router has no port.

    Routing is not allowed to draw through a person box or silently overlap a
    parallel route. If the selected geometry leaves no legal family approach,
    move the affected child cohort and all younger rows down, then recompute
    spouse connectors. Genealogy and edge identities remain unchanged.
    """
    from .route_rendering import visible_route_segments

    current = geometry
    moved_rows = 0
    for _attempt in range(4):
        try:
            visible_route_segments(layout, current)
            if moved_rows:
                current = LayoutResult(
                    current.node_rects, current.routes, current.canvas_width,
                    current.canvas_height,
                    current.diagnostics + (
                        tr('{0} Generationsabstände wurden für freie Familienanschlüsse erweitert.', f'{moved_rows}'),
                    ), current.family_junctions, current.marriage_points,
                )
            return current
        except RuntimeError as error:
            rects = dict(current.node_rects)
            child_match = re.search(r",\s*(@[^@]+@);", str(error))
            child_ids = [child_match.group(1)] if child_match else []
            if not child_ids:
                parent_ids = set(re.findall(r"@[^@]+@", str(error)))
                child_ids = sorted({
                    edge.target_xref for edge in layout.edges
                    if edge.relationship_type in _PARENT_CHILD_TYPES
                    and edge.source_xref in parent_ids
                })
            child_ids = [xref for xref in child_ids if xref in rects]
            if not child_ids:
                return current
            # Move the blocked child cohort and younger rows, leaving the
            # intermediate rows in place. The resulting free space below
            # those obstacles gives the router a real channel to approach the
            # child without dragging every blocker along with it.
            boundary = min(rects[xref].y for xref in child_ids)
            step = max(
                96.0,
                3.0 * layout.options.vertical_gap,
                2 * layout.options.vertical_object_clearance
                + layout.options.parallel_line_spacing
                + layout.options.minimum_generation_gap,
            )
            child_rows = {rects[xref].y for xref in child_ids}
            affected = {xref for xref, rect in rects.items()
                        if rect.y >= boundary - 0.01
                        or any(abs(rect.y - child_y) < 0.01
                               for child_y in child_rows)}
            if not affected:
                return current
            rects = {
                xref: (LayoutRect(rect.x, rect.y + step, rect.width, rect.height)
                       if xref in affected else rect)
                for xref, rect in rects.items()
            }
            try:
                partner_routes = _partner_routes(
                    layout, rects, layout.options.vertical_object_clearance,
                    layout.options.parallel_line_spacing,
                )
            except RuntimeError:
                return current
            routes = tuple(
                LayoutRoute(route.edge_id, partner_routes[route.edge_id])
                if (edge := next((item for item in layout.edges
                                  if item.edge_id == route.edge_id), None))
                and edge.relationship_type in {"marriage", "partnership"}
                else route
                for route in current.routes
            )
            junctions = tuple(
                LayoutFamilyJunction(
                    junction.family_xref, junction.relationship_type,
                    LayoutPoint(junction.point.x, junction.point.y + step),
                    junction.child_lane_y + step, junction.parent_xrefs,
                    junction.child_xrefs, junction.child_lane_blocked,
                ) if junction.parent_xrefs
                and all(xref in affected for xref in junction.parent_xrefs)
                else junction
                for junction in current.family_junctions
            )
            current = LayoutResult(
                tuple(sorted(rects.items())), routes, current.canvas_width,
                max(current.canvas_height + step,
                    max((rect.y + rect.height for rect in rects.values()),
                        default=0.0)), current.diagnostics, junctions,
                current.marriage_points,
            )
            moved_rows += 1
    return LayoutResult(
        current.node_rects, current.routes, current.canvas_width,
        current.canvas_height,
        current.diagnostics + (
            tr('Warnung: Familienrouting benötigte nach {0} Abstandsvergrößerungen weiterhin einen Konflikt.', f'{moved_rows}'),
        ), current.family_junctions, current.marriage_points,
    )


def layout_graph(layout: LayoutInput) -> LayoutResult:
    """Dispatch to the supported family-grid layout variants."""
    if not layout.nodes:
        return LayoutResult((), (), 0.0, 0.0)

    if layout.options.engine == "family_grid":
        from .layout_engine_family_grid import layout_graph_family_grid
        return layout_graph_family_grid(layout)
    if layout.options.engine == "family_grid_fast":
        from .layout_engine_family_grid import layout_graph_family_grid_fast
        return layout_graph_family_grid_fast(layout)
    raise ValueError(tr('Nicht unterstützte Layout-Engine: {0}', f'{layout.options.engine}'))

