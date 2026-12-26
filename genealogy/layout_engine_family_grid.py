"""New family-junction engine backed by Graphviz's layered orthogonal router.

The graph topology is explicit: a documented partnership is one shared
couple node, and all of that couple's children leave that same node.  Single
parents use one family node.  Graphviz computes placement and routes together;
the resulting segments are stored once and reused verbatim by every exporter.
"""
from __future__ import annotations
from i18n import tr

from collections import defaultdict
from dataclasses import replace
from functools import cache
from itertools import count, groupby
import heapq
import json
import subprocess
import time

from .layout_model import (
    LayoutFamilyJunction, LayoutInput, LayoutPoint, LayoutRect, LayoutResult,
    LayoutRoute,
)
from .routing_index import (IndexedBoxes, IndexedLines, boxes_in_bounds,
                            lines_in_bounds, nearby_boxes, nearby_lines)

_PARENT_TYPES = {"biological_parent_child", "adoptive_parent_child",
                 "social_parent_child"}
_PARTNER_TYPES = {"marriage", "partnership"}


class _FastLayoutUnavailable(RuntimeError):
    """A bounded fast attempt could not prove that every route is valid."""


def _family_generation_ranks(layout: LayoutInput):
    """Assign generation rows while keeping compatible couples together.

    Partner edges form same-row constraints when contracting them does not
    introduce an ancestor/descendant cycle into the parent-child graph. This
    keeps a spouse aligned when only the other spouse has visible ancestors,
    while refusing equality constraints that would make a valid downward
    parent-child ordering impossible in consanguineous pedigrees.
    """
    parent_types = _PARENT_TYPES
    nodes = {node.xref: node for node in layout.nodes}
    parent_edges = set()
    partner_edges = set()
    ranks = {}
    for xref, node in nodes.items():
        observations = [generation for _start, generation in node.generations]
        if node.is_start:
            observations.append(0)
        ranks[xref] = (sum(observations) / len(observations)
                       if observations else 0.0)
    for edge in layout.edges:
        first, second = edge.source_xref, edge.target_xref
        if first not in nodes or second not in nodes:
            continue
        if edge.relationship_type in parent_types:
            parent_edges.add((first, second))
        elif edge.relationship_type in _PARTNER_TYPES:
            partner_edges.add(tuple(sorted((first, second))))

    # Contract partner groups only if the current parent-child graph has no
    # directed path between the two groups. Otherwise same-row placement would
    # contradict a strict ancestor/descendant relationship. Rebuild the small
    # quotient graph for each candidate so transitive partner chains cannot
    # accidentally collapse generations.
    component = {xref: xref for xref in nodes}

    def find(xref):
        root = xref
        while component[root] != root:
            root = component[root]
        while component[xref] != xref:
            next_xref = component[xref]
            component[xref] = root
            xref = next_xref
        return root

    def quotient_children():
        children = defaultdict(set)
        for parent_xref, child_xref in parent_edges:
            parent_group, child_group = find(parent_xref), find(child_xref)
            if parent_group != child_group:
                children[parent_group].add(child_group)
        return children

    def reachable(children, start, target):
        pending = [start]
        seen = {start}
        while pending:
            current = pending.pop()
            if current == target:
                return True
            for child in children.get(current, ()):
                if child not in seen:
                    seen.add(child)
                    pending.append(child)
        return False

    for first, second in sorted(partner_edges):
        first_group, second_group = find(first), find(second)
        if first_group == second_group:
            continue
        children = quotient_children()
        if (reachable(children, first_group, second_group)
                or reachable(children, second_group, first_group)):
            continue
        # A stable representative makes output independent of edge order.
        keep, merge = sorted((first_group, second_group))
        component[merge] = keep

    members = defaultdict(list)
    for xref in nodes:
        members[find(xref)].append(xref)
    group_ranks = {}
    for group, group_members in members.items():
        observations = [
            ranks[xref]
            for xref in group_members
            if nodes[xref].generations or nodes[xref].is_start
        ]
        group_ranks[group] = (
            sum(observations) / len(observations) if observations else 0.0
        )

    children = quotient_children()
    indegree = {group: 0 for group in members}
    for parent_group, child_groups in children.items():
        for child_group in child_groups:
            indegree[child_group] += 1

    # Longest-path relaxation on the quotient graph moves complete couples
    # together and still guarantees a strict row transition for each parent.
    ready = sorted(group for group, degree in indegree.items() if degree == 0)
    order = []
    while ready:
        parent_group = ready.pop(0)
        order.append(parent_group)
        for child_group in sorted(children[parent_group]):
            group_ranks[child_group] = max(
                group_ranks[child_group], group_ranks[parent_group] + 1.0
            )
            indegree[child_group] -= 1
            if indegree[child_group] == 0:
                ready.append(child_group)
                ready.sort()

    cycle_groups = sorted(set(members) - set(order))
    cycle_nodes = sorted(
        xref for group in cycle_groups for xref in members[group]
    )
    diagnostics = []
    if cycle_nodes:
        diagnostics.append(
            tr('Die GEDCOM-Elternbeziehungen enthalten einen Zyklus ({0} Personen); für diese Beziehungen kann keine streng absteigende Generation garantiert werden.', f'{len(cycle_nodes)}')
        )
    minimum = min(group_ranks.values(), default=0.0)
    # Keep every parent-child constraint strict after converting the possibly
    # fractional cohort observations to Graphviz's discrete ranks. Doing the
    # longest-path pass only before rounding is not sufficient: rounding can
    # collapse adjacent fractional ranks onto the same integer row, placing a
    # single-parent family hub below its child. Its required downward-only
    # route then starts below the child and no collision-free path can exist.
    integer_ranks = {
        group: int(round(value - minimum))
        for group, value in group_ranks.items()
    }
    if not cycle_groups:
        for parent_group in order:
            for child_group in sorted(children[parent_group]):
                integer_ranks[child_group] = max(
                    integer_ranks[child_group], integer_ranks[parent_group] + 1
                )
    rank_minimum = min(integer_ranks.values(), default=0)
    integer_ranks = {
        xref: integer_ranks[find(xref)] - rank_minimum for xref in nodes
    }
    return (integer_ranks, tuple(diagnostics), set(cycle_nodes))


class _RoutingGuard(tuple):
    """A reserved track whose ends are not visible bends or endpoints."""


def _point_near_line(point, left, top, right, bottom, distance_squared):
    dx = max(left - point.x, point.x - right, 0.0)
    dy = max(top - point.y, point.y - bottom, 0.0)
    return dx * dx + dy * dy < distance_squared


def _route_step_is_clear(first, second, reserved, spacing, owner, *, raster_step=False):
    """Keep actual ends clear of foreign lines and allow crossings in their interiors."""
    if spacing <= 0:
        return True
    left, right = sorted((first.x, second.x))
    top, bottom = sorted((first.y, second.y))
    vertical = right - left < 0.02
    # Routes are serialized to thousandths of a point.
    distance_squared = max(0.0, spacing - 0.002) ** 2
    for line in nearby_lines(reserved, first, second, spacing):
        other_owner, a, b = line
        if (other_owner == owner
                or a.x < left - spacing and b.x < left - spacing
                or a.x > right + spacing and b.x > right + spacing
                or a.y < top - spacing and b.y < top - spacing
                or a.y > bottom + spacing and b.y > bottom + spacing):
            continue
        other_left, other_right = sorted((a.x, b.x))
        other_top, other_bottom = sorted((a.y, b.y))
        if vertical == (other_right - other_left < 0.02):
            if vertical:
                separation = abs(first.x - a.x)
                overlap = min(bottom, other_bottom) - max(top, other_top)
            else:
                separation = abs(first.y - a.y)
                overlap = min(right, other_right) - max(left, other_left)
            if (overlap > 0.5 and separation < spacing - 0.1
                    or raster_step and not isinstance(line, _RoutingGuard)
                    and overlap > 0 and separation < spacing - 0.002):
                return False
        if isinstance(line, _RoutingGuard):
            continue
        if (_point_near_line(a, left, top, right, bottom, distance_squared)
                or _point_near_line(b, left, top, right, bottom, distance_squared)):
            return False
        if not raster_step and any(
                _point_near_line(point, other_left, other_top, other_right,
                                 other_bottom, distance_squared)
                for point in (first, second)):
            return False
    return True


def _route_segments(points):
    """Merge straight continuations so a split on a rail is not a bend."""
    if not points:
        return
    start = previous = points[0]
    for end in points[1:]:
        if end == previous:
            continue
        if start != previous and not (
                abs(start.x - previous.x) < 0.002 and abs(previous.x - end.x) < 0.002
                and (previous.y - start.y) * (end.y - previous.y) > 0
                or abs(start.y - previous.y) < 0.002 and abs(previous.y - end.y) < 0.002
                and (previous.x - start.x) * (end.x - previous.x) > 0):
            yield start, previous
            start = previous
        previous = end
    if start != previous:
        yield start, previous


def _route_lines_are_clear(points, reserved, spacing, owner):
    return all(_route_step_is_clear(first, second, reserved, spacing, owner)
               for first, second in _route_segments(points))


def _family_route_down(start, end, rects, ignored, clearance,
                       reserved=(), parallel_spacing=8.0, owner=None,
                       preferred_channels=(), max_channels=48,
                       max_approach_lanes=None):
    """Route a child branch from its couple node without ever going upward."""
    if end.y < start.y - 0.05:
        return ()
    if not all(_route_step_is_clear(point, point, reserved, parallel_spacing, owner)
               for point in (start, end)):
        return ()
    ignored = set(ignored)
    obstacles = []
    for xref, rect in rects.items():
        if xref in ignored:
            continue
        obstacles.append((rect.x - clearance, rect.y - clearance,
                          rect.x + rect.width + clearance,
                          rect.y + rect.height + clearance))

    def clear(first, second):
        candidates = obstacles
        if isinstance(rects, IndexedBoxes):
            candidates = (
                (rect.x - clearance, rect.y - clearance,
                 rect.x + rect.width + clearance, rect.y + rect.height + clearance)
                for xref, rect in nearby_boxes(rects, first, second, clearance)
                if xref not in ignored
            )
        if abs(first.x - second.x) < 0.02:
            low, high = sorted((first.y, second.y))
            return not any(left + 0.02 < first.x < right - 0.02
                           and max(low, top) < min(high, bottom)
                           for left, top, right, bottom in candidates)
        if abs(first.y - second.y) < 0.02:
            low, high = sorted((first.x, second.x))
            return not any(top + 0.02 < first.y < bottom - 0.02
                           and max(low, left) < min(high, right)
                           for left, top, right, bottom in candidates)
        return False

    base_approach_y = end.y - max(0.3, clearance + 0.3)
    if base_approach_y < start.y - 0.02:
        return ()
    channels = {start.x, end.x}
    channels.update(preferred_channels)
    if rects:
        channels.update((
            min(rect.x for rect in rects.values()) - clearance - 8.0,
            max(rect.x + rect.width for rect in rects.values()) + clearance + 8.0,
        ))
    route_left, route_right = sorted((start.x, end.x))
    for left, _top, right, _bottom in obstacles:
        if left < route_right and route_left < right:
            channels.update((left - 0.3, right + 0.3))
    for route_owner, first, second in lines_in_bounds(reserved, (
            route_left - parallel_spacing, start.y,
            route_right + parallel_spacing, base_approach_y)):
        if route_owner == owner:
            continue
        if (abs(first.x - second.x) < 0.02
                and route_left - parallel_spacing <= first.x <= route_right + parallel_spacing
                and max(min(first.y, second.y), start.y)
                < min(max(first.y, second.y), base_approach_y)):
            channels.update((first.x - parallel_spacing, first.x + parallel_spacing))
    # Graphviz's route is a useful preference, but the full set of every box
    # boundary creates hundreds of equivalent detour trials on large trees.
    # Try nearby channels first; a failed fast pass is retried exhaustively.
    channels = sorted(channels, key=lambda x: (abs(x - start.x), x))
    if max_channels is not None:
        channels = channels[:max_channels]

    def simplify(raw):
        path = []
        for point in raw:
            if path and point == path[-1]:
                continue
            path.append(point)
            while len(path) >= 3:
                a, b, c = path[-3:]
                if (abs(a.x - b.x) < 0.02 and abs(b.x - c.x) < 0.02) or (
                        abs(a.y - b.y) < 0.02 and abs(b.y - c.y) < 0.02):
                    path.pop(-2)
                else:
                    break
        return tuple(path)

    # Several unrelated families often target the same birth cohort. Give
    # each incoming horizontal approach its own lane, and reserve vertical
    # channels globally so routes cannot silently share a rail.
    step = max(1.0, parallel_spacing)
    approach_levels = []
    y = base_approach_y
    # Every available lane is part of the legal search space. A fixed cap
    # made dense trees fall back to Graphviz even when a free lane existed
    # just beyond lane 24, silently violating the no-fallback routing rules.
    while y >= start.y + 0.1:
        approach_levels.append(y)
        y -= step
    if max_approach_lanes is not None:
        approach_levels = approach_levels[:max_approach_lanes]
    release_y = start.y + 0.3
    # Do not turn sideways beside a person row: every horizontal move starts
    # below the full cohort row, not just below the couple's own boxes.
    for rect in rects.values():
        if rect.y - 0.1 <= start.y <= rect.y + rect.height + 0.1:
            release_y = max(release_y, rect.y + rect.height + clearance + 0.3)
    for approach_y in approach_levels:
        if approach_y < release_y:
            continue
        approach = LayoutPoint(end.x, approach_y)
        turn_levels = [approach_y]
        if release_y < approach_y - 0.1:
            turn_levels.append(release_y)
        for turn_y in turn_levels:
            for channel in channels:
                # Every family output first travels downward from its junction.
                # Sideways travel is allowed only after clearing the parents.
                path = simplify((start, LayoutPoint(start.x, turn_y),
                                 LayoutPoint(channel, turn_y),
                                 LayoutPoint(channel, approach_y), approach, end))
                if not all(clear(a, b) for a, b in zip(path, path[1:])):
                    continue
                if _route_lines_are_clear(path, reserved, parallel_spacing, owner):
                    return path

    if max_channels is not None:
        return ()

    # The fast search above uses a small number of elbows. Dense pedigree
    # collapse can require more turns than that, even though the generation
    # corridor contains a legal route. Exhaust the orthogonal visibility grid
    # before declaring the channel unavailable or retaining Graphviz's path.
    relevant_rects = [
        rect for xref, rect in rects.items()
        if xref not in ignored
        and rect.y + rect.height + clearance >= start.y - 0.05
        and rect.y - clearance <= end.y + 0.05
    ]
    route_left, route_right = sorted((start.x, end.x))
    local_rects = [
        rect for rect in relevant_rects
        if rect.x + rect.width + clearance >= route_left - step
        and rect.x - clearance <= route_right + step
    ]
    left_bound = min([start.x, end.x] +
                     [rect.x - clearance for rect in relevant_rects]) - step
    right_bound = max([start.x, end.x] +
                      [rect.x + rect.width + clearance for rect in relevant_rects]) + step
    x_values = {round(start.x, 3), round(end.x, 3)}
    for rect in local_rects:
        x_values.update((round(rect.x - clearance - 0.3, 3),
                         round(rect.x + rect.width + clearance + 0.3, 3)))
    for route_owner, first, second in lines_in_bounds(reserved, (
            route_left - step, start.y, route_right + step, end.y)):
        if route_owner == owner:
            continue
        if (abs(first.x - second.x) < 0.02
                and route_left - step <= first.x <= route_right + step
                and max(min(first.y, second.y), start.y)
                < min(max(first.y, second.y), end.y)):
            x_values.update((round(first.x - step, 3),
                             round(first.x + step, 3)))
    x_values.update((round(left_bound, 3), round(right_bound, 3)))
    y_values = {round(start.y, 3), round(end.y, 3), round(release_y, 3),
                round(base_approach_y, 3)}
    y = release_y
    while y < end.y - 0.05:
        y_values.add(round(y, 3))
        y += step
    for rect in local_rects:
        y_values.update((round(rect.y - clearance - 0.3, 3),
                         round(rect.y + rect.height + clearance + 0.3, 3)))
    for line in lines_in_bounds(reserved, (
            route_left - step, start.y - step, route_right + step, end.y + step)):
        route_owner, first, second = line
        if (route_owner == owner
                or max(first.x, second.x) < route_left - step
                or min(first.x, second.x) > route_right + step
                or max(first.y, second.y) < start.y - step
                or min(first.y, second.y) > end.y + step):
            continue
        if abs(first.y - second.y) < 0.02:
            y_values.update((round(first.y - step, 3), round(first.y + step, 3)))
            if not isinstance(line, _RoutingGuard):
                x_values.update(round(point.x + offset, 3) for point in (first, second)
                                for offset in (-step, step))
        elif not isinstance(line, _RoutingGuard):
            y_values.update(round(point.y + offset, 3) for point in (first, second)
                            for offset in (-step, step))
    xs = sorted(x for x in x_values if left_bound - 0.01 <= x <= right_bound + 0.01)
    ys = sorted(y for y in y_values if start.y - 0.01 <= y <= end.y + 0.01)
    x_index = {value: index for index, value in enumerate(xs)}
    y_index = {value: index for index, value in enumerate(ys)}
    source = (x_index[round(start.x, 3)], y_index[round(start.y, 3)])
    destination = (x_index[round(end.x, 3)], y_index[round(end.y, 3)])

    @cache
    def segment_is_clear(first, second):
        return clear(first, second) and _route_step_is_clear(
            first, second, reserved, parallel_spacing, owner, raster_step=True)

    @cache
    def bend_is_clear(point):
        return _route_step_is_clear(point, point, reserved, parallel_spacing, owner)

    # State includes the previous axis so turns can be penalized without
    # sacrificing route validity. Horizontal movement starts only after the
    # complete parent row has been cleared and stops before the child's top.
    start_state = (source[0], source[1], "v")
    queue = [(abs(start.x - end.x) + abs(start.y - end.y), 0.0,
              start_state)]
    distances = {start_state: 0.0}
    previous = {}
    final_state = None
    explored_states = 0
    while queue:
        _priority, cost, state = heapq.heappop(queue)
        if cost != distances.get(state):
            continue
        explored_states += 1
        ix, iy, axis = state
        point = LayoutPoint(xs[ix], ys[iy])
        if (ix, iy) == destination and axis == "v":
            final_state = state
            break
        neighbors = []
        if iy + 1 < len(ys):
            neighbors.append((ix, iy + 1, "v"))
        if point.y >= release_y - 0.05 and point.y < end.y - 0.05:
            if ix > 0:
                neighbors.append((ix - 1, iy, "h"))
            if ix + 1 < len(xs):
                neighbors.append((ix + 1, iy, "h"))
        for next_x, next_y, next_axis in neighbors:
            if axis != next_axis and not bend_is_clear(point):
                continue
            next_point = LayoutPoint(xs[next_x], ys[next_y])
            if not segment_is_clear(point, next_point):
                continue
            next_state = (next_x, next_y, next_axis)
            distance = abs(next_point.x - point.x) + abs(next_point.y - point.y)
            turn_penalty = 0.25 * step if next_axis != axis else 0.0
            new_cost = cost + distance + turn_penalty
            if new_cost >= distances.get(next_state, float("inf")):
                continue
            distances[next_state] = new_cost
            previous[next_state] = state
            heuristic = abs(next_point.x - end.x) + abs(next_point.y - end.y)
            heapq.heappush(queue, (new_cost + heuristic, new_cost, next_state))
    if final_state is not None:
        path = []
        state = final_state
        while state != start_state:
            path.append(LayoutPoint(xs[state[0]], ys[state[1]]))
            state = previous[state]
        path.append(start)
        path.reverse()
        simplified = []
        for point in path:
            if simplified and point == simplified[-1]:
                continue
            simplified.append(point)
            while len(simplified) >= 3:
                a, b, c = simplified[-3:]
                if ((abs(a.x - b.x) < 0.02 and abs(b.x - c.x) < 0.02)
                        or (abs(a.y - b.y) < 0.02
                            and abs(b.y - c.y) < 0.02)):
                    simplified.pop(-2)
                else:
                    break
        result = tuple(simplified)
        if _valid_family_path(result, rects, ignored, clearance, reserved,
                              parallel_spacing, owner):
            return result
    return ()


def _valid_family_path(points, rects, ignored, clearance, reserved,
                       parallel_spacing, owner, require_down=True):
    if len(points) < 2:
        return False
    ignored = set(ignored)
    for first, second in zip(points, points[1:]):
        if require_down and second.y < first.y - 0.05:
            return False
        vertical = abs(first.x - second.x) < 0.02
        horizontal = abs(first.y - second.y) < 0.02
        if not (vertical or horizontal) and any(xref not in ignored for xref in rects):
            return False
        for xref, rect in nearby_boxes(rects, first, second, clearance):
            if xref in ignored:
                continue
            left, right = rect.x - clearance, rect.x + rect.width + clearance
            top, bottom = rect.y - clearance, rect.y + rect.height + clearance
            if vertical:
                if left + 0.02 < first.x < right - 0.02 and max(first.y, top) < min(second.y, bottom):
                    return False
            elif horizontal:
                if top + 0.02 < first.y < bottom - 0.02 and max(min(first.x, second.x), left) < min(max(first.x, second.x), right):
                    return False
    return _route_lines_are_clear(points, reserved, parallel_spacing, owner)


def _reflect_child_route_down(points, start, end, rects, ignored, clearance,
                              reserved, parallel_spacing, owner):
    """Move Graphviz's upward detour to a clear lane below its family node."""
    step = max(1.0, parallel_spacing)
    max_lanes = min(12, max(1, int((end.y - start.y) / step)))
    for lane in range(max_lanes):
        shifted = []
        for point in points:
            if point.y < start.y - 0.05:
                y = 2.0 * start.y - point.y + lane * step
                shifted.append(LayoutPoint(point.x, y))
            else:
                shifted.append(point)
        clean = []
        for point in shifted:
            if clean and abs(point.x - clean[-1].x) + abs(point.y - clean[-1].y) < 0.05:
                continue
            clean.append(point)
        if clean and abs(clean[-1].x - end.x) + abs(clean[-1].y - end.y) > 0.05:
            clean.append(end)
        if clean and clean[0] != start:
            clean.insert(0, start)
        if clean and clean[-1].y <= end.y + 0.05 and _valid_family_path(
                clean, rects, ignored, clearance, reserved,
                parallel_spacing, owner):
            return tuple(clean)
    return ()


def _force_child_route_down(points, start, end):
    """Reflect an upward Graphviz detour into the free lower generation gap."""
    shifted = []
    last_index = len(points) - 1
    for index, point in enumerate(points):
        y = (min(2.0 * start.y - point.y, end.y - 0.1)
             if point.y < start.y - 0.05 else point.y)
        if index < last_index and y >= end.y:
            y = end.y - 0.1
        shifted.append(LayoutPoint(point.x, y))
    if not shifted or shifted[0] != start:
        shifted.insert(0, start)
    if shifted[-1] != end:
        shifted.append(end)
    # Keep every horizontal lane below its source, while retaining the original
    # endpoint at the child's upper border.
    cleaned = []
    for point in shifted:
        if cleaned and abs(point.x - cleaned[-1].x) + abs(point.y - cleaned[-1].y) < 0.05:
            continue
        cleaned.append(point)
    return tuple(cleaned)


def _snap_orthogonal(points, tolerance=1.8):
    """Remove sub-point drift from Graphviz's orthogonal route coordinates."""
    result = list(points)
    for index in range(len(result) - 1):
        first, second = result[index], result[index + 1]
        dx, dy = abs(first.x - second.x), abs(first.y - second.y)
        if dx < tolerance and dy < tolerance:
            if index + 1 == len(result) - 1:
                result[index] = second
            else:
                result[index + 1] = first
        elif dx < tolerance and dy >= tolerance:
            if index + 1 == len(result) - 1:
                result[index] = LayoutPoint(second.x, first.y)
            else:
                result[index + 1] = LayoutPoint(first.x, second.y)
        elif dy < tolerance and dx >= tolerance:
            if index + 1 == len(result) - 1:
                result[index] = LayoutPoint(first.x, second.y)
            else:
                result[index + 1] = LayoutPoint(second.x, first.y)
    cleaned = []
    for point in result:
        if not cleaned or abs(point.x - cleaned[-1].x) + abs(point.y - cleaned[-1].y) >= 0.05:
            cleaned.append(point)
    return tuple(cleaned)


def _simple_orthogonal_link(start, end, rects, ignored, clearance,
                            reserved=(), spacing=8.0, owner=None):
    """Route one complete orthogonal link without composing independent halves."""
    ignored = set(ignored)

    def clear(first, second):
        for xref, rect in nearby_boxes(rects, first, second, clearance):
            if xref in ignored:
                continue
            left, right = rect.x - clearance, rect.x + rect.width + clearance
            top, bottom = rect.y - clearance, rect.y + rect.height + clearance
            if abs(first.x - second.x) < 0.05:
                if left + 0.02 < first.x < right - 0.02 and max(min(first.y, second.y), top) < min(max(first.y, second.y), bottom):
                    return False
            elif abs(first.y - second.y) < 0.05:
                if top + 0.02 < first.y < bottom - 0.02 and max(min(first.x, second.x), left) < min(max(first.x, second.x), right):
                    return False
            else:
                return False
        return True

    candidates = [
        (start, LayoutPoint(end.x, start.y), end),
        (start, LayoutPoint(start.x, end.y), end),
    ]
    step = max(1.0, spacing)
    # Detours are allowed below the higher endpoint. They may rise only for
    # the final side-entry into the other person's box.
    for distance in (step, 2.0 * step, 3.0 * step):
        y = max(start.y, end.y) + distance
        candidates.append((start, LayoutPoint(start.x, y),
                           LayoutPoint(end.x, y), end))
    for direction in (-1.0, 1.0):
        for distance in (step, 2.0 * step, 3.0 * step):
            x = (min(start.x, end.x) if direction < 0
                 else max(start.x, end.x)) + direction * distance
            candidates.append((start, LayoutPoint(x, start.y),
                               LayoutPoint(x, end.y), end))

    valid = []
    for raw in candidates:
        points = tuple(point for index, point in enumerate(raw)
                       if index == 0 or point != raw[index - 1])
        if (all(clear(first, second) for first, second in zip(points, points[1:]))
                and _route_lines_are_clear(points, reserved, spacing, owner)):
            valid.append(points)
    return min(valid, key=lambda points: sum(
        abs(second.x - first.x) + abs(second.y - first.y)
        for first, second in zip(points, points[1:])
    ), default=())


def _family_route_any_direction(start, end, rects, ignored, clearance,
                                reserved=(), spacing=8.0, owner=None,
                                max_lane_y=float("inf")):
    """Find a short obstacle-free orthogonal route between partner ports.

    Unlike the Graphviz edge route, this searches the whole connection as one
    path. This prevents two independently routed halves from crossing each
    other and forming a rectangular loop around the couple hub.
    """
    if start == end:
        return (start,)
    ignored = set(ignored)
    step = max(1.0, spacing)
    margin = max(64.0, clearance + 8.0 * step)
    direct_left, direct_right = sorted((start.x, end.x))
    direct_top, direct_bottom = sorted((start.y, end.y))
    # Treat the partner at the higher row as the route's source. The couple
    # edge is undirected; a detour may not go above this endpoint.
    if start.y > end.y:
        start, end = end, start
        direct_left, direct_right = sorted((start.x, end.x))
        direct_top, direct_bottom = start.y, end.y
    if not all(_route_step_is_clear(point, point, reserved, spacing, owner)
               for point in (start, end)):
        return ()
    baseline = start.y
    local_rects = {
        xref: rect for xref, rect in boxes_in_bounds(rects, (
            direct_left - margin - clearance, baseline - clearance,
            direct_right + margin + clearance, direct_bottom + margin + clearance))
        if xref not in ignored
        and rect.x + rect.width + clearance >= direct_left - margin
        and rect.x - clearance <= direct_right + margin
        and rect.y + rect.height + clearance >= baseline
        and rect.y - clearance <= direct_bottom + margin
    }
    left = min([start.x, end.x] +
               [rect.x - clearance for rect in local_rects.values()]) - margin
    right = max([start.x, end.x] +
                [rect.x + rect.width + clearance for rect in local_rects.values()]) + margin
    top = baseline
    bottom = min(
        max_lane_y,
        max([start.y, end.y] +
            [rect.y + rect.height + clearance for rect in local_rects.values()])
        + margin,
    )
    if bottom <= baseline + 0.02:
        return ()
    local_reserved = [
        line
        for line in lines_in_bounds(reserved, (
            left - step, baseline - step, right + step, bottom + step))
        for route_owner, first, second in (line,)
        if route_owner != owner
        and max(min(first.x, second.x), left - step)
        <= min(max(first.x, second.x), right + step)
        and max(min(first.y, second.y), baseline - step)
        <= min(max(first.y, second.y), bottom + step)
    ]
    xs = {round(start.x, 3), round(end.x, 3), round(left, 3), round(right, 3)}
    ys = {round(start.y, 3), round(end.y, 3), round(top, 3), round(bottom, 3)}
    for rect in local_rects.values():
        xs.update((round(rect.x - clearance - 0.3, 3),
                   round(rect.x + rect.width + clearance + 0.3, 3)))
        ys.update((round(rect.y - clearance - 0.3, 3),
                   round(rect.y + rect.height + clearance + 0.3, 3)))
    for line in local_reserved:
        _, first, second = line
        if abs(first.x - second.x) < 0.02:
            if top - step <= max(first.y, second.y) and min(first.y, second.y) <= bottom + step:
                xs.update((round(first.x - step, 3), round(first.x + step, 3)))
            if not isinstance(line, _RoutingGuard):
                ys.update(round(point.y + offset, 3) for point in (first, second)
                          for offset in (-step, step))
        elif abs(first.y - second.y) < 0.02:
            if left - step <= max(first.x, second.x) and min(first.x, second.x) <= right + step:
                ys.update((round(first.y - step, 3), round(first.y + step, 3)))
            if not isinstance(line, _RoutingGuard):
                xs.update(round(point.x + offset, 3) for point in (first, second)
                          for offset in (-step, step))
    xs = sorted(x for x in xs if left - 0.01 <= x <= right + 0.01)
    ys = sorted(y for y in ys if baseline - 0.01 <= y <= bottom + 0.01)
    x_index = {value: index for index, value in enumerate(xs)}
    y_index = {value: index for index, value in enumerate(ys)}
    source = (x_index[round(start.x, 3)], y_index[round(start.y, 3)])
    destination = (x_index[round(end.x, 3)], y_index[round(end.y, 3)])

    search_lines = IndexedLines(local_reserved) if isinstance(reserved, IndexedLines) else local_reserved

    @cache
    def clear(first, second):
        vertical = abs(first.x - second.x) < 0.02
        candidates = (rect for xref, rect in nearby_boxes(rects, first, second, clearance)
                      if xref in local_rects) if isinstance(rects, IndexedBoxes) else local_rects.values()
        for rect in candidates:
            rect_left, rect_right = rect.x - clearance, rect.x + rect.width + clearance
            rect_top, rect_bottom = rect.y - clearance, rect.y + rect.height + clearance
            if vertical:
                if (rect_left + 0.02 < first.x < rect_right - 0.02
                        and max(min(first.y, second.y), rect_top)
                        < min(max(first.y, second.y), rect_bottom)):
                    return False
            elif (rect_top + 0.02 < first.y < rect_bottom - 0.02
                  and max(min(first.x, second.x), rect_left)
                  < min(max(first.x, second.x), rect_right)):
                return False
        return _route_step_is_clear(first, second, search_lines, spacing, owner, raster_step=True)

    @cache
    def bend_is_clear(point):
        return _route_step_is_clear(point, point, search_lines, spacing, owner)

    source_state = (source[0], source[1], "v")
    queue = [(abs(start.x - end.x) + abs(start.y - end.y), 0.0, source_state)]
    distance = {source_state: 0.0}
    previous = {}
    final = None
    while queue:
        _priority, cost, state = heapq.heappop(queue)
        if cost != distance.get(state):
            continue
        ix, iy, axis = state
        if (ix, iy) == destination:
            final = state
            break
        current = LayoutPoint(xs[ix], ys[iy])
        neighbors = []
        if ix > 0:
            neighbors.append((ix - 1, iy, "h"))
        if ix + 1 < len(xs):
            neighbors.append((ix + 1, iy, "h"))
        if iy + 1 < len(ys):
            neighbors.append((ix, iy + 1, "v"))
        if iy > 0:
            neighbors.append((ix, iy - 1, "v"))
        for nx, ny, next_axis in neighbors:
            if axis != next_axis and not bend_is_clear(current):
                continue
            following = LayoutPoint(xs[nx], ys[ny])
            if not clear(current, following):
                continue
            next_state = (nx, ny, next_axis)
            edge_length = abs(following.x - current.x) + abs(following.y - current.y)
            next_cost = cost + edge_length + (0.25 * step if axis != next_axis else 0.0)
            if next_cost >= distance.get(next_state, float("inf")):
                continue
            distance[next_state] = next_cost
            previous[next_state] = state
            heuristic = abs(following.x - end.x) + abs(following.y - end.y)
            heapq.heappush(queue, (next_cost + heuristic, next_cost, next_state))
    if final is None:
        return ()
    path = []
    state = final
    while state != source_state:
        path.append(LayoutPoint(xs[state[0]], ys[state[1]]))
        state = previous[state]
    path.append(start)
    path.reverse()
    simplified = []
    for point in path:
        if simplified and point == simplified[-1]:
            continue
        simplified.append(point)
        while len(simplified) >= 3:
            first, corner, last = simplified[-3:]
            if ((abs(first.x - corner.x) < 0.02 and abs(corner.x - last.x) < 0.02)
                    or (abs(first.y - corner.y) < 0.02
                        and abs(corner.y - last.y) < 0.02)):
                simplified.pop(-2)
            else:
                break
    if _route_lines_are_clear(simplified, reserved, spacing, owner):
        return tuple(simplified)
    return ()


def _insert_partner_anchor(points, desired):
    """Project the Graphviz hub onto one point on the routed couple line."""
    if len(points) < 2:
        return tuple(points), points[0] if points else desired
    best = None
    for index, (first, second) in enumerate(zip(points, points[1:])):
        if abs(first.y - second.y) < 0.02:
            low, high = sorted((first.x, second.x))
            value = min(high, max(low, desired.x))
            point = LayoutPoint(value, first.y)
        else:
            low, high = sorted((first.y, second.y))
            value = min(high, max(low, desired.y))
            point = LayoutPoint(first.x, value)
        score = abs(point.x - desired.x) + abs(point.y - desired.y)
        if best is None or score < best[0]:
            best = (score, index, point)
    _score, index, anchor = best
    result = list(points)
    if anchor != result[index] and anchor != result[index + 1]:
        result.insert(index + 1, anchor)
    return tuple(result), anchor


def _path_self_crosses(points):
    """Return true when a route crosses itself away from adjacent elbows."""
    segments = tuple(zip(points, points[1:]))
    for index, (first, second) in enumerate(segments):
        first_vertical = abs(first.x - second.x) < 0.02
        for other_index in range(index + 2, len(segments)):
            third, fourth = segments[other_index]
            other_vertical = abs(third.x - fourth.x) < 0.02
            if first_vertical == other_vertical:
                continue
            vertical_a, vertical_b = ((first, second) if first_vertical
                                      else (third, fourth))
            horizontal_a, horizontal_b = ((third, fourth) if first_vertical
                                          else (first, second))
            if (min(vertical_a.y, vertical_b.y) + 0.02
                    < horizontal_a.y < max(vertical_a.y, vertical_b.y) - 0.02
                    and min(horizontal_a.x, horizontal_b.x) + 0.02
                    < vertical_a.x < max(horizontal_a.x, horizontal_b.x) - 0.02):
                return True
    return False


def _lower_partner_bus(left_rect, right_rect, preferred_hub, rects, ignored,
                       clearance, reserved, spacing, owner,
                       max_lane_y=float("inf"), bottom_ports=None, *,
                       children=(), junction_radius=2.2):
    """Connect non-adjacent partners from below both boxes on one family bus."""
    step = max(1.0, spacing)
    bottom_ports = bottom_ports or {}
    left_bottom = LayoutPoint(bottom_ports.get(
                                  id(left_rect), left_rect.x + left_rect.width / 2.0),
                              left_rect.y + left_rect.height)
    right_bottom = LayoutPoint(bottom_ports.get(
                                   id(right_rect), right_rect.x + right_rect.width / 2.0),
                               right_rect.y + right_rect.height)
    low_center, high_center = left_bottom.x, right_bottom.x
    if low_center > high_center:
        left_bottom, right_bottom = right_bottom, left_bottom
        left_rect, right_rect = right_rect, left_rect
        low_center, high_center = high_center, low_center
    baseline = max(left_bottom.y, right_bottom.y)
    span_left, span_right = low_center - clearance, high_center + clearance
    # Start in the first corridor below this couple. Do not move the rail below
    # every box whose x-range happens to lie between the partners: those boxes
    # may belong to much later generations and do not obstruct this local
    # inter-generation corridor. Each candidate is checked against all boxes
    # and reserved routes below, so a blocked local lane advances only as far
    # as necessary instead of creating a tree-wide outer loop.
    lane_floor = baseline + clearance + 0.3
    ignored = set(ignored)
    if lane_floor > max_lane_y:
        return (), None

    def channels(rect, center):
        return tuple(dict.fromkeys((
            round(center, 3),
            round(rect.x - clearance - 0.3, 3),
            round(rect.x + rect.width + clearance + 0.3, 3),
        )))

    left_channels = channels(left_rect, low_center)
    right_channels = channels(right_rect, high_center)
    for lane_index in range(16):
        lane_y = lane_floor + lane_index * step
        if lane_y > max_lane_y:
            break
        for left_x in left_channels:
            for right_x in right_channels:
                if left_x >= right_x - 0.1:
                    continue
                hub_x = min(max(preferred_hub.x, left_x), right_x)
                points = (left_bottom,
                          LayoutPoint(left_x, left_bottom.y),
                          LayoutPoint(left_x, lane_y),
                          LayoutPoint(hub_x, lane_y),
                          LayoutPoint(right_x, lane_y),
                          LayoutPoint(right_x, right_bottom.y),
                          right_bottom)
                clean = []
                for point in points:
                    if not clean or point != clean[-1]:
                        clean.append(point)
                candidate = tuple(clean)
                if (_path_self_crosses(candidate)
                        or not _valid_family_path(
                            candidate, rects, ignored, clearance, reserved,
                            spacing, owner, require_down=False)):
                    continue
                hub = LayoutPoint(hub_x, lane_y)
                if children:
                    hub = _family_exit_on_partner_line(
                        hub, candidate, ignored, children, rects, clearance,
                        reserved, spacing, owner, junction_radius)
                    if hub is None:
                        continue
                return candidate, hub
    return (), None


def _next_generation_lane_limit(rects, ignored, baseline, clearance):
    """Keep a partner bus in the corridor before the next lower person row."""
    next_row_top = min(
        (rect.y for xref, rect in rects.items()
         if xref not in ignored and rect.y > baseline + 0.1),
        default=float("inf"),
    )
    return next_row_top - clearance - 0.3


def _free_parent_bottom_x(rect, clearance, spacing, reserved, owner):
    """Choose a distinct bottom-edge port for this parent's family output."""
    center = rect.x + rect.width / 2.0
    inset = min(max(1.0, clearance / 2.0), rect.width / 4.0)
    step = max(1.0, spacing)
    candidates = [center]
    offset = step
    while offset < rect.width / 2.0 - inset:
        candidates.extend((center - offset, center + offset))
        offset += step
    bottom = rect.y + rect.height
    for x in candidates:
        if not rect.x + inset <= x <= rect.x + rect.width - inset:
            continue
        point = LayoutPoint(x, bottom)
        if not _route_step_is_clear(point, point, reserved, spacing, owner):
            continue
        blocked = False
        for route_owner, first, second in lines_in_bounds(reserved, (
                x - spacing, bottom - 0.5, x + spacing, bottom + clearance)):
            if route_owner == owner or abs(first.x - second.x) >= 0.02:
                continue
            overlap = (min(max(first.y, second.y), rect.y + rect.height + clearance)
                       - max(min(first.y, second.y), rect.y + rect.height - 0.5))
            if overlap > 0.1 and abs(first.x - x) < spacing - 0.1:
                blocked = True
                break
        if not blocked:
            return x
    return center


def _partners_are_adjacent(left_rect, right_rect, rects, ignored):
    """A side-to-side couple edge is allowed only with no person between them."""
    if abs(left_rect.y - right_rect.y) > 0.1:
        return False
    left_edge = left_rect.x + left_rect.width
    right_edge = right_rect.x
    if left_edge > right_edge + 0.1:
        return False
    for xref, rect in boxes_in_bounds(rects, (
            min(left_edge, right_edge), left_rect.y,
            max(left_edge, right_edge), left_rect.y + left_rect.height)):
        if xref in ignored:
            continue
        vertical_overlap = (rect.y < left_rect.y + left_rect.height
                            and rect.y + rect.height > left_rect.y)
        horizontal_between = (rect.x < right_edge - 0.1
                              and rect.x + rect.width > left_edge + 0.1)
        if vertical_overlap and horizontal_between:
            return False
    return True


def _free_partner_hub_x(hub, left_port, right_port, rects, owner, ignored,
                        reserved, spacing):
    """Nudge a couple junction off a previously occupied partner rail."""
    low, high = sorted((left_port.x, right_port.x))
    step = max(1.0, spacing)

    def free(x):
        for owner, first, second in lines_in_bounds(reserved, (
                x - step, hub.y - step, x + step, hub.y + step)):
            if owner == ignored or abs(first.y - second.y) >= 0.05:
                continue
            if abs(first.y - hub.y) >= step - 0.1:
                continue
            left, right = sorted((first.x, second.x))
            if left - step < x < right + step:
                return False
        for xref, rect in boxes_in_bounds(rects, (x, hub.y - 0.1, x, hub.y + 0.1)):
            if xref in ignored:
                continue
            if rect.x + 0.1 < x < rect.x + rect.width - 0.1 and rect.y - 0.1 < hub.y < rect.y + rect.height + 0.1:
                return False
        return True

    if free(hub.x):
        return hub
    offsets = range(1, int(max(high - low, 0.0) / step) + 1)
    candidates = []
    for offset in offsets:
        candidates.extend((hub.x - offset * step, hub.x + offset * step))
    candidates = sorted((x for x in candidates if low + 0.1 < x < high - 0.1),
                        key=lambda x: (abs(x - hub.x), x))
    for x in candidates:
        if free(x):
            return LayoutPoint(x, hub.y)
    return hub


def _family_exit_on_partner_line(hub, partner_path, parents, children, rects,
                                 clearance, reserved, spacing, owner, junction_radius=2.2):
    """Choose one shared couple-line point with a clear downward throat.

    A center hub can be blocked immediately below by an unrelated vertical
    trunk. Moving the *single* family junction along the same partner segment
    opens a legal exit without creating another couple-to-child connection.
    """
    step = max(1.0, spacing)
    child_top = min((rects[xref].y for xref in children), default=float("inf"))
    candidates = {hub}
    for first, second in zip(partner_path, partner_path[1:]):
        if abs(first.y - second.y) < 0.05 and abs(first.y - hub.y) < 0.05:
            low, high = sorted((first.x, second.x))
            if low - 0.05 <= hub.x <= high + 0.05:
                # Prefer the free gap between both partner boxes, not an
                # endpoint of the marriage line where a downward branch can
                # look as if it leaves the person's box.
                safe_intervals = [(low, high)]
                for _, rect in boxes_in_bounds(rects, (
                        low - clearance, hub.y - clearance,
                        high + clearance, hub.y + clearance)):
                    if rect.y - clearance < hub.y < rect.y + rect.height + clearance:
                        blocked_low = rect.x - clearance
                        blocked_high = rect.x + rect.width + clearance
                        next_intervals = []
                        for interval_low, interval_high in safe_intervals:
                            if (blocked_high <= interval_low
                                    or blocked_low >= interval_high):
                                next_intervals.append((interval_low, interval_high))
                                continue
                            if interval_low < blocked_low:
                                next_intervals.append((interval_low, blocked_low))
                            if blocked_high < interval_high:
                                next_intervals.append((blocked_high, interval_high))
                        safe_intervals = next_intervals
                for interval_low, interval_high in safe_intervals:
                    if interval_high - interval_low > 0.1:
                        candidates.add(LayoutPoint(
                            (interval_low + interval_high) / 2.0, hub.y,
                        ))
                candidates.update((LayoutPoint(low + 0.3, hub.y),
                                   LayoutPoint(high - 0.3, hub.y)))
                offset = 1
                while hub.x - offset * step > low + 0.3:
                    candidates.add(LayoutPoint(hub.x - offset * step, hub.y))
                    offset += 1
                offset = 1
                while hub.x + offset * step < high - 0.3:
                    candidates.add(LayoutPoint(hub.x + offset * step, hub.y))
                    offset += 1
        elif abs(first.x - second.x) < 0.05 and abs(first.x - hub.x) < 0.05:
            low, high = sorted((first.y, second.y))
            offset = 1
            while hub.y - offset * step > low + 0.3:
                candidates.add(LayoutPoint(hub.x, hub.y - offset * step))
                offset += 1
            offset = 1
            while hub.y + offset * step < high - 0.3:
                candidates.add(LayoutPoint(hub.x, hub.y + offset * step))
                offset += 1

    ordered = sorted(
        (point for point in candidates if point.y < child_top - 0.1),
        key=lambda point: (abs(point.x - hub.x) + abs(point.y - hub.y),
                           point.y, point.x),
    )
    for point in ordered:
        # Crossings between unrelated lines are legal, but placing a marked
        # family junction on a foreign line falsely joins two families.
        # Check both axes at the actual dot, not just its downward throat.
        guard = junction_radius + 1.7
        if any(other_owner != owner
               and min(first.x, second.x) - guard <= point.x <= max(first.x, second.x) + guard
               and min(first.y, second.y) - guard <= point.y <= max(first.y, second.y) + guard
               for other_owner, first, second in lines_in_bounds(reserved, (
                   point.x - guard, point.y - guard, point.x + guard, point.y + guard))):
            continue
        row_bottom = max(
            (rect.y + rect.height for xref, rect in rects.items()
             if rect.y - 0.1 <= point.y <= rect.y + rect.height + 0.1),
            default=point.y,
        )
        release_y = row_bottom + clearance + 0.3
        throat = (point, LayoutPoint(point.x, release_y))
        if _valid_family_path(throat, rects, set(), clearance,
                              reserved, spacing, owner):
            return point
    return None


def _separate_child_approach(points, start, end, rects, ignored, clearance,
                             spacing, reserved, owner):
    """Move a crowded final family bus away from the child's box edge.

    Graphviz sometimes puts a long horizontal branch directly on the target's
    upper border. Keep its channel and its vertical entry, but move the final
    rail into a free lane above the box. A lane is accepted only when it clears
    both person boxes and previously routed, unrelated family lines.
    """
    if len(points) < 3 or abs(points[-2].y - end.y) >= clearance:
        return tuple(points)
    last = len(points) - 1
    preceding = next((index for index in range(last - 1, -1, -1)
                      if points[index].y < end.y - 0.5), None)
    if preceding is None:
        return tuple(points)
    first_tail = preceding + 1
    baseline = end.y - clearance - 0.3
    step = max(1.0, spacing)
    candidates = []
    lane = baseline
    while lane > start.y + 0.1:
        candidates.append(lane)
        lane -= step
    for lane in candidates:
        candidate = list(points)
        for index in range(first_tail, last):
            candidate[index] = LayoutPoint(candidate[index].x, lane)
        candidate = tuple(candidate)
        valid = True
        for first, second in zip(candidate, candidate[1:]):
            if abs(first.x - second.x) < 0.05:
                for xref, rect in nearby_boxes(rects, first, second, clearance):
                    if xref in ignored:
                        continue
                    if (rect.x - clearance + 0.02 < first.x < rect.x + rect.width + clearance - 0.02
                            and max(min(first.y, second.y), rect.y - clearance)
                            < min(max(first.y, second.y), rect.y + rect.height + clearance)):
                        valid = False
                        break
            elif abs(first.y - second.y) < 0.05:
                for xref, rect in nearby_boxes(rects, first, second, clearance):
                    if xref in ignored:
                        continue
                    if (rect.y - clearance + 0.02 < first.y < rect.y + rect.height + clearance - 0.02
                            and max(min(first.x, second.x), rect.x - clearance)
                            < min(max(first.x, second.x), rect.x + rect.width + clearance)):
                        valid = False
                        break
            else:
                valid = False
                break
            if not valid:
                break
        if valid and _route_lines_are_clear(candidate, reserved, spacing, owner):
            return candidate
    return tuple(points)


def _orthogonal_route(points, relationship_type):
    """Convert Graphviz's slightly skewed edge samples into explicit elbows."""
    if len(points) < 2:
        return tuple(points)
    partner = relationship_type in _PARTNER_TYPES
    result = [points[0]]
    for index, point in enumerate(points[1:], 1):
        first = result[-1]
        dx, dy = abs(first.x - point.x), abs(first.y - point.y)
        if dx < 0.75 and dy >= 0.75:
            point = LayoutPoint(first.x, point.y)
        elif dy < 0.75 and dx >= 0.75:
            point = LayoutPoint(point.x, first.y)
        elif dx >= 0.75 and dy >= 0.75:
            corner = (LayoutPoint(point.x, first.y) if partner
                      else LayoutPoint(first.x, point.y))
            if corner != first and corner != point:
                result.append(corner)
        if point != result[-1]:
            result.append(point)
    return tuple(result)


def _child_entry_ports(target, clearance, spacing, reserved, owner, allow_side=False):
    """Prefer the top centre, then separate free inlets for distinct FAM records."""
    center = LayoutPoint(target.x + target.width / 2.0, target.y)
    inset = min(max(1.0, clearance / 2.0), target.width / 4.0)
    step = max(1.0, spacing)
    ports = [center]
    offset = step
    while offset < target.width / 2.0 - inset:
        ports.extend((LayoutPoint(center.x - offset, center.y),
                      LayoutPoint(center.x + offset, center.y)))
        offset += step
    for port in ports:
        # A foreign route already ending here makes every downward inlet to
        # this port impossible. More placement space cannot free that port.
        margin = max(0.02, spacing - 0.1)
        occupied = any(
            old_owner != owner
            and abs(first.x - second.x) < 0.02
            and abs(port.x - first.x) < margin
            and min(first.y, second.y) < port.y - 0.05
            and max(first.y, second.y) >= port.y - 0.02
            for old_owner, first, second in lines_in_bounds(reserved, (
                port.x - margin, port.y - 0.02, port.x + margin, port.y - 0.02))
        )
        if not occupied:
            yield port
    if allow_side:
        yield LayoutPoint(target.x, target.y + target.height / 2.0)
        yield LayoutPoint(target.x + target.width, target.y + target.height / 2.0)


def _route_to_child(start, child, rects, ignored, options, reserved, owner,
                    fast=False, preferred_channels=(), allow_side=False):
    """Allocate legal child inlets consistently for couple and single-parent routes."""
    # GEDCOM may record a child's father and mother in separate one-parent
    # families. Those routes keep their provenance and need separate inlets;
    # neither invent a partnership nor repeatedly retry the occupied centre.
    ports = tuple(_child_entry_ports(
        rects[child], options.vertical_object_clearance,
        options.parallel_line_spacing, reserved, owner, allow_side))
    if fast:
        ports = ports[:9]
    for exhaustive in ((False,) if fast else (False, True)):
        for port in ports:
            path = _family_route_down(
                start, port, rects, ignored, options.vertical_object_clearance,
                reserved, options.parallel_line_spacing, owner, preferred_channels,
                max_channels=None if exhaustive else 16 if fast else 48,
                max_approach_lanes=32 if fast else None,
            )
            if path:
                return path
    return ()


def _route_single_parent_child(parent, child, preferred_hub, rects, reserved,
                               options, owner, fast=False):
    """Route an unbranched family as one path, then place its hub on that path."""
    source = rects[parent]
    start = LayoutPoint(
        _free_parent_bottom_x(source, options.vertical_object_clearance,
                              options.parallel_line_spacing, reserved, owner),
        source.y + source.height,
    )
    path = _route_to_child(
        start, child, rects, {parent, child}, options, reserved, owner, fast,
    )
    if not path:
        return (), preferred_hub
    # The downward source segment is already checked against all boxes and
    # reserved tracks. Its internal hub must not introduce another elbow.
    hub_y = min(path[1].y, max(start.y + 0.3, preferred_hub.y))
    return path, LayoutPoint(start.x, hub_y)


def _merge_parent_paths(first, second):
    """Split two orthogonal paths at the first contact along the second path."""
    for j, (c, d) in enumerate(zip(second, second[1:]), 1):
        contacts = []
        for i, (a, b) in enumerate(zip(first, first[1:]), 1):
            left = max(min(a.x, b.x), min(c.x, d.x))
            right = min(max(a.x, b.x), max(c.x, d.x))
            top = max(min(a.y, b.y), min(c.y, d.y))
            bottom = min(max(a.y, b.y), max(c.y, d.y))
            if left <= right and top <= bottom:
                contact = LayoutPoint(min(max(c.x, left), right), min(max(c.y, top), bottom))
                distance = abs(contact.x - c.x) + abs(contact.y - c.y)
                contacts.append((distance, i, contact))
        if contacts:
            _, i, contact = min(contacts)
            first_arm = first[:i] if contact == first[i - 1] else first[:i] + (contact,)
            second_arm = second[:j] if contact == c else second[:j] + (contact,)
            trunk = first[i + 1:] if contact == first[i] else first[i:]
            return contact, first_arm, second_arm, trunk
    raise ValueError('Parent paths must share their endpoint')


def _route_family_without_partner(parents, children, preferred_hub, rects, reserved,
                                  options, owner, fast=False):
    """Find one hub with valid routes for every visible parent and child."""
    clearance, spacing = options.vertical_object_clearance, options.parallel_line_spacing
    starts = {}
    for parent in parents:
        rect = rects[parent]
        starts[parent] = LayoutPoint(
            _free_parent_bottom_x(rect, clearance, spacing, reserved, owner),
            rect.y + rect.height,
        )
    low = max(point.y for point in starts.values()) + clearance + 0.3
    high = min(rects[child].y for child in children) - clearance - 0.3
    if high < low:
        return None

    step = max(1.0, spacing, clearance)
    center_y = min(high, max(low, preferred_hub.y))
    xs = {preferred_hub.x, preferred_hub.x - step, preferred_hub.x + step}
    xs.update(point.x for point in starts.values())
    xs.update(rects[child].x + rects[child].width / 2.0 for child in children)
    ys = {low, high, (low + high) / 2.0, center_y}
    for offset in (-3, -2, -1, 1, 2, 3):
        y = center_y + offset * step
        if low <= y <= high:
            ys.add(y)
    candidates = sorted(
        {LayoutPoint(round(x, 3), round(y, 3)) for x in xs for y in ys},
        key=lambda point: (abs(point.x - preferred_hub.x) + abs(point.y - preferred_hub.y),
                           point.x, point.y),
    )
    candidates = [point for point in candidates
                  if _route_step_is_clear(point, point, reserved, spacing, owner)]

    # Try nearby channels before invoking the full visibility search for a hub.
    for exhaustive in ((False,) if fast else (False, True)):
        candidate_limit = 8 if fast else 12 if exhaustive else 28
        for junction in candidates[:candidate_limit]:
            parent_paths = {}
            for parent, start in starts.items():
                path = _family_route_down(
                    start, junction, rects, {parent}, clearance, reserved, spacing, owner,
                    max_channels=None if exhaustive else 16 if fast else 48,
                    max_approach_lanes=32 if fast else None,
                )
                if not path:
                    break
                parent_paths[parent] = path
            else:
                child_paths = {}
                for child in children:
                    path = _route_to_child(
                        junction, child, rects, {child}, options, reserved, owner,
                        fast=not exhaustive,
                    )
                    if not path:
                        break
                    child_paths[child] = path
                else:
                    if len(parents) == 2:
                        first, second = parents
                        junction, first_arm, second_arm, trunk = _merge_parent_paths(
                            parent_paths[first], parent_paths[second],
                        )
                        parent_paths = {first: first_arm, second: second_arm}
                        child_paths = {child: (junction,) + trunk + path[1:]
                                       for child, path in child_paths.items()}
                        if not all(_route_lines_are_clear(path, reserved, spacing, owner)
                                   for path in (*parent_paths.values(), *child_paths.values())):
                            continue
                    return junction, parent_paths, child_paths
    return None


def _place_adjacent_extra_partners(layout, rects, paths, gap, canvas_right):
    """Move a partner leaf only if the box and its short link have a free corridor."""
    incident = defaultdict(list)
    for edge in layout.edges:
        incident[edge.source_xref].append(edge)
        incident[edge.target_xref].append(edge)
    opts = layout.options
    clearance = max(opts.vertical_object_clearance, opts.parallel_line_spacing,
                    opts.child_edge_width, opts.partner_edge_width, opts.junction_point_diameter)
    gap = max(gap, clearance)
    for node in layout.nodes:
        if not node.additional_partner or node.is_start or len(incident[node.xref]) != 1:
            continue
        edge = incident[node.xref][0]
        if edge.relationship_type not in _PARTNER_TYPES:
            continue
        other = edge.target_xref if node.xref == edge.source_xref else edge.source_xref
        old, fixed = rects[node.xref], rects[other]
        mid_y = fixed.y + fixed.height / 2
        if abs(old.y + old.height / 2 - mid_y) > 0.1:
            continue
        candidates = (fixed.x - gap - old.width, fixed.x + fixed.width + gap)
        for x in sorted(candidates, key=lambda candidate: abs(old.x - candidate)):
            if x < 0 or x + old.width > canvas_right:
                continue
            port = fixed.x if x < fixed.x else fixed.x + fixed.width
            end = x + old.width if x < fixed.x else x
            if abs(end - port) >= max(fixed.x - old.x - old.width,
                                       old.x - fixed.x - fixed.width) - 0.01:
                continue
            # Reserve the whole rectangle spanning the new box and connector.
            left, right = min(x, port), max(x + old.width, port)
            top, bottom = old.y, old.y + old.height

            def overlaps(x1, y1, x2, y2, margin):
                return (max(x1, x2) > left - margin and min(x1, x2) < right + margin
                        and max(y1, y2) > top - margin and min(y1, y2) < bottom + margin)

            if any(overlaps(r.x, r.y, r.x + r.width, r.y + r.height, gap)
                   for pid, r in rects.items() if pid not in (node.xref, other)):
                continue
            if any(overlaps(a.x, a.y, b.x, b.y, clearance)
                   for eid, points in paths.items() if eid != edge.edge_id
                   for a, b in zip(points, points[1:])):
                continue
            rects[node.xref] = replace(old, x=x)
            paths[edge.edge_id] = tuple(LayoutPoint(px, mid_y) for px in sorted((port, end)))
            break


def _compact_leaf_siblings(layout, rects, ranks, family_meta, hub_points, gap):
    """Close wide gaps in a row of terminal siblings before routing."""
    incident = defaultdict(list)
    for edge in layout.edges:
        incident[edge.source_xref].append(edge)
        incident[edge.target_xref].append(edge)
    child_hubs = {child: hub for hub, _, _, children in family_meta
                  if hub in hub_points for child in children}
    families = {}
    for child in child_hubs:
        edges = incident[child]
        if not edges or any(edge.target_xref != child or not edge.family_xref
                            or edge.relationship_type != "biological_parent_child"
                            for edge in edges):
            continue
        family_ids = {edge.family_xref for edge in edges}
        if len(family_ids) == 1:
            parents = tuple(sorted({edge.source_xref for edge in edges}))
            families[child] = (edges[0].family_xref, parents, child_hubs[child])

    def center(xref):
        rect = rects[xref]
        return rect.x + rect.width / 2.0

    def move_toward(child, neighbor, hub_x, direction):
        rect, other = rects[child], rects[neighbor]
        if direction == 1:
            candidate = min(other.x - gap - rect.width, hub_x - rect.width / 2.0)
        else:
            candidate = max(other.x + other.width + gap, hub_x - rect.width / 2.0)
        # Skip normal spacing and keep each child on its side of the hub.
        if direction * (candidate - rect.x) < gap:
            return False
        left, right = min(candidate, rect.x), max(candidate, rect.x) + rect.width
        if any(pid != child
               and max(rect.y, obstacle.y) < min(rect.y + rect.height, obstacle.y + obstacle.height)
               and left - gap + 0.01 < obstacle.x + obstacle.width
               and obstacle.x < right + gap - 0.01
               for pid, obstacle in rects.items()):
            return False
        rects[child] = replace(rect, x=candidate)
        return True

    rows = defaultdict(list)
    for xref in rects:
        rows[ranks.get(xref, 0)].append(xref)
    moved = False
    for row in rows.values():
        row.sort(key=lambda pid: (rects[pid].x, pid))
        for family, members in groupby(row, key=families.get):
            if family is None:
                continue
            siblings = list(members)
            if len(siblings) < 2:
                continue
            hub_x = hub_points[family[2]].x
            anchor = min(range(len(siblings)), key=lambda i: abs(center(siblings[i]) - hub_x))
            for i in range(anchor - 1, -1, -1):
                moved |= move_toward(siblings[i], siblings[i + 1], hub_x, 1)
            for i in range(anchor + 1, len(siblings)):
                moved |= move_toward(siblings[i], siblings[i - 1], hub_x, -1)
    return moved


def layout_graph_family_grid(layout: LayoutInput, *, progress=None, _attempts=None,
                             _gap_x_override=None,
                             _gap_y_override=None, _placement_pass=0,
                             _fast_attempt=False, _compact_siblings=True,
                             _routing_durations=None) -> LayoutResult:
    if not layout.nodes:
        return LayoutResult((), (), 0.0, 0.0)

    attempts = count(1) if _attempts is None else _attempts
    routing_durations = [] if _routing_durations is None else _routing_durations
    attempt = next(attempts)

    def report(message, *values):
        if progress is not None:
            progress(attempt, tr(message, *values))

    report('Platzierung wird vorbereitet…')
    from .layout_engine import _node_size
    from .layout_engine_working_okay import _dot_executable, _orient, _points

    dot = _dot_executable()
    if not dot:
        raise RuntimeError(tr('Für die Familienknoten-Engine wird Graphviz (dot.exe) benötigt.'))

    nodes = {node.xref: node for node in layout.nodes}
    person_ids = {xref: f"P{index}" for index, xref in enumerate(sorted(nodes))}
    xref_by_person_id = {value: key for key, value in person_ids.items()}
    partner_edges = [edge for edge in layout.edges
                     if edge.relationship_type in _PARTNER_TYPES]
    parent_edges = [edge for edge in layout.edges
                    if edge.relationship_type in _PARENT_TYPES]

    partner_by_pair = defaultdict(list)
    partner_pair_by_family = {}
    for edge in partner_edges:
        pair = tuple(sorted((edge.source_xref, edge.target_xref)))
        partner_by_pair[pair].append(edge)
        if edge.family_xref:
            partner_pair_by_family[edge.family_xref] = pair

    # Preserve each FAM's edge provenance, but merge repeated family records
    # for the same documented couple into one visual junction and one child set.
    records = defaultdict(list)
    for edge in parent_edges:
        records[edge.family_xref or f"__edge__:{edge.edge_id}"].append(edge)
    pair_children = defaultdict(lambda: defaultdict(list))
    single_families = defaultdict(list)
    for family_id, edges in records.items():
        parents = tuple(sorted({edge.source_xref for edge in edges}))
        pair = partner_pair_by_family.get(family_id)
        if pair and set(parents).issubset(pair):
            for edge in edges:
                pair_children[pair][edge.target_xref].append(edge)
        elif len(parents) == 2 and parents in partner_by_pair:
            for edge in edges:
                pair_children[parents][edge.target_xref].append(edge)
        else:
            by_child = defaultdict(list)
            for edge in edges:
                by_child[edge.target_xref].append(edge)
            # A focused view can show one parent's path to one child and the
            # other parent's path to a sibling. A shared hub would require
            # both parents to precede every child, which can contradict ranks.
            for child_edges in by_child.values():
                visible_parents = tuple(sorted({edge.source_xref for edge in child_edges}))
                single_families[(family_id, visible_parents)].extend(child_edges)

    ranks, diagnostics, cycle_nodes = _family_generation_ranks(layout)
    opts = layout.options
    gap_x = max(
        opts.horizontal_gap + 2.0 * opts.parallel_line_spacing,
        2.0 * opts.vertical_object_clearance
        + 2.0 * opts.parallel_line_spacing,
    )
    if _gap_x_override is not None:
        gap_x = max(gap_x, _gap_x_override)
    # Reserve several parallel routing lanes between generation rows up front.
    # Merely routing around people boxes is insufficient: when all generations
    # are tightly packed, distinct family buses are forced onto the same rail.
    requested_gap_y = max(
        opts.minimum_generation_gap,
        min(opts.vertical_gap, opts.maximum_generation_gap),
    )
    # The configured maximum caps the requested base gap, not the additional
    # routing corridor. Previously the final min(maximum, ...) erased both
    # vertical_gap and line-clearance effects for common settings.
    routing_corridor = (2.0 * opts.vertical_object_clearance
                        + 6.0 * opts.parallel_line_spacing)
    preferred_gap_y = max(requested_gap_y, routing_corridor)
    # The configured maximum is the normal placement target. If a strict,
    # collision-free route cannot fit between generation rows, retries may
    # expand that physical gap; widening only the cohort rows cannot create
    # the vertical channels that child branches need.
    gap_y = max(preferred_gap_y, _gap_y_override or 0.0)

    def quote(value):
        return json.dumps(value, ensure_ascii=False)

    lines = [
        "digraph FamilyGrid {",
        ("graph [rankdir=TB, splines=ortho, concentrate=false, "
         f'nodesep="{gap_x / 72.0:.4f}", ranksep="{gap_y / 72.0:.4f}", '
         'pad="0.20", outputorder=edgesfirst, ordering=out];'),
        ('node [shape=box, fixedsize=true, style="filled", fillcolor="#f4f6f8", '
         'color="#526273", penwidth=0.8, fontname="Arial", fontsize=11, '
         'margin="0.08,0.05"];'),
        'edge [dir=none, arrowhead=none, color="#607487", penwidth=0.8];',
    ]
    for xref in sorted(nodes):
        width, height = _node_size(nodes[xref].label or xref, opts.node_scale, opts.font_ratio)
        lines.append(
            f'{person_ids[xref]} [label={quote(nodes[xref].label or xref)}, '
            f'width="{width / 72.0:.4f}", height="{height / 72.0:.4f}"];'
        )

    couple_ids = {pair: f"U{index}" for index, pair in enumerate(sorted(partner_by_pair))}
    # Each family with one parent has its own hub. Couples reuse their one
    # partnership hub even when multiple GEDCOM FAM records share that pair.
    single_hubs = {key: f"H{index}" for index, key in enumerate(sorted(single_families))}
    all_hub_ranks = defaultdict(list)
    for pair, node_id in couple_ids.items():
        # Keep the couple junction on the lower partner's row, so child
        # branches always leave below both partners.
        rank = max(ranks.get(xref, 0) for xref in pair) * 2
        all_hub_ranks[rank].append(node_id)
        lines.append(f'{node_id} [shape=point, label="", width="0.035", height="0.035", style=invis];')
    for (family_id, parents), node_id in single_hubs.items():
        rank = (max((ranks.get(parent, 0) for parent in parents), default=0) * 2) + 1
        all_hub_ranks[rank].append(node_id)
        lines.append(f'{node_id} [shape=point, label="", width="0.035", height="0.035", style=invis];')

    # Give each generation an explicit invisible anchor. Graphviz's same-rank
    # sets alone are not ordered; crossed pedigree loops can otherwise cause
    # it to place a child row above its parents despite the numeric rank map.
    rank_map = {xref: ranks.get(xref, 0) * 2 for xref in nodes}
    people_by_rank = defaultdict(list)
    for xref, rank in rank_map.items():
        people_by_rank[rank].append(person_ids[xref])
    ordered_ranks = sorted(set(people_by_rank) | set(all_hub_ranks))
    rank_anchor_ids = {}
    for index, rank in enumerate(ordered_ranks):
        anchor = f"R{index}"
        rank_anchor_ids[rank] = anchor
        lines.append(
            f'{anchor} [shape=point, label="", width="0.01", height="0.01", style=invis];'
        )
        members = people_by_rank.get(rank, []) + all_hub_ranks.get(rank, [])
        lines.append("{ rank=same; " + "; ".join([anchor] + members) + "; }")
    for first, second in zip(ordered_ranks, ordered_ranks[1:]):
        lines.append(
            f'{rank_anchor_ids[first]} -> {rank_anchor_ids[second]} '
            '[style=invis, weight=1000, minlen=1, constraint=true];'
        )

    # Partner edges are split at a shared point. The point is also the sole
    # source for all children of the couple. Ports enforce side-to-side
    # partnership and downward-only parent output.
    partner_draw_ids = {}
    partner_draw_edges = {}
    for pair, node_id in couple_ids.items():
        left, right = sorted(pair, key=lambda xref: (nodes[xref].label.casefold(), xref))
        edge_ids = tuple(sorted(edge.edge_id for edge in partner_by_pair[pair]))
        style = ("dashed" if opts.dash_unmarried_partnerships
                 and all(edge.relationship_type == "partnership"
                         for edge in partner_by_pair[pair]) else "solid")
        first_id, second_id = f"PL{len(partner_draw_ids)}", f"PR{len(partner_draw_ids)}"
        partner_draw_ids[(pair, "left")] = first_id
        partner_draw_ids[(pair, "right")] = second_id
        partner_draw_edges[first_id] = (edge_ids, "#7b5aa6", style == "dashed")
        partner_draw_edges[second_id] = (edge_ids, "#7b5aa6", style == "dashed")
        lines.append(
            f'{person_ids[left]} -> {node_id} [id={quote(first_id)}, color="#7b5aa6", '
            f'style="{style}", tailport=e, headport=w, constraint=false];'
        )
        lines.append(
            f'{node_id} -> {person_ids[right]} [id={quote(second_id)}, color="#7b5aa6", '
            f'style="{style}", tailport=e, headport=w, constraint=false];'
        )
        # Keep same-generation partners and their one connector in horizontal
        # order. Edges between different generations remain unconstrained.
        if rank_map[left] == rank_map[right]:
            lines.extend((
                f'{person_ids[left]} -> {node_id} [style=invis, weight=100, constraint=true];',
                f'{node_id} -> {person_ids[right]} [style=invis, weight=100, constraint=true];',
            ))

    child_draw_ids = {}
    child_draw_meta = {}
    family_meta = []
    for pair, by_child in sorted(pair_children.items()):
        hub = couple_ids[pair]
        children = tuple(sorted(by_child))
        for child in children:
            draw_id = f"J{len(child_draw_ids)}"
            edges = tuple(sorted(edge.edge_id for edge in by_child[child]))
            child_draw_ids[(pair, child)] = draw_id
            child_draw_meta[draw_id] = (edges, pair, child)
            lines.append(
                f'{hub} -> {person_ids[child]} [id={quote(draw_id)}, style=invis, '
                'tailport=s, headport=n, minlen=1, weight=12];'
            )
            # A second, direct rank constraint guards against rank=same groups
            # in other paths pulling this child above its couple hub. It has no
            # visible route and does not create a genealogy edge.
            for parent in pair:
                if parent in cycle_nodes or child in cycle_nodes:
                    continue
                lines.append(
                    f'{person_ids[parent]} -> {person_ids[child]} '
                    '[style=invis, tailport=s, headport=n, minlen=1, weight=20];'
                )
        family_ids = tuple(sorted({edge.family_xref for es in by_child.values()
                                   for edge in es if edge.family_xref}))
        family_meta.append((hub, family_ids[0] if family_ids else "", pair, children))

    single_draw_ids = {}
    for key, edges in sorted(single_families.items()):
        family_id, parents = key
        hub = single_hubs[key]
        children = tuple(sorted({edge.target_xref for edge in edges}))
        for parent in parents:
            source_id = f"S{len(single_draw_ids)}"
            single_draw_ids[(key, "source", parent)] = source_id
            lines.append(
                f'{person_ids[parent]} -> {hub} [id={quote(source_id)}, style=invis, '
                'tailport=s, minlen=1, weight=12];'
            )
        for child in children:
            child_id = f"K{len(single_draw_ids)}"
            single_draw_ids[(key, "child", child)] = child_id
            lines.append(
                f'{hub} -> {person_ids[child]} [id={quote(child_id)}, style=invis, '
                'tailport=s, headport=n, minlen=1, weight=12];'
            )
        family_meta.append((hub, family_id if family_id.startswith("@") else "",
                            parents, children))
    lines.append("}")

    report('Graphviz platziert die Personen…')
    completed = subprocess.run(
        [dot, "-Tjson"], input="\n".join(lines), text=True,
        encoding="utf-8", capture_output=True, check=True,
        timeout=25 if _fast_attempt else 90,
    )
    graph = json.loads(completed.stdout)
    min_x, min_y, max_x, max_y = map(float, graph["bb"].split(","))
    rects = {}
    hub_points = {}
    hub_id_to_meta = {}
    for pair, node_id in couple_ids.items():
        hub_id_to_meta[node_id] = ("couple", pair)
    for key, node_id in single_hubs.items():
        hub_id_to_meta[node_id] = ("single", key)
    object_by_gvid = {}
    for item in graph.get("objects", ()):
        name = item.get("name")
        if name is None:
            continue
        object_by_gvid[item.get("_gvid")] = name
        if not item.get("pos"):
            continue
        center_x, center_y = map(float, item["pos"].split(","))
        if name in hub_id_to_meta:
            hub_points[name] = LayoutPoint(center_x - min_x, max_y - center_y)
        elif name in xref_by_person_id:
            xref = xref_by_person_id[name]
            width, height = float(item["width"]) * 72.0, float(item["height"]) * 72.0
            rects[xref] = LayoutRect(center_x - min_x - width / 2.0,
                                     max_y - center_y - height / 2.0,
                                     width, height)

    report('Boxpositionen werden für das Routing vorbereitet…')
    compacted = _compact_siblings and _compact_leaf_siblings(
        layout, rects, ranks, family_meta, hub_points, gap_x,
    )
    # Box positions are fixed during routing. Any optional post-processing
    # of partner positions happens after the snapshot is retired.
    if opts.indexed_routing:
        rects = IndexedBoxes(rects)

    # Keep the single graphviz family connector as the canonical marriage /
    # partnership junction. Moving it after layout would detach child routes
    # from the node that Graphviz already used to place them.
    couple_ports = {}
    for pair in couple_ids:
        left, right = sorted(pair, key=lambda xref: (
            rects[xref].x + rects[xref].width / 2.0, xref,
        ))
        left_rect, right_rect = rects[left], rects[right]
        left_port = LayoutPoint(left_rect.x + left_rect.width,
                                left_rect.y + left_rect.height / 2.0)
        right_port = LayoutPoint(right_rect.x,
                                 right_rect.y + right_rect.height / 2.0)
        hub = hub_points.get(couple_ids[pair], LayoutPoint(0.0, 0.0))
        couple_ports[pair] = (left, right, left_port, right_port, hub)

    parsed = {}
    for item in graph.get("edges", ()):
        draw_id = item.get("id", "")
        if draw_id not in partner_draw_edges and draw_id not in child_draw_meta and draw_id not in single_draw_ids.values():
            tail, head = object_by_gvid.get(item.get("tail")), object_by_gvid.get(item.get("head"))
            draw_id = item.get("id", "")
            if not draw_id and tail and head:
                draw_id = f"{tail}>{head}"
        raw = item.get("pos", "")
        if raw:
            parsed[draw_id] = _points(raw, min_x, max_y)

    # Attach all original genealogical IDs to the shared route from couple
    # junction to each child. The person-level calculation graph is unchanged.
    routing_started = time.perf_counter()
    routes_by_edge = {}
    junctions = []
    marriage_points = set()
    graphviz_detour_count = 0
    graphviz_fallback_count = 0
    partner_route_fallback_count = 0
    route_fallback_details = []
    reserved_segments = IndexedLines() if opts.indexed_routing else []
    children_by_pair = {pair: tuple(sorted(children))
                        for pair, children in pair_children.items()}
    couple_anchors = {}
    selected_family_exits = {}
    # Couples that need a child junction reserve that exit before childless
    # partner routes can occupy its vertical channel. Otherwise an unrelated
    # marriage routed earlier/later in ID order can consume every legal point
    # on the couple line and make the required family output impossible.
    couple_route_order = sorted(
        couple_ids.items(),
        key=lambda item: (
            not bool(children_by_pair.get(item[0])),
            -len(children_by_pair.get(item[0], ())),
            item[0],
        ),
    )
    for index, (pair, node_id) in enumerate(couple_route_order, 1):
        report('Routing der Partnerverbindungen ({0} von {1})', index, len(couple_route_order))
        pair_edges = partner_by_pair[pair]
        pair_children_visible = bool(children_by_pair.get(pair))
        left, right, left_port, right_port, hub = couple_ports[pair]
        # These must be loaded per pair. Previously the names leaked from the
        # couple_ports construction loop, so every non-adjacent pair could be
        # routed from the *last* couple's box coordinates.
        left_rect, right_rect = rects[left], rects[right]
        hub = _free_partner_hub_x(
            hub, left_port, right_port, rects, pair, set(pair),
            reserved_segments, opts.parallel_line_spacing,
        )
        route_start, route_end = left_port, right_port
        partner_path = ()
        adjacent_same_row = (
            _partners_are_adjacent(left_rect, right_rect, rects, set(pair))
            and abs(left_port.y - right_port.y) < 0.1
        )
        if adjacent_same_row and not pair_children_visible:
            direct = (left_port, right_port)
            if _valid_family_path(
                    direct, rects, set(pair), opts.vertical_object_clearance,
                    reserved_segments, opts.parallel_line_spacing, pair):
                partner_path = direct
        if not partner_path:
            # A side exit is reserved for a clear, directly adjacent couple.
            spacing = opts.parallel_line_spacing
            clearance = opts.vertical_object_clearance
            route_start, route_end = (
                LayoutPoint(_free_parent_bottom_x(rect, clearance, spacing, reserved_segments, pair),
                            rect.y + rect.height)
                for rect in (left_rect, right_rect)
            )
        if not partner_path and route_start.y > route_end.y:
            route_start, route_end = route_end, route_start

        # A side-to-side line through adjacent partners leaves no room for a
        # downward child stem between their boxes. Couples with visible
        # children therefore connect below the boxes, where the single shared
        # family exit can be placed on a real horizontal segment.
        lower_family_bus_required = pair_children_visible and adjacent_same_row
        if not partner_path and lower_family_bus_required:
            children = children_by_pair[pair]
            max_lane_y = min(rects[child].y for child in children) - (
                opts.vertical_object_clearance + 0.3
            )
            bottom_ports = {
                id(left_rect): _free_parent_bottom_x(
                    left_rect, opts.vertical_object_clearance,
                    opts.parallel_line_spacing, reserved_segments, pair,
                ),
                id(right_rect): _free_parent_bottom_x(
                    right_rect, opts.vertical_object_clearance,
                    opts.parallel_line_spacing, reserved_segments, pair,
                ),
            }
            partner_path, lower_hub = _lower_partner_bus(
                left_rect, right_rect, hub, rects, set(pair),
                opts.vertical_object_clearance, reserved_segments,
                opts.parallel_line_spacing, pair, max_lane_y, bottom_ports,
                children=children, junction_radius=opts.junction_point_diameter / 2.0,
            )
            if partner_path:
                hub = lower_hub
        if not partner_path:
            # Prefer a short local orthogonal connection first. Routing every
            # non-adjacent couple on a lower bus made that bus descend below
            # every intervening box, even when a much shorter clear channel
            # was available. In dense trees this produced the large outer
            # loops seen in the preview.
            partner_path = _simple_orthogonal_link(
                route_start, route_end, rects, set(pair),
                opts.vertical_object_clearance, reserved_segments,
                opts.parallel_line_spacing, pair,
            )

        if not partner_path and not lower_family_bus_required:
            # Keep the lower family bus as a fallback when nearby channels
            # are blocked. The one child junction remains anchored to the
            # actual partner route in either case.
            children = children_by_pair.get(pair, ())
            max_lane_y = (
                min(rects[child].y for child in children)
                - opts.vertical_object_clearance - 0.3
                if children else _next_generation_lane_limit(
                    rects, set(pair),
                    max(left_rect.y + left_rect.height,
                        right_rect.y + right_rect.height),
                    opts.vertical_object_clearance,
                )
            )
            bottom_ports = {
                id(left_rect): _free_parent_bottom_x(
                    left_rect, opts.vertical_object_clearance,
                    opts.parallel_line_spacing, reserved_segments, pair,
                ),
                id(right_rect): _free_parent_bottom_x(
                    right_rect, opts.vertical_object_clearance,
                    opts.parallel_line_spacing, reserved_segments, pair,
                ),
            }
            partner_path, lower_hub = _lower_partner_bus(
                left_rect, right_rect, hub, rects, set(pair),
                opts.vertical_object_clearance, reserved_segments,
                opts.parallel_line_spacing, pair, max_lane_y, bottom_ports,
                children=children, junction_radius=opts.junction_point_diameter / 2.0,
            )
            if partner_path:
                hub = lower_hub
        # Route the connection as one continuous path. Joining two independently
        # routed Graphviz halves can make them cross and create a large loop.
        if not partner_path:
            if _fast_attempt:
                partner_path = _simple_orthogonal_link(
                    route_start, route_end, rects, set(pair),
                    opts.vertical_object_clearance, reserved_segments,
                    opts.parallel_line_spacing, pair,
                )
            else:
                partner_path = _family_route_any_direction(
                    route_start, route_end, rects, set(pair),
                    opts.vertical_object_clearance, reserved_segments,
                    opts.parallel_line_spacing, pair,
                    max_lane_y=_next_generation_lane_limit(
                        rects, set(pair),
                        max(left_rect.y + left_rect.height,
                            right_rect.y + right_rect.height),
                        opts.vertical_object_clearance,
                    ),
                )
        if partner_path:
            partner_path = _orthogonal_route(
                _snap_orthogonal(partner_path), "partner",
            )
            partner_path, anchor = _insert_partner_anchor(partner_path, hub)
        else:
            # A provisional Graphviz route is only used to finish this pass;
            # the whole placement is discarded and widened below.
            partner_route_fallback_count += 1
            route_fallback_details.append(
                tr('Partner {0}: keine gültige Route zwischen {1} und {2}', f'{pair}', f'{route_start!r}', f'{route_end!r}')
            )
            first_id = partner_draw_ids[(pair, "left")]
            second_id = partner_draw_ids[(pair, "right")]
            first_path = _orient(parsed.get(first_id, ()), left_port, hub)
            second_path = _orient(parsed.get(second_id, ()), hub, right_port)
            partner_path = (tuple(first_path) + tuple(second_path[1:])
                            if len(first_path) >= 2 and len(second_path) >= 2
                            else (left_port, right_port))
            partner_path = _orthogonal_route(
                _snap_orthogonal(partner_path), "partner",
            )
            anchor = hub
        hub_points[node_id] = anchor
        couple_anchors[pair] = anchor
        reserved_segments.extend((pair, first, second)
                                 for first, second in _route_segments(partner_path))
        for edge in pair_edges:
            routes_by_edge[edge.edge_id] = partner_path
        if children_by_pair.get(pair):
            marriage_points.add(anchor)
            selected_hub = _family_exit_on_partner_line(
                anchor, partner_path, pair,
                set(children_by_pair[pair]), rects,
                opts.vertical_object_clearance, reserved_segments,
                opts.parallel_line_spacing, pair,
                opts.junction_point_diameter / 2.0,
            )
            # The shortest partner route may be geometrically valid but leave
            # no downward stem on its line. Re-route that couple as a lower
            # bus and accept it only if the new line provides a clear family
            # exit. This couples partner routing to the child-junction
            # constraint instead of widening an unrelated part of the graph.
            if selected_hub is None:
                old_path = partner_path
                old_anchor = anchor
                old_reserved = [item for item in reserved_segments
                                if item[0] == pair]
                remaining = [
                    item for item in reserved_segments if item[0] != pair
                ]
                reserved_segments = IndexedLines(remaining) if opts.indexed_routing else remaining
                children = children_by_pair[pair]
                max_lane_y = min(rects[child].y for child in children) - (
                    opts.vertical_object_clearance + 0.3
                )
                bottom_ports = {
                    id(left_rect): _free_parent_bottom_x(
                        left_rect, opts.vertical_object_clearance,
                        opts.parallel_line_spacing, reserved_segments, pair,
                    ),
                    id(right_rect): _free_parent_bottom_x(
                        right_rect, opts.vertical_object_clearance,
                        opts.parallel_line_spacing, reserved_segments, pair,
                    ),
                }
                candidate_path, candidate_hub = _lower_partner_bus(
                    left_rect, right_rect, old_anchor, rects, set(pair),
                    opts.vertical_object_clearance, reserved_segments,
                    opts.parallel_line_spacing, pair, max_lane_y, bottom_ports,
                    children=children, junction_radius=opts.junction_point_diameter / 2.0,
                )
                candidate_exit = None
                if candidate_path:
                    candidate_path = _orthogonal_route(
                        _snap_orthogonal(candidate_path), "partner",
                    )
                    candidate_path, candidate_anchor = _insert_partner_anchor(
                        candidate_path, candidate_hub,
                    )
                    candidate_exit = _family_exit_on_partner_line(
                        candidate_anchor, candidate_path, pair,
                        set(children), rects,
                        opts.vertical_object_clearance, reserved_segments,
                        opts.parallel_line_spacing, pair,
                        opts.junction_point_diameter / 2.0,
                    )
                if candidate_exit is not None:
                    partner_path, anchor, selected_hub = (
                        candidate_path, candidate_anchor, candidate_exit
                    )
                    hub_points[node_id] = selected_hub
                    couple_anchors[pair] = selected_hub
                    marriage_points.discard(old_anchor)
                    marriage_points.add(selected_hub)
                    for edge in pair_edges:
                        routes_by_edge[edge.edge_id] = partner_path
                    reserved_segments.extend(
                        (pair, first, second)
                        for first, second in _route_segments(partner_path)
                    )
                else:
                    partner_path, anchor = old_path, old_anchor
                    reserved_segments.extend(old_reserved)
            exit_is_free = selected_hub is not None
            if not exit_is_free:
                graphviz_fallback_count += 1
                route_fallback_details.append(
                    tr('Familienausgang {0}: kein freier Punkt auf Partnerkante', f'{pair}')
                )
                selected_hub = anchor
            selected_family_exits[pair] = selected_hub
            if selected_hub != anchor:
                hub_points[node_id] = selected_hub
                couple_anchors[pair] = selected_hub
                marriage_points.discard(anchor)
                marriage_points.add(selected_hub)
            if exit_is_free:
                row_bottom = max(
                    (rect.y + rect.height for xref, rect in rects.items()
                     if rect.y - 0.1 <= selected_hub.y
                     <= rect.y + rect.height + 0.1),
                    default=selected_hub.y,
                )
                release_y = row_bottom + opts.vertical_object_clearance + 0.3
                reserved_segments.append(_RoutingGuard((
                    pair, selected_hub,
                    LayoutPoint(selected_hub.x, release_y),
                )))
                # Protect the marked hub against lines routed later, in both
                # axes. These are collision reservations, not rendered edges.
                radius = opts.junction_point_diameter / 2.0 + 1.7
                reserved_segments.append((pair, selected_hub, selected_hub))
                reserved_segments.extend((
                    _RoutingGuard((pair, LayoutPoint(selected_hub.x - radius, selected_hub.y),
                                   LayoutPoint(selected_hub.x + radius, selected_hub.y))),
                    _RoutingGuard((pair, LayoutPoint(selected_hub.x, selected_hub.y - radius),
                                   LayoutPoint(selected_hub.x, selected_hub.y + radius))),
                ))
    def child_route_priority(item):
        (pair, child), _draw_id = item
        junction = hub_points[couple_ids[pair]]
        target_rect = rects[child]
        target = LayoutPoint(target_rect.x + target_rect.width / 2.0,
                             target_rect.y)
        left = min(junction.x, target.x) - opts.vertical_object_clearance
        right = max(junction.x, target.x) + opts.vertical_object_clearance
        top = junction.y - opts.vertical_object_clearance
        bottom = target.y + opts.vertical_object_clearance
        blocked_boxes = sum(
            1 for xref, rect in boxes_in_bounds(rects, (
                left - opts.vertical_object_clearance, top - opts.vertical_object_clearance,
                right + opts.vertical_object_clearance, bottom + opts.vertical_object_clearance))
            if xref not in set(pair) | {child}
            and rect.x - opts.vertical_object_clearance < right
            and rect.x + rect.width + opts.vertical_object_clearance > left
            and rect.y - opts.vertical_object_clearance < bottom
            and rect.y + rect.height + opts.vertical_object_clearance > top
        )
        blocked_tracks = sum(
            1 for _owner, first, second in nearby_lines(reserved_segments, junction, target, 0.0)
            if (max(min(junction.x, target.x), min(first.x, second.x))
                <= min(max(junction.x, target.x), max(first.x, second.x))
                and max(min(junction.y, target.y), min(first.y, second.y))
                <= min(max(junction.y, target.y), max(first.y, second.y)))
        )
        return (-blocked_boxes, -blocked_tracks,
                -(target.y - junction.y), -abs(target.x - junction.x),
                pair, child)

    # Greedy lane reservations are order-sensitive. Route the most constrained
    # (box- and track-dense) branches first so simple early branches cannot
    # consume the only legal channels needed by difficult pedigree crossings.
    report('Kinderzweige werden für das Routing sortiert…')
    child_route_order = sorted(child_draw_ids.items(), key=child_route_priority)
    for index, ((pair, child), draw_id) in enumerate(child_route_order, 1):
        report('Routing der Kinderzweige ({0} von {1})', index, len(child_route_order))
        node_id = couple_ids[pair]
        # The family exit was chosen and reserved while routing the partner
        # edge, before unrelated partner routes could occupy its channel.
        junction = hub_points.get(node_id, LayoutPoint(0, 0))
        target = rects[child]
        child_top = LayoutPoint(target.x + target.width / 2.0, target.y)
        graphviz_path = _orient(parsed.get(draw_id, ()), junction, child_top)
        if len(graphviz_path) < 2:
            graphviz_path = (junction, LayoutPoint(junction.x, child_top.y), child_top)
        if graphviz_path[0] != junction:
            graphviz_path = (junction,) + tuple(graphviz_path)
        if graphviz_path[-1] != child_top:
            graphviz_path = tuple(graphviz_path) + (child_top,)
        graphviz_path = _snap_orthogonal(graphviz_path)
        if any(second.y < first.y - 0.05
               for first, second in zip(graphviz_path, graphviz_path[1:])):
            graphviz_detour_count += 1
            graphviz_path = _force_child_route_down(
                graphviz_path, junction, child_top,
            )
        preferred_channels = tuple(point.x for point in graphviz_path[1:-1])
        # Re-route each family branch through explicit, reserved orthogonal
        # channels. Graphviz's orthogonal spline output can put unrelated
        # family buses on the same rail even when its person placement is
        # sound; placement and visual lane allocation are separate concerns.
        path = _route_to_child(
            junction, child, rects, {child}, opts, reserved_segments, pair,
            _fast_attempt, preferred_channels, allow_side=True,
        )
        if path:
            child_top = path[-1]
        if not path:
            graphviz_fallback_count += 1
            route_fallback_details.append(
                tr('Kinderzweig {0} -> {1}: Generationenkorridor {2} bis {3}', f'{pair}', f'{child}', f'{junction!r}', f'{child_top!r}')
            )
            path = _separate_child_approach(
                graphviz_path, junction, child_top, rects, set(pair) | {child},
                opts.vertical_object_clearance, opts.parallel_line_spacing,
                reserved_segments, pair,
            )
        else:
            path = _snap_orthogonal(path)
        for edge in pair_children[pair][child]:
            routes_by_edge[edge.edge_id] = path
        reserved_segments.extend((pair, first, second)
                                 for first, second in zip(path, path[1:]))

    for index, (key, edges) in enumerate(single_families.items(), 1):
        report('Routing der Familien ohne sichtbare Paarkante ({0} von {1})', index, len(single_families))
        hub = single_hubs[key]
        junction = hub_points.get(hub, LayoutPoint(0, 0))
        parents = tuple(sorted({edge.source_xref for edge in edges}))
        children = tuple(sorted({edge.target_xref for edge in edges}))
        owner = ("single", key)
        if len(parents) == 1 and len(children) == 1:
            path, new_junction = _route_single_parent_child(
                parents[0], children[0], junction, rects, reserved_segments,
                opts, owner, _fast_attempt)
            if path:
                hub_points[hub] = new_junction
                for edge in edges:
                    routes_by_edge[edge.edge_id] = path
                reserved_segments.extend(
                    (owner, first, second) for first, second in zip(path, path[1:]))
                continue
        family = _route_family_without_partner(
            parents, children, junction, rects, reserved_segments, opts, owner, _fast_attempt,
        )
        if family is None:
            graphviz_fallback_count += len(children)
            route_fallback_details.append(tr(
                'Familienknoten {0}: kein freier Kanal für Eltern- und Kinderanschlüsse nahe {1}',
                repr(key), repr(junction),
            ))
            continue
        junction, parent_paths, child_paths = family
        hub_points[hub] = junction
        for edge in edges:
            routes_by_edge[edge.edge_id] = (
                parent_paths[edge.source_xref] + child_paths[edge.target_xref][1:]
            )
        reserved_segments.extend(
            (owner, first, second)
            for path in (*parent_paths.values(), *child_paths.values())
            for first, second in _route_segments(path)
        )

    routing_durations.append(time.perf_counter() - routing_started)
    report('Routen und Familienknoten werden zusammengeführt…')
    for hub, family_id, parents, children in family_meta:
        pair = tuple(parents) if len(parents) == 2 else None
        point = couple_anchors.get(pair) if pair in couple_ids else hub_points.get(hub)
        if point is None:
            continue
        junctions.append(LayoutFamilyJunction(
            family_id, "biological_parent_child", point, point.y,
            tuple(parents), tuple(children), False,
        ))

    if opts.adjacent_extra_partners and not (graphviz_fallback_count or partner_route_fallback_count):
        rects = dict(rects)
        _place_adjacent_extra_partners(layout, rects, routes_by_edge, gap_x, max_x - min_x)
    if opts.parallel_line_spacing > 0 and not (graphviz_fallback_count or partner_route_fallback_count):
        # Snapping and joining legs also change the final geometry. Verify
        # visible tracks without any of the temporary routing guards.
        final_lines = IndexedLines()
        family_paths = defaultdict(set)
        for pair, edges in partner_by_pair.items():
            family_paths[pair].update(routes_by_edge[edge.edge_id] for edge in edges)
        for pair, children in pair_children.items():
            family_paths[pair].update(routes_by_edge[edge.edge_id]
                                      for edges in children.values() for edge in edges)
        for key, edges in single_families.items():
            family_paths[("single", key)].update(routes_by_edge[edge.edge_id] for edge in edges)
        for owner, paths in family_paths.items():
            if any(not _route_lines_are_clear(path, final_lines, opts.parallel_line_spacing, owner)
                   for path in paths):
                graphviz_fallback_count += 1
                route_fallback_details.append(tr(
                    'Linienabstand an einem Knick oder Ende der Familie {0}', repr(owner)))
                break
            final_lines.extend((owner, first, second) for path in paths
                               for first, second in _route_segments(path))
    edge_by_id = {edge.edge_id: edge for edge in layout.edges}
    routes = tuple(LayoutRoute(edge.edge_id, routes_by_edge.get(edge.edge_id, ()))
                   for edge in layout.edges)
    grouped = defaultdict(set)
    for edge_id, points in routes_by_edge.items():
        edge = edge_by_id[edge_id]
        if edge.relationship_type in _PARTNER_TYPES:
            color = "#7b5aa6"
            dashed = (edge.relationship_type == "partnership"
                      and opts.dash_unmarried_partnerships)
        else:
            color, dashed = "#607487", False
        for first, second in zip(points, points[1:]):
            if abs(first.x - second.x) + abs(first.y - second.y) < 0.02:
                continue
            a, b = (round(first.x, 3), round(first.y, 3)), (round(second.x, 3), round(second.y, 3))
            grouped[(color, dashed, *sorted((a, b)))].add(edge_id)
    visible_segments = tuple(
        (color, dashed, LayoutPoint(*first), LayoutPoint(*second), tuple(sorted(ids)))
        for (color, dashed, first, second), ids in sorted(grouped.items())
    )
    canvas_width = max_x - min_x + 20.0
    canvas_height = max_y - min_y + 20.0
    result_diagnostics = list(diagnostics)
    if gap_y > preferred_gap_y + 0.1:
        result_diagnostics.append(
            tr('Der Generationsabstand wurde zur kollisionsfreien Linienführung automatisch von {0} auf {1} pt erweitert.', f'{preferred_gap_y:.1f}', f'{gap_y:.1f}')
        )
    if graphviz_detour_count:
        result_diagnostics.append(
            tr('{0} vorläufige Graphviz-Kinderwege wurden durch regelgeprüfte Familienknoten-Routen ersetzt.', f'{graphviz_detour_count}')
        )
    if graphviz_fallback_count or partner_route_fallback_count:
        if compacted:
            # The original placement keeps the exact same routing budget.
            report('Neuer Versuch mit ursprünglichen Geschwisterpositionen…')
            return layout_graph_family_grid(
                layout, progress=progress, _attempts=attempts,
                _gap_x_override=_gap_x_override, _gap_y_override=_gap_y_override,
                _placement_pass=_placement_pass, _fast_attempt=_fast_attempt,
                _compact_siblings=False,
                _routing_durations=routing_durations,
            )
        # Provisional Graphviz routes are never returned. Retry the complete
        # placement with both wider cohort rows and more vertical lane space.
        # A child-route failure is often caused by a saturated generation
        # corridor; horizontal widening alone repeats the same impossible
        # search and can even increase the distance between the endpoints.
        if _fast_attempt:
            raise _FastLayoutUnavailable(
                tr('Der Schnellversuch konnte {0} Kinderzweig(e) und {1} Partnerkante(n) nicht innerhalb seines begrenzten Routingsuchraums kollisionsfrei bestätigen.', f'{graphviz_fallback_count}', f'{partner_route_fallback_count}')
            )
        if _placement_pass >= 24:
            raise RuntimeError(
                tr('Auch nach 24 Neuplatzierungen mit erweitertem horizontalem und vertikalem Routingabstand blieben {0} Kinderzweig(e) und {1} Partnerkante(n) ohne kollisionsfreien Kanal. Details: ', f'{graphviz_fallback_count}', f'{partner_route_fallback_count}')
                + "; ".join(route_fallback_details[:8])
                + tr('. Es wurde keine provisorische Graphviz-Route ausgegeben.')
            )
        report('Neuer Platzierungsversuch mit mehr Platz für die Linien…')
        return layout_graph_family_grid(
            layout, progress=progress, _attempts=attempts,
            _gap_x_override=gap_x + max(8.0, opts.parallel_line_spacing),
            _gap_y_override=(
                gap_y + max(8.0, opts.parallel_line_spacing)
                if graphviz_fallback_count or partner_route_fallback_count
                else gap_y
            ),
            _placement_pass=_placement_pass + 1,
            _compact_siblings=_compact_siblings,
            _routing_durations=routing_durations,
        )
    return LayoutResult(
        tuple(sorted(rects.items())), routes, canvas_width, canvas_height,
        tuple(result_diagnostics), tuple(sorted(junctions)),
        tuple(sorted(marriage_points)), visible_segments,
        tuple(sorted(marriage_points)),
        routing_attempt_seconds=tuple(routing_durations),
    )


def layout_graph_family_grid_fast(layout: LayoutInput, *, progress=None) -> LayoutResult:
    """Try a bounded layout first, then use the complete stable engine.

    Both attempts receive the exact same, already-computed ``LayoutInput``.
    The bounded attempt only returns a layout if it passes the same route
    construction checks; it never emits provisional Graphviz routes.
    """
    started = time.perf_counter()
    attempts = count(1)
    routing_durations = []
    try:
        result = layout_graph_family_grid(layout, progress=progress, _attempts=attempts,
                                          _fast_attempt=True, _routing_durations=routing_durations)
        elapsed = time.perf_counter() - started
        return replace(
            result,
            diagnostics=result.diagnostics + (
                tr('Schnellversuch: {0} Personen und {1} Kanten layoutet; alle Routenprüfungen bestanden ({2} s).', f'{len(layout.nodes)}', f'{len(layout.edges)}', f'{elapsed:.1f}'),
            ),
        )
    except (_FastLayoutUnavailable, subprocess.TimeoutExpired) as exc:
        elapsed = time.perf_counter() - started
        if progress is not None:
            progress(None, tr('Schnellversuch beendet. Standardlayout wird gestartet…'))
        stable_result = layout_graph_family_grid(layout, progress=progress, _attempts=attempts,
                                                _routing_durations=routing_durations)
        total_elapsed = time.perf_counter() - started
        message = (
            tr('Der Schnellversuch konnte keine vollständig geprüfte Route innerhalb des Zeit-/Suchlimits liefern; die stabile Familienknoten-Engine hat dieselbe berechnete Eingabe mit {0} Personen und {1} Kanten übernommen (Schnellversuch: {2} s, gesamtes Layout: {3} s).', f'{len(layout.nodes)}', f'{len(layout.edges)}', f'{elapsed:.1f}', f'{total_elapsed:.1f}')
        )
        reason = str(exc).strip()
        if reason:
            message += tr(' Grund: {0}', f'{reason}')
        return replace(
            stable_result,
            diagnostics=stable_result.diagnostics + (message,),
        )
