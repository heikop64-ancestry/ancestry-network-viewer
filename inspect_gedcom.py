from pathlib import Path
import argparse
from gedcom import import_gedcom

p = argparse.ArgumentParser(description="GEDCOM-Datei einlesen und Importübersicht ausgeben")
p.add_argument("gedcom", type=Path)
a = p.parse_args()
d = import_gedcom(a.gedcom)
print(f"GEDCOM-Version: {d.version or 'unbekannt'}")
print(f"Zeichensatz: {d.charset or 'unbekannt'}")
print(f"Personen: {len(d.people)}")
print(f"Familien: {len(d.families)}")
print(f"Multimedia-Objekte: {len(d.media)}")
print(f"Notizen: {len(d.notes)}")
print(f"Diagnosen: {len(d.diagnostics)}")
for msg in d.diagnostics[:30]:
    print("WARNUNG:", msg)
if len(d.diagnostics) > 30:
    print(f"... weitere {len(d.diagnostics)-30} Warnungen")
