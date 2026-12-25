"""Two routes into the same Easy and Complex help chapters."""
import html
import re


# Each entry names one chapter, or the corresponding chapters in both variants.
TASKS = (
    ('start pipeline', 'GEDCOM öffnen und ein Netzwerk berechnen', 'Open a GEDCOM and calculate a network'),
    ('notes-search', 'Namen, Notizen und Orte suchen · OR und %', 'Search names, notes and places · OR and %'),
    ('groups', 'Verwandte als Gruppe suchen und übernehmen', 'Find groups of relatives and adopt them'),
    ('rules start', 'Vorfahren und Nachfahren begrenzen', 'Limit ancestors and descendants'),
    ('siblings sibling', 'Geschwister und ihre Nachfahren ergänzen', 'Include siblings and their descendants'),
    ('partners spouse', 'Ehepartner im Netzwerk einblenden', 'Include spouses in the network'),
    ('mrca', 'Gemeinsame Vorfahren im Netzwerk finden', 'Find common ancestors in the network'),
    ('limit mrca', 'MRCA-Auswahl und maximales Gen.-Limit einstellen', 'Set MRCA selection and the maximum generation limit'),
    ('global mrca', 'MRCA aller Startpersonen und Hervorhebung', 'MRCA of all starting people and highlighting'),
    ('kinship', 'Verwandtschaftsgrade und Verbindungswege vergleichen', 'Compare degrees and relationship paths'),
    ('relatives', 'Nach Grad und Generation suchen · Partner und DNA anzeigen', 'Search by degree and generation · show partners and DNA'),
    ('implex', 'Mehrfachvorfahren und Ahnenpositionen zählen', 'Count repeated ancestors and pedigree positions'),
    ('related-partners', 'Biologisch verwandte Partnerpaare finden', 'Find biologically related couples'),
    ('marriage-loops', 'Verbindungen verwandter Partner als Kreis zeichnen', 'Draw paths between related partners as a loop'),
    ('coefficient', 'Inzuchtkoeffizient F berechnen und anzeigen', 'Calculate and display the inbreeding coefficient F'),
    ('copy-results', 'Ergebnisse kopieren · Excel und LibreOffice Calc', 'Copy results · Excel and LibreOffice Calc'),
    ('view render', 'Grafik gestalten und als SVG oder PDF exportieren', 'Style a diagram and export SVG or PDF'),
    ('layout-progress', 'Layoutfortschritt sehen, abbrechen und Zeitlimit setzen', 'Track layout progress, cancel and set a time limit'),
    ('large-search', 'Viele Startpersonen vergleichen und die Ansicht vergrößern', 'Compare many starting people and enlarge the view'),
    ('large-pdf', 'Sehr große Grafiken auf einer PDF-Seite ausgeben', 'Export large diagrams on a single PDF page'),
    ('project storage', 'Projekte und Sicherungen verwalten', 'Manage projects and backups'),
    ('debug', 'Layoutfehler mit dem Protokoll untersuchen', 'Investigate layout errors with diagnostics'),
)

SCREENS = (
    ('persons selection', 'Personensuche → Einzelpersonen', 'Person search → Individuals'),
    ('groups', 'Personensuche → Gruppensuche', 'Person search → Group search'),
    ('rules start', 'Startpersonen · Regeln der markierten Startperson', 'Starting people · Rules for the highlighted starting person'),
    ('siblings sibling', 'Geschwister von Vorfahren', "Ancestors’ siblings"),
    ('partners spouse', 'Ehepartner von Vorfahren', "Ancestors’ partners"),
    ('mrca', 'Gemeinsame Vorfahren (MRCA)', 'Common ancestors (MRCA)'),
    ('analysis', 'Markierte Startperson – Beziehungen', 'Highlighted starting person – Relationships'),
    ('kinship', '↳ Beziehungen', '↳ Relationships'),
    ('relatives', '↳ Verwandtensuche', '↳ Relative search'),
    ('implex', '↳ Ahnenimplex', '↳ Pedigree collapse'),
    ('related-partners', '↳ Verwandtenpartnerschaften', '↳ Related partnerships'),
    ('marriage-loops', '↳ Heiratskreise', '↳ Marriage loops'),
    ('view render', 'Grafik · Layoutvorschau / Export', 'Graphics · Layout preview / Export'),
    ('layout-progress', 'Layout-Fortschrittsfenster', 'Layout progress window'),
    ('project storage', 'Datei · Projekte', 'File · Projects'),
    ('legal', 'Hilfe · Lizenz und Kontakt', 'Help · License and contact'),
)


def index_help(content, *, english=False):
    targets = set(re.findall(r'(?:id|name)="([\w-]+)"', content))

    def links(entries):
        parts = []
        for choices, german, translated in entries:
            target = next((name for name in choices.split() if name in targets), None)
            if target:
                parts.append(f'<li><a href="#{target}">{html.escape(translated if english else german)}</a></li>')
        return '<ul>' + ''.join(parts) + '</ul>'

    heading, task, screen, back = (
        ('Index', 'By task', 'By tab or panel', 'Back to index') if english else
        ('Index', 'Nach Aufgabe', 'Nach Reiter oder Rahmen', 'Zum Index')
    )
    navigation = (f'<h2 id="index">{heading}</h2><p><a href="#by-task">{task}</a> · '
                  f'<a href="#by-screen">{screen}</a></p>'
                  f'<h3 id="by-task">{task}</h3>{links(TASKS)}'
                  f'<h3 id="by-screen">{screen}</h3>{links(SCREENS)}')
    old_index = r'<p><a href="#(?:start|pipeline)">.*?</p>'
    content = re.sub(r'(</h2>)', rf'\1<p><a href="#index">{back}</a></p>', content)
    return re.sub(old_index, lambda _: navigation, content, count=1, flags=re.DOTALL)
