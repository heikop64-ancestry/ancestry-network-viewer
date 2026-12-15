"""Complete current analysis lists, computed off the UI thread for clipboard export."""
from i18n import tr
from .ancestry_analysis import analyze_circles
from .analysis_graph import analysis_person_label
from .kinship import _term


def analysis_text(doc,start,limit,kind,summary):
    label=lambda pid:analysis_person_label(doc,pid)
    titles={'implex':'Ahnenimplex','partners':'Verwandtenpartnerschaften','circles':'Heiratskreise'}
    lines=[tr(titles[kind]),label(start),tr('Vorfahrentiefe:')+' '+(tr('Alle') if limit is None else str(-limit)),'']
    if kind=='implex':
        lines.append('\t'.join(map(tr,('Vorfahr / Lebensdaten','Ahnenpositionen','Generation(en)'))))
        for person in summary.repeated:
            lines.append('\t'.join((label(person.person),str(person.total),', '.join(f'−{d}: {n}' for d,n in person.positions))))
        lines.extend(('',tr('Generationen'),'\t'.join(map(tr,('Generation','Möglich','Bekannt','Verschiedene Personen','Wiederholungen','Unbekannte Positionen')))))
        for row in summary.generations:
            lines.append('\t'.join(map(str,(-row.depth,row.possible,row.known,row.unique,row.known-row.unique,max(0,row.possible-row.known)))))
    else:
        for number,pair in enumerate(summary.partnerships,1):
            lines.extend((f'{number}. {label(pair.first)} ↔ {label(pair.second)}',
                _term(*pair.distances,doc.people[pair.second].sex),', '.join(pair.families)))
            if kind=='circles':
                circles=analyze_circles(doc,start,limit,(pair.first,pair.second))
                for index,circle in enumerate(circles,1):
                    lines.extend((f'  {index}. '+' / '.join(label(p) for p in circle.ancestors),
                        '  '+_term(len(circle.paths[0])-1,len(circle.paths[1])-1,doc.people[pair.second].sex)))
                    for path in circle.paths:
                        lines.extend('    '+label(p) for p in path)
                if not circles:lines.append(tr('Keine weitere eigenständige Verbindung im untersuchten Ahnenbereich.'))
            lines.append('')
    return '\n'.join(lines).strip()
