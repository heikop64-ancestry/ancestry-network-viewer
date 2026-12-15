"""Build a focused layout from verified biological paths, never context expansion."""
from dataclasses import replace
from i18n import tr

from .layout_adapter import _year, _birth_year_for_layout
from .layout_model import LayoutNode, LayoutEdge, LayoutInput
from .relationships import biological_parent_edges


def analysis_person_label(doc, pid):
    person = doc.people[pid]
    name = person.name.replace('/', '').strip() or pid
    birth, death = _year(person.birth_date), _year(person.death_date)
    birth_label = f'* {birth}' if birth else ''
    if not birth:
        baptism = _birth_year_for_layout(doc, pid)
        birth_label = f'~ {baptism}' if baptism is not None else ''
    dates = ', '.join(filter(None, (birth_label, f'† {death}' if death else '')))
    return name + (f' ({dates})' if dates else '')


def build_analysis_layout(doc, paths, options, start, *, pair=(), ancestors=(),
                          context_partners=True):
    paths = [tuple(path) for path in paths]
    if len(ancestors) == 2:
        paths.extend(path[:-1] + (ancestors[1],) for path in tuple(paths)
                     if path[-1] == ancestors[0])
    people = {pid for path in paths for pid in path}
    links = {(parent, child) for path in paths for child, parent in zip(path, path[1:])}
    biological = biological_parent_edges(doc)
    edge_by_link = {}
    for edge in biological:
        edge_by_link.setdefault((edge.parent_xref, edge.child_xref), edge)
    edges = []
    for parent, child in sorted(links):
        original = edge_by_link[parent, child]
        edges.append(LayoutEdge(f'analysis:parent:{original.family_xref}:{parent}:{child}',
            parent, child, 'biological_parent_child', original.family_xref,
            original.parent_role, ('ancestry_analysis',)))
    for family in doc.families.values():
        first, second = family.husband_xref, family.wife_xref
        if first and second and first != second and {first, second} <= people:
            if not context_partners and not any(
                    (first, child) in links and (second, child) in links
                    for child in family.child_xrefs):
                continue
            kind = 'marriage' if family.marriage_date or family.marriage_place or any(
                node.tag == 'MARR' for node in (family.raw_record.children if family.raw_record else ())) else 'partnership'
            edges.append(LayoutEdge(f'analysis:partner:{family.xref}', first, second,
                                    kind, family.xref, provenance=('ancestry_analysis',)))
    nodes = tuple(LayoutNode(pid, analysis_person_label(doc, pid).replace(' (*', '\n(*'),
        is_start=pid == start, is_mrca=pid in ancestors, sex=doc.people[pid].sex,
        layout_year=_birth_year_for_layout(doc, pid)) for pid in sorted(people))
    return LayoutInput(nodes, tuple(edges), replace(options, highlight_mrca_connections=False,
                                                   debug_info=False))


def build_connection_layout(doc, connection, options, visible_starts=None):
    """Draw stored connection paths exactly, without another ancestor search."""
    visible = tuple(connection.starts if visible_starts is None else visible_starts)
    if not visible or any(pid not in connection.starts for pid in visible):
        raise ValueError(tr('Ungültige Auswahl eines Verbindungszweigs.'))
    paths = tuple(connection.paths[connection.starts.index(pid)] for pid in visible)
    layout = build_analysis_layout(doc, paths, options, visible[0],
        ancestors=connection.ancestors, context_partners=False)
    return replace(layout, nodes=tuple(replace(node, is_start=node.xref in visible)
                                      for node in layout.nodes))
