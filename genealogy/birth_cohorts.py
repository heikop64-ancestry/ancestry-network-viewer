"""Calendar-year cohorts used as the primary vertical layout levels."""
from __future__ import annotations

from statistics import median
from collections import defaultdict


def cohort_y_positions(nodes, ranks, sizes, options, edges=()):
    """Return shared y targets for 40-year birth cohorts (centered at ±20).

    The most recent dated rank supplies the cohort anchor. Every other person,
    regardless of graph rank, is assigned to the nearest 40-year cohort.
    Undated people inherit a rank median or an estimate from the nearest dated
    rank; these values remain layout-only.
    """
    dated_ranks = [rank for rank in set(ranks.values())
                   if any(nodes[xref].layout_year is not None
                          for xref, value in ranks.items() if value == rank)]
    if not dated_ranks:
        anchor = 0
        rank_medians = {}
    else:
        youngest_rank = max(dated_ranks)
        anchor = int(round(median(
            nodes[xref].layout_year for xref, rank in ranks.items()
            if rank == youngest_rank and nodes[xref].layout_year is not None
        )))
        rank_medians = {
            rank: int(round(median(nodes[xref].layout_year for xref, value in ranks.items()
                                   if value == rank and nodes[xref].layout_year is not None)))
            for rank in dated_ranks
        }
    years = {}
    for xref, node in nodes.items():
        if node.layout_year is not None:
            years[xref] = node.layout_year
        elif ranks[xref] in rank_medians:
            years[xref] = rank_medians[ranks[xref]]
        elif rank_medians:
            nearest = min(rank_medians, key=lambda rank: abs(rank - ranks[xref]))
            years[xref] = rank_medians[nearest] + 30 * (ranks[xref] - nearest)
        else:
            years[xref] = anchor + 30 * (ranks[xref] - max(ranks.values(), default=0))
    has_dates = any(node.layout_year is not None for node in nodes.values())
    if has_dates:
        cohorts = {xref: int(round((anchor - year) / 40.0))
                   for xref, year in years.items()}
    else:
        youngest_rank = max(ranks.values(), default=0)
        cohorts = {xref: youngest_rank - rank for xref, rank in ranks.items()}
    oldest = max(cohorts.values(), default=0)
    max_height = max((height for _width, height in sizes.values()), default=40.0)
    families_by_transition = defaultdict(set)
    families_by_cohort_transition = defaultdict(set)
    parent_types = {"biological_parent_child", "adoptive_parent_child",
                    "social_parent_child"}
    for edge in edges:
        if edge.relationship_type in parent_types:
            transition = (ranks.get(edge.source_xref, 0),
                         ranks.get(edge.target_xref, 0))
            families_by_transition[transition].add(
                edge.family_xref or edge.edge_id
            )
            cohort_transition = (cohorts[edge.source_xref],
                                 cohorts[edge.target_xref])
            families_by_cohort_transition[cohort_transition].add(
                edge.family_xref or edge.edge_id
            )
    max_lanes = max(
        1,
        max((len(families) for families in families_by_transition.values()),
            default=1),
        max((len(families) for families in families_by_cohort_transition.values()),
            default=1),
    )
    mandatory_corridor = (
        2 * options.vertical_object_clearance
        + max(0, max_lanes - 1) * options.parallel_line_spacing
        + options.minimum_generation_gap
    )
    configured_gap = max(
        options.minimum_generation_gap,
        min(options.vertical_gap, options.maximum_generation_gap),
    )
    cohort_pitch = max(100.0, max_height + configured_gap,
                       max_height + options.maximum_generation_gap,
                       max_height + mandatory_corridor)
    parent_gap = max(configured_gap, mandatory_corridor)
    if has_dates:
        parent_gap = min(options.maximum_generation_gap, max(
            parent_gap,
            max((abs(years[e.target_xref] - years[e.source_xref])
                 for e in edges if e.relationship_type in parent_types),
                default=0),
        ))
    positions = {xref: 16.0 + (oldest - cohort) * cohort_pitch
                 for xref, cohort in cohorts.items()}
    # Cohort grouping is the primary vertical rule, but a documented
    # parent-child edge is a hard direction constraint. If conflicting dates
    # put a child above a parent, move that child cohort member below it.
    incoming = defaultdict(set)
    for edge in edges:
        if (edge.relationship_type in parent_types
                and ranks.get(edge.target_xref, 0) >= ranks.get(edge.source_xref, 0)):
            incoming[edge.target_xref].add(edge.source_xref)
    for rank in sorted(set(ranks.values())):
        for child in sorted(xref for xref, value in ranks.items()
                            if value == rank and xref in incoming):
            positions[child] = max(
                positions[parent] + sizes[parent][1] + parent_gap
                for parent in incoming[child]
            )
    return positions
