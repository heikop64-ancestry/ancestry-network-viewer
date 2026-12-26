"""Read-only adapter from completed calculation results to layout data."""
from __future__ import annotations

from collections import defaultdict
import re
from statistics import median

from gedcom.model import GedcomDocument

from .layout_model import LayoutEdge, LayoutInput, LayoutNode, LayoutOptions
from .mrca import MRCAResult
from .relationships import biological_parent_edges
from .side_lines import SideLineResult
from .siblings import SiblingCalculationResult
from .spouses import SpouseResult
from .start_rules import CalculationResult


def _label(document: GedcomDocument, xref: str) -> str:
    person = document.people.get(xref)
    if person is None:
        return xref
    name = (person.name or "").replace("/", "").strip()
    name = name or xref
    birth = _year(person.birth_date)
    death = _year(person.death_date)
    dates = birth + ("–" + death if death else "") if birth else ("† " + death if death else "")
    return name + (f"\n{dates}" if dates else "")


def _year(value: str) -> str:
    """Extract a four-digit life year without assuming a GEDCOM date format."""
    match = re.search(r"(?<!\d)(1[0-9]{3}|20[0-9]{2})(?!\d)", value or "")
    return match.group(1) if match else ""


def _birth_year_for_layout(document: GedcomDocument, xref: str) -> int | None:
    person = document.people.get(xref)
    if person is None:
        return None
    value = _year(person.birth_date)
    if value:
        return int(value)
    if person.raw_record:
        for tag in ("BAPM", "CHR", "BAPT"):
            for event in person.raw_record.all(tag):
                value = _year(event.text("DATE"))
                if value:
                    return int(value)
    return None


def _estimated_layout_years(document: GedcomDocument, people: set[str],
                            edges: list[LayoutEdge]) -> dict[str, tuple[int | None, bool]]:
    """Use nearby dates only as private layout hints; never as person facts."""
    years = {xref: _birth_year_for_layout(document, xref) for xref in people}
    estimated: set[str] = set()
    neighbors: dict[str, list[tuple[str, int]]] = defaultdict(list)
    children_by_family: dict[str, set[str]] = defaultdict(set)
    for edge in edges:
        if edge.relationship_type in {"biological_parent_child", "adoptive_parent_child",
                                      "social_parent_child"}:
            # A broad 30-year parent-child interval is a neutral placement hint.
            neighbors[edge.source_xref].append((edge.target_xref, 30))
            neighbors[edge.target_xref].append((edge.source_xref, -30))
            if edge.family_xref:
                children_by_family[edge.family_xref].add(edge.target_xref)
        elif edge.relationship_type in {"marriage", "partnership"}:
            neighbors[edge.source_xref].append((edge.target_xref, 0))
            neighbors[edge.target_xref].append((edge.source_xref, 0))
    for siblings in children_by_family.values():
        ordered = sorted(siblings)
        for index, xref in enumerate(ordered):
            neighbors[xref].extend((other, 0) for other in ordered if other != xref)

    # Synchronous propagation makes the estimate independent of dictionary
    # order. Nodes without a dated connected relative remain unestimated.
    for _ in range(len(people)):
        additions: dict[str, int] = {}
        for xref in sorted(xref for xref in people if years.get(xref) is None):
            candidates = [years[other] - delta
                          for other, delta in neighbors.get(xref, ())
                          if years.get(other) is not None]
            if candidates:
                additions[xref] = int(round(median(candidates)))
        if not additions:
            break
        years.update(additions)
        estimated.update(additions)
    return {xref: (years.get(xref), xref in estimated) for xref in people}


def build_layout_input(
    document: GedcomDocument,
    calculation: CalculationResult,
    *,
    siblings: SiblingCalculationResult | None = None,
    side_lines: SideLineResult | None = None,
    mrca: MRCAResult | None = None,
    spouses: SpouseResult | None = None,
    options: LayoutOptions | None = None,
    name_line_memberships: dict[str, tuple[str, ...]] | None = None,
    male_line_memberships: dict[str, tuple[str, ...]] | None = None,
) -> LayoutInput:
    """Project completed results into immutable, display-only records.

    Genealogy results are never edited or expanded with people. GEDCOM may
    supply display-context parent-child links only between people already
    present from the selected results/options; it does not start traversals.
    """
    people = set(calculation.people)
    starts = set(calculation.start_results)
    generations: dict[str, set[tuple[str, int]]] = defaultdict(set)
    edge_sources: dict[tuple[str, str, str, str], set[str]] = defaultdict(set)

    for start_xref, start_result in calculation.start_results.items():
        # Preserve the direction of each path relative to its start person:
        # ancestors occupy negative generations, descendants positive ones.
        for direction, traversal in start_result.traversals.items():
            sign = -1 if direction == "ancestors" else 1
            for person_xref, depth in traversal.generations.items():
                people.add(person_xref)
                generations[person_xref].add((start_xref, sign * depth))
        for edge in start_result.edges:
            key = (edge.parent_xref, edge.child_xref, edge.family_xref, edge.parent_role)
            people.update((edge.parent_xref, edge.child_xref))
            edge_sources[key].add(f"calculation:{start_xref}")

    partner_keys: dict[tuple[str, str, str, str], set[str]] = defaultdict(set)
    sibling_additional_partners: set[str] = set()
    if siblings:
        people.update(siblings.people)
        for start_xref, result in siblings.start_results.items():
            sibling_additional_partners.update(result.additional_partner_xrefs)
            if result.source_traversal:
                for person_xref, depth in result.source_traversal.generations.items():
                    # Sibling calculation keeps a full ancestor traversal only
                    # as search context, even when no siblings were selected.
                    # It must never expand the visible layout graph. Use it
                    # solely to annotate people already admitted by a display
                    # result, matching the MRCA source-traversal handling below.
                    if person_xref in people:
                        generations[person_xref].add((start_xref, -depth))
            for person_xref, provenances in result.provenance.items():
                people.add(person_xref)
                for provenance in provenances:
                    generations[provenance.ancestor_xref].add(
                        (start_xref, provenance.ancestor_generation)
                    )
            for edge in result.parent_edges:
                key = (edge.parent_xref, edge.child_xref, edge.family_xref, edge.parent_role)
                people.update((edge.parent_xref, edge.child_xref))
                edge_sources[key].add(f"siblings:{start_xref}")
                if edge in result.year_child_edges:
                    edge_sources[key].add(f"children_year_rule:{start_xref}")
            for edge in result.partner_edges:
                key = (edge.person_xref, edge.partner_xref, edge.family_xref,
                       edge.relationship_type)
                people.update((edge.person_xref, edge.partner_xref))
                partner_keys[key].add(f"siblings:{start_xref}")
                if edge in result.descendant_partner_edges:
                    partner_keys[key].add(f"sibling_descendant_partner:{start_xref}")

    if side_lines:
        people.update(side_lines.people)
        if side_lines.start_connections:
            for edge in side_lines.edges:
                key = (edge.parent_xref, edge.child_xref, edge.family_xref, edge.parent_role)
                edge_sources[key].add("start_connections")
        for start_xref, edges in side_lines.per_start_edges.items():
            for edge in edges:
                key = (edge.parent_xref, edge.child_xref, edge.family_xref, edge.parent_role)
                people.update((edge.parent_xref, edge.child_xref))
                edge_sources[key].add(f"side_lines:{start_xref}")
        for provenance in side_lines.provenance:
            generations[provenance.branchpoint_xref].add(
                (provenance.start_xref, provenance.branchpoint_generation)
            )
        for start_xref, person_generations in side_lines.per_start_generations.items():
            for person_xref, generation in person_generations.items():
                if person_xref in people:
                    generations[person_xref].add((start_xref, generation))

    if mrca:
        people.update(mrca.people)
        for start_xref, traversal in mrca.source_traversals.items():
            for person_xref, depth in traversal.generations.items():
                # These full traversals are temporary search data. Only add
                # generation hints for nodes already included in the selected
                # MRCA corridors; otherwise the layout would display every
                # ancestor even when the chosen MRCA mode retains only one.
                if person_xref in people:
                    generations[person_xref].add((start_xref, -depth))
        for start_xref, edges in mrca.per_start_edges.items():
            for edge in edges:
                key = (edge.parent_xref, edge.child_xref, edge.family_xref, edge.parent_role)
                people.update((edge.parent_xref, edge.child_xref))
                if mrca.only_common_to_all:
                    # Keep pairwise MRCA routes in the diagram, but label the
                    # globally shared ancestor path for the red/bold style.
                    # In youngest mode this path may be older than the
                    # independently selected MRCA for one or more pairs.
                    edge_sources[key].add(f"mrca_filter:all:{start_xref}")
                    if edge in mrca.common_to_all_edges:
                        edge_sources[key].add(f"mrca_all_common:{start_xref}")
                else:
                    edge_sources[key].add(f"mrca:{start_xref}")

    additional_partners = sibling_additional_partners | (set(spouses.provenance) if spouses else set())
    if spouses:
        people.update(spouses.people)
        for start, depths in spouses.ancestor_generations.items():
            for person, depth in depths.items():
                generations[person].add((start, -depth))
        for edge in spouses.parent_edges:
            key = (edge.parent_xref, edge.child_xref, edge.family_xref, edge.parent_role)
            edge_sources[key].add("spouse_ancestor_context")
        for edge in spouses.partner_edges:
            key = (edge.person_xref, edge.partner_xref, edge.family_xref,
                   edge.relationship_type)
            people.update((edge.person_xref, edge.partner_xref))
            partner_keys[key].add("always_show_spouses")

    scoped_connection_people = set()
    connection_only_people = set()
    if side_lines and side_lines.start_connections:
        scoped_connection_people = side_lines.people | starts
        other_people = set(calculation.people) - starts
        for result in (siblings, mrca, spouses):
            if result is not None:
                other_people.update(result.people)
        connection_only_people = scoped_connection_people - other_people

    def outside_connection_result(first, second):
        pair = {first, second}
        return pair <= scoped_connection_people and bool(pair & connection_only_people)

    # Complete the visible family unit without expanding the calculated graph:
    # add a documented biological parent-child edge only when both endpoint
    # people are already present from a calculation or another display option.
    # This is especially useful for MRCA-only views, where one parent's edge
    # may not belong to the selected connecting ancestor corridor.
    for edge in biological_parent_edges(document):
        if edge.parent_xref not in people or edge.child_xref not in people:
            continue
        key = (edge.parent_xref, edge.child_xref, edge.family_xref, edge.parent_role)
        if key not in edge_sources:
            if outside_connection_result(edge.parent_xref, edge.child_xref):
                continue
            if (mrca and mrca.selected_connection
                    and {edge.parent_xref, edge.child_xref} <= mrca.people):
                # The adopted core is an explicit path selection. Do not silently
                # restore alternative ancestry edges between its existing boxes.
                continue
            edge_sources[key].add(f"display_context:{edge.family_xref}")

    # A documented partnership between two already-visible people is always
    # shown, whether or not a child is in the current result and whether the
    # GEDCOM labels the union as a marriage or another partnership. This is
    # drawing context only: it never adds people or genealogy edges.
    for family in document.families.values():
        first, second = family.husband_xref, family.wife_xref
        if not first or not second or first not in people or second not in people:
            continue
        relationship_type = ("marriage" if family.raw_record
                             and family.raw_record.first("MARR") else "partnership")
        first, second = sorted((first, second))
        key = (first, second, family.xref, relationship_type)
        if side_lines and family.xref in side_lines.bridge_families:
            partner_keys[key].add("start_connections")
        if key not in partner_keys and outside_connection_result(first, second):
            continue
        if (mrca and mrca.selected_connection and {first, second} <= mrca.people
                and not mrca.selected_connection.include_context_partners
                and not any(key[:3] == (first, second, family.xref) for key in partner_keys)
                and not any(
                    any(key[:3] == (first, child, family.xref) for key in edge_sources)
                    and any(key[:3] == (second, child, family.xref) for key in edge_sources)
                    for child in family.child_xrefs)):
            continue
        partner_keys[(first, second, family.xref, relationship_type)].add(
            f"family_context:{family.xref}"
        )

    edges: list[LayoutEdge] = []
    for (parent, child, family, role), provenance in sorted(edge_sources.items()):
        edge_id = f"parent:{family}:{parent}:{child}:{role}"
        edges.append(LayoutEdge(edge_id, parent, child,
                                "biological_parent_child", family, role,
                                tuple(sorted(provenance))))
    for (first, second, family, relationship_type), provenance in sorted(partner_keys.items()):
        edges.append(LayoutEdge(
            f"partner:{family}:{first}:{second}:{relationship_type}",
            first, second,
            "marriage" if relationship_type == "marriage" else "partnership",
            family, "", tuple(sorted(provenance)),
        ))
    year_hints = _estimated_layout_years(document, people, edges)
    mrca_people = ({connection.ancestor_xref for pair in mrca.pairs.values()
                    for connection in pair.connections} | mrca.common_to_all_ancestor_xrefs
                   if mrca is not None else set())
    nodes = tuple(sorted(
        LayoutNode(xref=xref, label=_label(document, xref),
                   additional_partner=xref in additional_partners,
                   is_start=xref in starts,
                   is_mrca=xref in mrca_people,
                   generations=tuple(sorted(generations.get(xref, ()))),
                   name_line_ids=tuple(sorted((name_line_memberships or {}).get(xref, ()))),
                   male_line_ids=tuple(sorted((male_line_memberships or {}).get(xref, ()))),
                   layout_year=year_hints[xref][0],
                   layout_year_estimated=year_hints[xref][1],
                   sex=(document.people[xref].sex or "U").upper())
        for xref in people
    ))
    return LayoutInput(nodes, tuple(sorted(edges)), options or LayoutOptions())

