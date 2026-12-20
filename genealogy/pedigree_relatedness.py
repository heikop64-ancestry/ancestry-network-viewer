"""Expected autosomal additive relationship from documented parentage."""
from collections import defaultdict
from dataclasses import dataclass
from graphlib import TopologicalSorter

from .relationships import biological_parent_edges


@dataclass(frozen=True)
class PedigreeRelatedness:
    coefficient: float
    partial: bool = False


def pedigree_relatedness(document, start, targets):
    """Return twice the kinship coefficient between start and each target.

    Unknown parents are treated as distinct unrelated founders. Ambiguous
    parent slots are left out and the affected estimates flagged as partial.
    """
    targets = tuple(dict.fromkeys(targets))
    if not targets:
        return {}
    parent_roles = defaultdict(lambda: defaultdict(set))
    for edge in biological_parent_edges(document):
        parent_roles[edge.child_xref][edge.parent_role].add(edge.parent_xref)

    ancestry = {}
    ambiguous = set()
    pending = [start, *targets]
    while pending:
        person = pending.pop()
        if person in ancestry:
            continue
        roles = parent_roles.get(person, {})
        known_slots = [next(iter(ids)) for ids in roles.values() if len(ids) == 1]
        unique_slots = set(known_slots)
        shared_slot = len(known_slots) != len(unique_slots)
        if len(known_slots) != len(roles) or shared_slot:
            ambiguous.add(person)
        # A person recorded as both parents cannot fill either slot reliably.
        parents = () if shared_slot else tuple(sorted(unique_slots))
        ancestry[person] = parents
        pending.extend(parents)

    position = {}
    parent_indices = []
    for person in TopologicalSorter(ancestry).static_order():
        parents = ancestry[person]
        if any(parent in ambiguous for parent in parents):
            ambiguous.add(person)
        position[person] = len(parent_indices)
        parent_indices.append(tuple(sorted((position[parent] for parent in parents), reverse=True)))

    coefficients = {}

    def coefficient(first, second):
        requested = (max(first, second), min(first, second))
        if requested in coefficients:
            return coefficients[requested]
        stack = [requested]
        while stack:
            i, j = key = stack[-1]
            parents = parent_indices[i]
            if i == j:
                # The diagonal is 1 + F, where F is the parents' kinship.
                base, terms = 1.0, (parents,) if len(parents) == 2 else ()
            else:
                # The later person's parents alone determine this entry.
                base = 0.0
                terms = tuple((max(parent, j), min(parent, j)) for parent in parents)
            missing = next((term for term in terms if term not in coefficients), None)
            if missing is not None:
                stack.append(missing)
            else:
                coefficients[key] = base + 0.5 * sum(coefficients[term] for term in terms)
                stack.pop()
        return coefficients[requested]

    return {
        target: PedigreeRelatedness(coefficient(position[start], position[target]),
                                    start in ambiguous or target in ambiguous)
        for target in targets
    }
