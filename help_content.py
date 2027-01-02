"""Offline help for the application's current calculation and display controls."""

from help_index import index_help

STYLE = """
<style>
body { font-family: sans-serif; font-size: 11pt; }
h1 { font-size: 20pt; } h2 { font-size: 15pt; margin-top: 20px; }
h3 { font-size: 12pt; } p, li { margin-bottom: 8px; }
table { border-collapse: collapse; } td, th { padding: 6px; border: 1px solid #999; }
</style>
"""

EASY = STYLE + """
<h1>Easy – Ahnen-Netz-Betrachter</h1>
<p>Das Programm wählt Personen aus deiner GEDCOM-Datei nach deinen Regeln aus und
zeichnet ihre Familienverbindungen. Mehrere Regeln können gleichzeitig Personen beitragen.</p>
<p><a href="#start">Start</a> · <a href="#persons">Personen</a> ·
<a href="#rules">Startregeln</a> · <a href="#siblings">Geschwister</a> ·
<a href="#mrca">MRCA</a> · <a href="#partners">Ehepartner</a> ·
<a href="#view">Darstellung</a> · <a href="#project">Projekte</a></p>

<h2 id="start">1. Ein einfacher Einstieg</h2>
<ol>
<li>Öffne unter <b>Datei</b> eine GEDCOM-Datei oder ein gespeichertes Projekt.</li>
<li>Suche links nach einer Person und klicke <b>Ausgewählte Person hinzufügen →</b>.
Wiederhole das für weitere Startpersonen.</li>
<li>Oben rechts stehen die <b>Startpersonen</b> links und die <b>Regeln der markierten
Startperson</b> direkt daneben. Die Tabelle zeigt Name, Geburtsjahr und GEDCOM-ID.
Klicke auf eine Zeile, um die Vorfahren und Nachfahren dieser Startperson einzustellen.</li>
<li>Klicke unter diesen beiden Bereichen auf <b>Ahnen-Netzwerk Berechnen</b>.</li>
<li>Kontrolliere die Personenübersicht und öffne dort die Layoutvorschau.</li>
</ol>
<p>Zum Ausprobieren einer reinen Verwandtschaftsverbindung nimm zwei Personen,
stelle bei beiden Vorfahren und Nachfahren auf <b>Keine</b> und aktiviere MRCA mit
<b>Nur jüngsten MRCA</b>. Schalte zusätzliche Geschwister- und Ehepartnerregeln bei Bedarf aus.</p>

<p>Unter <b>Hilfe → Sprache / Language</b> wechselst du zwischen Deutsch und Englisch. Die Sprache wird auf diesem Rechner gespeichert. GEDCOM-Inhalte wie Namen und Notizen bleiben unverändert.</p>
<h2 id="persons">2. Suchen und Personeninformationen</h2>
<p>Ziehe die waagerechte Trennlinie zwischen <b>Personensuche</b> und
<b>Markierte Startperson – Beziehungen</b> nach oben oder unten, um ihre Höhen
anzupassen. In einem kleinen Bereich kannst du den Inhalt scrollen.</p>
<p>Der Knopf oben rechts in <b>Personensuche</b> klappt den gesamten Suchbereich
mit Suchfeldern, Trefferliste und Personenbuttons ein. Die Titelleiste bleibt zum
Wiederaufklappen sichtbar. Filter, Tabellenauswahl und Spaltenbreiten bleiben erhalten;
der freie Platz steht der Beziehungsansicht zur Verfügung.</p>
<p>Daneben vergrößert der zweite Knopf die Personensuche einschließlich Trefferliste
auf die ganze Höhe des linken Bereichs. Erneutes Klicken stellt die vorherige
Aufteilung wieder her. Filter, Auswahl und Spaltenbreiten bleiben erhalten.</p>
<p>Unter dem GEDCOM-Dateinamen stehen die Importinformationen in einer Zeile,
einschließlich GEDCOM-Version und aktueller Anzahl ausgewählter Startpersonen.</p>
<p>Vorname, Nachname, Geburtsjahr und GEDCOM-ID lassen sich gemeinsam suchen.
Alle ausgefüllten Suchfelder müssen passen. Ein Jahresanfang wie <b>19</b>
findet eindeutige Geburtsjahre von 1900 bis 1999. <b>Nur Personen mit Notiz</b>
schränkt die Treffer zusätzlich ein. <b>Suchfelder zurücksetzen</b> hebt diese Filter auf.</p>
<p>Die Spalte <b>Notizen</b> zeigt vorhandene Texte. Ziehe zwischen zwei Spaltenköpfen,
um ihre Breite zu ändern. Ein Doppelklick auf eine Person öffnet ihre Details.</p>
<p>In den Personendetails übernimmt <b>Zu Startpersonen hinzufügen</b> die Person
in die Startpersonenliste. Das funktioniert auch aus einer Grafik heraus. Bereits
ausgewählte Personen werden nicht doppelt hinzugefügt. Anschließend bei Bedarf
<b>Ahnen-Netzwerk Berechnen</b> drücken; die geöffnete Grafik bleibt zunächst erhalten.</p>
<h3 id="kinship">Beziehungen</h3>
<p>Die Box <b>Markierte Startperson – Beziehungen</b> zeigt Informationen zur rechts angeklickten
Startperson und ihre nächste Beziehung zu den anderen Startpersonen.
<b>Verbindung anzeigen</b> zeigt den Weg über die jüngsten gemeinsamen Vorfahren.
Jede Person hat eine eigene Zeile. Gemeinsame Eltern werden als Paar zusammengefasst,
Sternchen grenzen den Vorfahrenblock ab und schwarze Linien trennen die Personenpaare.</p>
<p><b>Vorherige</b> und <b>Nächste</b> wechseln direkt zwischen unterschiedlichen
Verbindungen. Die Anzeige nennt beispielsweise <b>MRCA−3A</b> und <b>MRCA−3B</b>:
A und B sind unterschiedliche Wege derselben Ebene. Dasselbe Vorfahrenpaar kann über
mehrere Familienzweige erreichbar sein; diese Wege bleiben einzeln auswählbar. Bei gleichen
unteren Zweigen werden beide gemeinsamen Eltern als eine Verbindung zusammengefasst.
Ein Zähler wie Verbindung 4 von 13 zeigt die Position.</p>
<p><b>Verbindung anzeigen</b> startet mit der Übersicht auf Position 0.
Klicke auf einen Grad, um direkt zu dieser Verbindung zu springen. <b>Nächste</b>
öffnet von dort Verbindung 1. Mit <b>Übersicht</b> gelangst du jederzeit zurück.</p>
<p>Standardmäßig bleibt <b>Vollständige Verbindungsmatrix</b> ausgeschaltet:
Pro Vorfahrengruppe erscheint der kürzeste gültige Weg. <b>Max. Grad-Tiefe</b>
steht auf Alle, <b>Max. Pfade pro Grad</b> auf 3. Die Grad-Tiefe begrenzt den
zugrunde liegenden Cousin-Grad und ist keine Generationsgrenze. So werden zuerst unterschiedliche
Vorfahrengruppen statt vieler Varianten desselben Paars angeboten. Beide Grenzen
lassen sich ändern; Alle hebt die jeweilige Grenze auf. Mit vollständiger Matrix
erscheinen sämtliche gültigen Varianten und die beiden Grenzen sind ausgegraut.</p>
<p>Bei <b>MRCA aller Startpersonen</b> begrenzt zusätzlich <b>Max. Verbindungen pro MRCA-Tiefe</b>
die Liste je Ebene, beispielsweise MRCA−3. Standard ist 10; wählbar sind 1, 2, 3, 5, 10,
20, 50, 100 und Alle. Diese Grenze gilt auch bei vollständiger Matrix. Zuerst werden
unterschiedliche Vorfahrengruppen angeboten, dann weitere Varianten. Alle hebt die Grenze auf.
Das Feld ist ausgegraut, wenn Verbindung anzeigen oder MRCA aller Startpersonen ausgeschaltet ist.</p>
<p>Unter jeder aufgelisteten Verbindung öffnet <b>Grafik dieser Verbindung anzeigen</b>
genau diesen Weg als Grafik im selben Frame. Bei MRCA aller Startpersonen zeichnet der
Link die gerade sichtbaren Startpersonen-Zweige; ein Klick auf <b>Weg zur Startperson …</b>
zeigt nur diesen Einzelzweig bis zu den gemeinsamen Vorfahren. Die Grafik wird erst auf
Klick berechnet. <b>Zurück zur Liste</b> erhält die Liste, <b>Große Ansicht</b> bietet Zoom
sowie SVG- und PDF-Export. Ein Klick auf eine Personenbox öffnet deren Details.</p>
<p>Bei jedem Eintrag steht außerdem die <b>Pfadtiefe</b> mit den passenden Einstellungen
für rechts. Sie zählt Elternschritte ab den Startpersonen; bei unterschiedlichen Abständen
gilt der längste der ausgewählten Wege. Beispiel: −3 und −5 ergeben <b>maximales Gen.-Limit −5</b>.
Mit <b>Auswahlmodus Alle gemeinsamen Vorfahren</b> erhältst du alle zulässigen Verbindungen
bis zu dieser Tiefe. Dafür ist keine Übernahme nötig; der Hinweis ändert keine Einstellung.
Die Listenbezeichnung MRCA−1B ist dagegen relativ zum jüngsten MRCA und kann eine andere Zahl haben.</p>
<p>Du möchtest genau diese Verbindung im normalen Netzwerk weiterbearbeiten?
Wähle unter Vorfahren/Verbindungswege <b>Übernahme aus aktueller Beziehung</b> und danach
<b>Ahnen-Netzwerk berechnen</b>. Die gewählten Vorfahren und Personenwege werden festgehalten.
Die Startpersonenauswahl wird auf diese Verbindung ausgerichtet; andere Vorfahren-, Nachfahren-,
Geschwister- und Partnererweiterungen werden zunächst ausgeschaltet. Danach kannst du beispielsweise
Ehepartner ergänzen. Weiterblättern in der Liste ändert die Übernahme nicht.
Bei mehreren sichtbaren Einträgen öffne zuerst die Grafik des gewünschten Eintrags.
Bei MRCA aller Startpersonen werden alle Zweige übernommen, auch wenn der Vergleichsfilter
gerade nur zwei davon zeigt. <b>Übernahme aufheben</b> stellt die vorherige Auswahl und Regeln
wieder her. Die Übernahme wird im Projekt gespeichert; die GEDCOM-Datei bleibt unverändert.</p>
<p><b>Alle Verbindungen dieser Ebene anzeigen</b> stellt die Wege derselben Ebene
zusammen dar. Die Knöpfe wechseln dann zwischen Ebenen mit neuen Verbindungen;
der Zähler nennt Ebene 2 von 7. Leere und bereits bekannte Ebenen werden übersprungen.
Ohne Verbindung anzeigen sind die zusätzlichen Bedienelemente ausgegraut.</p>
<p>Der <u>Verwandtschaftsgrad</u> ist immer unterstrichen. Bei älteren Verbindungen
zeigt Aktuelle Verbindung den Grad über den gerade angezeigten Vorfahrenweg.
Der Grad über den jüngsten MRCA bleibt als graue Vergleichsangabe darüber erhalten.
Gleichwertige Vorfahren können unterschiedliche Grade ergeben; jeder Weg wird einzeln bewertet.</p>
<p>In der deutschen Ansicht stehen generationenversetzte Seitenverwandte als
<b>Onkel/Tante</b> oder <b>Neffe/Nichte</b> mit passendem Grad. Der Cousin eines Elternteils
ist zum Beispiel ein Onkel 2. Grades; das Kind eines Cousins ist ein Neffe oder eine Nichte
2. Grades. Zwei Generationen Versatz ergeben Großonkel/Großneffe, weitere entsprechend
Urgroß-Bezeichnungen. Cousin/Cousine bleibt für dieselbe Generation. In der englischen
Ansicht bleibt zum Beispiel die Bezeichnung 1st cousin once removed bestehen.</p>
<p>Treffen beide Wege bereits bei einer jüngeren Person zusammen, endet die Anzeige dort.
Gemeinsame Elternwege darüber werden abgeschnitten und erhöhen den Grad nicht.
Solche Fortsetzungen erzeugen keinen zusätzlichen Navigationsschritt.
Ein gemeinsames Elternpaar bleibt zusammen; identische Verbindungen erscheinen nur einmal.</p>
<p>Auf älteren Ebenen erscheinen nur Verbindungen, die nicht schon auf einer jüngeren
Ebene vorkamen. Das gilt auch bei gemeinsamer Ebenenansicht. Die Navigation führt
direkt zur nächsten neuen Verbindung und endet, sobald keine weitere vorhanden ist.</p>
<p><b>Ehepartner anzeigen</b> zeigt die eingetragenen Partner der Vergleichspersonen und der
Personen auf den Verbindungswegen. <b>DNA-Gleichheit anzeigen</b> ergänzt die geschätzte
DNA-Verwandtschaft zur markierten Startperson. Sind beide Optionen aktiv, erscheint auch
die DNA-Gleichheit des Paares. Das gilt für die Text- und die Listenansicht.</p>
<p>Die Bedienelemente stehen platzsparend in zwei Spalten. <b>Vergleichsperson</b>
zeigt entweder alle anderen Startpersonen oder nur die gewählte Verbindung.
Ohne Verbindung anzeigen bleibt die kompakte Übersicht aller Verwandtschaftsgrade erhalten.</p>
<p><b>MRCA aller Startpersonen</b> sucht gemeinsame Vorfahren der gesamten Auswahl.
Die Vergleichsperson bleibt auswählbar und verkürzt nur die Liste: Ein Name zeigt
die Wege der markierten und der gewählten Person, Alle zeigt alle Startpersonen.
Der gemeinsame Vorfahrenblock wird einmal dargestellt. Dünne schwarze Linien trennen
die einzelnen Startpersonenwege. Gibt es keinen gemeinsamen
Vorfahren, erscheint ein Hinweis. Diese Ansicht ändert keine Netzwerkregeln.</p>
<p>Nach der Suche nennt die Ansicht <b>Vorfahrengruppen</b> und <b>Verbindungswege</b>
getrennt: Ein Elternpaar kann über mehrere verschiedene Personenfolgen verbinden.
Ältere Fortsetzungen derselben gemeinsamen Ahnenlinie werden nicht nochmals gezählt.
Die Wege belegen keine Heirat zwischen den verglichenen Personen.</p>
<p>Größere Verbindungssuchen laufen im Hintergrund. <b>Abbrechen</b> beendet sie mit
einem Klick; <b>Erneut suchen</b> startet sie neu. Ein Abbruch bedeutet nicht, dass keine
Verbindung existiert. Bereits abgeschlossene Ergebnisse bleiben erhalten. Die Suche
ändert weder die Netzwerkregeln noch die Auswahl für die Grafik.</p>
<p>Fehlt das Geburtsjahr, kann ein bekanntes Taufjahr erscheinen. Ziehbare Trennlinien
vergrößern die Informationsbereiche in Breite und Höhe.</p>

<h2 id="rules">3. Regeln der markierten Startperson</h2>
<p>Neue Startpersonen beginnen mit <b>Vorfahren: Keine</b> und <b>Nachfahren: Keine</b>.
Damit werden nicht automatisch große Ahnen- oder Nachfahrenbäume ergänzt. Die MRCA-Suche
ermittelt ihre Verbindungen trotzdem unabhängig davon.</p>
<p><b>Für alle Startpersonen übernehmen</b> überträgt Vorfahren, Nachfahren und beide
Tiefengrenzen auf alle Startpersonen.
<b>Alle auf Standard zurücksetzen</b> setzt bei allen Vorfahren und Nachfahren auf
<b>Keine</b> und beide Tiefengrenzen auf <b>Alle</b>. Sie sind dann ausgegraut.
MRCA und andere Zusatzregeln bleiben unverändert. Die Berechnung startet erst auf Klick.</p>
<p>Diese Einstellungen gelten jeweils für die angeklickte Startperson.
<b>Alle</b> nimmt sämtliche erreichbaren biologischen Vorfahren oder Nachfahren auf,
<b>Keine</b> die jeweilige Richtung aus.</p>
<p><b>Mutter / Tochter (X)</b> beginnt bei den Vorfahren mit der Mutter, bei den Nachfahren
mit den Töchtern. Anschließend wird die jeweilige Verzweigung vollständig weiterverfolgt.
<b>Vater / Sohn (Y)</b> beginnt entsprechend mit dem Vater beziehungsweise den Söhnen.</p>
<p><b>Vorfahrentiefe</b> begrenzt die normale Vorfahrenauswahl.
−1 umfasst die Eltern, −2 auch die Großeltern, bis −15. <b>Alle</b> hebt diese Grenze auf.
Bei Vorfahren = Keine ist das Feld ausgegraut.</p>
<p><b>Nachfahrentiefe</b> begrenzt die Nachfahren analog. +1 zeigt Kinder, +2 auch Enkel,
bis +15. Standard ist <b>Alle</b>. Bei Nachfahren = Keine ist das Feld ausgegraut.</p>

<h2 id="siblings">4. Geschwister</h2>
<p>Damit ergänzst du zum Beispiel Onkel, Tanten oder Geschwister der Großeltern.</p>
<p><b>Geschwister nie anzeigen</b> unter den Regeln der markierten Startperson überspringt
die Geschwisterregeln für diese eine Startperson.</p>
<ul>
<li><b>Eigene Geschwister einbeziehen</b> ergänzt die biologischen Geschwister der Startpersonen.</li>
<li><b>Nur für Personen mit aktivierten Vorfahren</b> bindet die Suche an die Vorfahrenauswahl
der jeweiligen Startperson. Bei Vorfahren = Keine liefert sie keine Geschwister von Vorfahren.</li>
<li><b>Gen.-limit</b> (0 bis −10 oder Alle) steuert, für welche Generationen Geschwister gesucht werden.</li>
<li>Bei <b>0</b> gilt <b>Nach Grenze</b> nur für eigene Geschwister. Wähle dort
<b>Mit biologischen Nachfahren</b>, um auch ihre Nachfahren zu sehen. <b>Vor Grenze</b> ist ausgegraut.</li>
<li><b>Vor Grenze</b> bedeutet zeitlich älter. Bei −3 sind das Generation −4 und weiter zurück.</li>
<li><b>Nach Grenze</b> umfasst bei −3 die Generationen −1 bis einschließlich −3.</li>
<li>Bei <b>Alle</b> gilt Nach Grenze für sämtliche Vorfahrengenerationen; Vor Grenze ist deaktiviert.</li>
</ul>
<p>Die Filter wählen keine, alle oder nur Geschwister mit Partnern, biologischen Kindern
oder biologischen Nachfahren. Beim letzten Modus werden auch die weiteren
biologischen Nachfahrengenerationen ergänzt.</p>
<p>Gemeinsame Eltern werden aufgenommen, damit Geschwister im Baum verbunden sind.
Auch die unmittelbare Familie eines aufgenommenen Geschwisters kann hinzukommen. Bei <b>Mit biologischen Kindern</b> wird die gesamte biologische Nachfahrenlinie verfolgt; Personen werden nur aufgenommen, wenn sie selbst biologische Kinder haben. Die Kinder-Jahresregel kann auch kinderlose Kinder aufnehmen. <b>Partner der Geschwisternachfahren</b> ergänzt dokumentierte Partner bereits ausgewählter biologischer Nachfahren von Geschwistern. Das gilt auch für Nachfahren eigener Geschwister. Die Option ist standardmäßig ausgeschaltet und erweitert keine weiteren Familienzweige dieser Partner.</p>
<p><b>Kinder immer darstellen ab</b> ergänzt biologische Kinder aller bereits dargestellten Personen, auch direkter Vorfahren und zusätzlicher Partner, wenn das Geburtsjahr des Elternteils mindestens der gewählten Jahresgrenze entspricht. Die Regel gilt auch für neu ergänzte Kinder als Eltern und eigene Geschwister. Fehlende Geburtsjahre werden aus dem letzten bekannten Geburtsjahr in der biologischen Familienlinie mit 30 Jahren je Generation geschätzt. Ohne bekannten Anhaltspunkt erfolgt keine Erweiterung. Nie (Standard) deaktiviert die Regel.</p>
<p>Für <b>eigene Geschwister</b> bestimmt die <b>Nachfahrenregel der jeweiligen Startperson</b>,
welche Nachfahren ergänzt werden: Keine nimmt keine Kinder auf, Alle sämtliche biologischen
Nachfahren. X beginnt bei den Töchtern des Geschwisters, Y bei dessen Söhnen; danach werden
deren weitere biologische Nachfahren unabhängig vom Geschlecht verfolgt.
<b>Partner eigener Geschwister anzeigen</b> ergänzt ihre dokumentierten Partner.
Das Häkchen ist standardmäßig aus und nur bei <b>Eigene Geschwister einbeziehen</b> verfügbar.
Die Einstellungen der verschiedenen Startpersonen
werden weiterhin addiert; andere Regeln können dieselbe Person ebenfalls aufnehmen.</p>

<h2 id="mrca">5. Vorfahren/Verbindungswege</h2>
<p>MRCA steht für die nächsten gemeinsamen Vorfahren. Aktiviere
<b>MRCA-Verbindungen einbeziehen</b>, um die Startpersonen paarweise zu vergleichen.
Das funktioniert auch bei Vorfahren = Keine.</p>
<p>Mit <b>Verbindungen der Startpersonen anzeigen</b> kannst du Startpersonen auch
ohne gemeinsamen Vorfahren verbinden. Die Suche folgt biologischen Eltern-Kind-Kanten
in beide Richtungen. <b>Partner als Brücke erlauben</b> bezieht zusätzlich dokumentierte
Partnerschaften als Übergänge ein. Ohne gefundenen Weg bleibt die Startperson sichtbar.</p>
<p>Ein nicht ausgewähltes Kind zählt nicht als Übergang zwischen seinen Eltern.
Geschwister kannst du gezielt
im Bereich <b>Geschwister</b> ergänzen, etwa über <b>Eigene Geschwister einbeziehen</b>.</p>
<p><b>Max. Anzahl Routenpunkte zwischen Personen</b> zählt nur die Zwischenpersonen.
Mit der Voreinstellung 1 passt A → X → B. A → X → Y → B braucht mindestens 2.
Wählbar sind 1 bis 30 und Unbegrenzt.</p>
<table>
<tr><th>Einstellung</th><th>Bedeutung</th></tr>
<tr><td>Alle gemeinsamen Vorfahren</td><td>Alle passenden gemeinsamen Vorfahren mit ihren Verbindungspfaden.</td></tr>
<tr><td>Nur jüngsten MRCA</td><td>Die nach Generationenabständen nächsten gemeinsamen Vorfahren.</td></tr>
<tr><td>Generation −5</td><td>Ein gemeinsamer Vorfahr ist von mindestens einer Person genau fünf Elternschritte entfernt.</td></tr>
<tr><td>Maximales Gen.-Limit −5</td><td>Auf jeder beteiligten Seite sind höchstens fünf Elternschritte erlaubt.</td></tr>
</table>
<p><b>Der Unterschied anhand von drei Beispielen</b></p>
<table>
<tr><th>Abstände beider Personen</th><th>Auswahlmodus −5</th><th>Alle + maximales Limit −5</th></tr>
<tr><td>−3 / −4</td><td>Nein</td><td>Ja</td></tr>
<tr><td>−5 / −5</td><td>Ja</td><td>Ja</td></tr>
<tr><td>−5 / −8</td><td>Ja</td><td>Nein</td></tr>
</table>
<p>Die Generationen zählen immer ab den Startpersonen. Mit beiden Feldern gemeinsam
gilt sowohl die Auswahl als auch die Obergrenze.</p>
<p><b>MRCA aller Startpersonen</b> sucht gemeinsame Vorfahren der gesamten Auswahl.
Weitere ausgewählte paarweise Verbindungen bleiben sichtbar.
<b>Nur unabhängige MRCA-Pfade</b> hilft, zusätzliche Verwandtschaftsverbindungen zu erkennen:
Mindestens eine Seite muss den gemeinsamen Vorfahren erreichen, ohne vorher einen jüngeren
gemeinsamen Vorfahren zu durchlaufen.</p>
<p><b>MRCA-Verbindung zeigen</b> hebt die Pfade in der unter Grafik gewählten MRCA-Farbe
hervor. Diese Farbe hat auf überlagerten Abschnitten Vorrang.
Die frühere Funktion <b>Verbindende Seitenlinien</b> ist in dieser gemeinsamen Auswahl aufgegangen.</p>
<p><b>Einzelne MRCA-Zweige ansehen:</b> Die Felder <b>Auswahlmodus</b> und
<b>MRCA aller Startpersonen</b> rechts steuern die Gesamtberechnung. Für eine einzelne
Verbindung gehe links zu <b>Markierte Startperson – Beziehungen</b>, markiere eine
Startperson und aktiviere <b>Verbindung anzeigen</b>. Die Liste beginnt beim jüngsten
MRCA-Zweig. Mit <b>Vorherige / Nächste</b> blätterst du weitere Verbindungen durch;
<b>Grafik anzeigen</b> beim gewünschten Eintrag zeichnet genau diesen Zweig.
Für einen gemeinsamen Zweig aller Startpersonen aktiviere dort ebenfalls
<b>MRCA aller Startpersonen</b>.</p>

<h2 id="partners">6. Ehepartner</h2>
<p><b>Ehepartner einblenden</b> ergänzt dokumentierte Partner von bereits ausgewählten
Vorfahren. <b>Gen.-Limit −3</b> berücksichtigt dafür höchstens die ersten drei Generationen.
Ein höheres Limit erschließt keine zusätzlichen Ahnenlinien.</p>
<p><b>Gültig auch für Geschwisterlinien</b> wendet dasselbe Limit auf bereits
ausgewählte Geschwister und deren Nachfahren an. Mit −1 werden Partner von Personen
auf der Elternebene und in jüngeren Generationen ergänzt, etwa die Partner von
Cousinen und Cousins auf der Ebene der Startperson.</p>
<p><b>Eigene Ehepartner</b> ergänzt die Partner der Startpersonen separat.
<b>Nur für Personen mit aktivierten Vorfahren</b> berücksichtigt für die übrige
Partnerergänzung nur die aktivierten Ahnenlinien.
Dokumentierte Partnerschaften zählen auch ohne Heiratseintrag.</p>
<p><b>Unehelich gestrichelt</b> zeichnet Partnerschaften ohne GEDCOM-Heiratseintrag gestrichelt.</p>

<h2 id="view">7. Grafik und Layout</h2>
<p><b>Grafik → Darstellung… → Boxfüllung der MRCA-Personen</b> wählt die Farbe der
ausgewählten gemeinsamen Vorfahren (anfangs hellgelb). Ein gemeinsames Elternpaar
erhält diese Farbe für beide Personen. Andere Personen entlang des Verbindungswegs
behalten ihre F/M-Farbe; Startpersonen behalten vorrangig ihre eigene Farbe.
Die MRCA-Boxfarbe ist unabhängig von der Linienhervorhebung.</p>
<p>Unter <b>Grafik → Darstellung…</b> wählst du Kantenfarben und -dicken, MRCA-Farbe,
Knotengröße und Personenfüllfarben. Unter <b>Grafik → Abstände…</b> stellst du die
Abstände ein. Für dichte Bereiche kann die Engine zusätzlichen Platz schaffen.</p>
<p><b>Layout → Schnellversuch</b> probiert zuerst eine begrenzte Routensuche und wechselt
bei Bedarf zur vollständigen Berechnung. <b>Zusatzpartner möglichst direkt daneben
platzieren</b> versucht freie Nachbarplätze für zusätzlich eingeblendete Partner.</p>
<p><b>Layout → Kollisionsprüfung beschleunigen</b> wählt für die Kollisionsprüfung
Boxen und Kanten in der Nähe der jeweiligen Route aus. Die eingestellten Mindestabstände
gelten weiterhin. Alle vier Optionen im Layout-Menü sind standardmäßig aktiviert;
gespeicherte Projekteinstellungen bleiben erhalten.</p>
<p>In der Vorschau kannst du zoomen, alles einpassen sowie SVG und PDF speichern.
Das PDF enthält die ganze Zeichnung auf einer Seite.
Mit <b>Druckformat</b> kannst du maximale Breite und Höhe in Millimetern angeben.
Standard für große Plots: 5000 × 1050 mm (je nach Ausrichtung). Der Druckrand beträgt standardmäßig 25 mm auf jeder Seite, kann aber auch je Seite einzeln eingestellt werden. Er liegt innerhalb des Druckformats und gilt für PDF und SVG.
Die Vorschau zeigt das resultierende PDF-Format und die effektive Schriftgröße in pt und mm. Im Druckformatdialog werden zusätzlich die effektiven Standard-Linienbreiten, Boxrahmen und Durchmesser der Verbindungspunkte in mm angezeigt. Mit <b>Feste Linienstärken und Punktgrößen im Druck (mm)</b> lassen sich diese direkt vorgeben, unabhängig von der Formatskalierung. Die Standardvorschläge sind 0,25 mm für Kind- und Partnerkanten, 0,18 mm für Boxrahmen, 0,30 mm für Startpersonenrahmen und 0,80 mm für Punktdurchmesser. Die Option gilt nur für den Export; bei zu großen Linien oder Punkten gegenüber dem Linienabstand wird gewarnt. MRCA-Hervorhebungen bleiben stärker. Mit <b>Farben für Plot auf S/W</b> werden beim PDF- und SVG-Export alle Linien, Rahmen und Texte schwarz und die Personenboxen weiß; das Layout und die ursprünglichen Grafikfarben bleiben erhalten.
Mit <b>Titelzeile drucken</b> kann ein eigener mehrzeiliger Titel in eine freie Stelle der Druckfläche gesetzt werden. Mit <b>::</b> werden Zeilenumbrüche eingegeben (z. B. Stammbaum::Familie Plaas). Die Zeilen können zentriert oder linksbündig ausgerichtet werden. Schriftart, Größe in Druckpunkten, Fettdruck und X/Y-Position sind einstellbar. 0 % entspricht links/oben, 100 % rechts/unten innerhalb der Druckränder. Der Titel benötigt keinen zusätzlichen Platz und löst kein neues Routing aus. Bei möglichen Überschneidungen wird gewarnt.
Unter <b>Grafik → Darstellung</b> lässt sich der Schriftfaktor relativ zur Personenboxgröße
einstellen; nur zu kleine Boxen werden vor dem Routing vergrößert.
<b>Debuginfo / Operationsprotokoll</b> hilft bei Rückfragen.
Ein Klick auf eine gezeichnete Kante öffnet ihr Segment- und Beziehungsprotokoll.</p>
<p>Während der Layoutberechnung zeigt ein eigenes Fortschrittsfenster die Laufzeit.
Ein Klick auf <b>Abbrechen</b> genügt; auch das Schließen dieses Fensters bricht ab.
Die Personenberechnung und das Projekt bleiben erhalten. Anschließend kannst du
die Grafik erneut starten.</p>

<h2 id="project">8. Projekte speichern</h2>
<p>Ein Projekt bewahrt die GEDCOM-Quelle und deine Berechnungs- und Grafikeinstellungen.
Nutze <b>Datei → Projekt speichern</b>, <b>Letztes Projekt laden</b> und
<b>Projekt jetzt sichern…</b>. Unter <b>GEDCOM-Quelle prüfen / aktualisieren…</b>
kannst du eine neue Quelldateiversion übernehmen.</p>
<p>Wenn mehr Personen als erwartet erscheinen, öffne das Operationsprotokoll.
Es zeigt getrennt, welche Regel welche Personen hinzugefügt hat.
Das maximale MRCA-Limit betrifft die MRCA-Ergänzung. Andere aktive Regeln
können weiterhin Personen außerhalb dieses Bereichs liefern.</p>
"""

COMPLEX = STYLE + """
<h1>Complex – Ahnen-Netz-Betrachter: Regeln, Zusammenhänge und Grenzen</h1>
<p>Diese Dokumentation beschreibt die Bedienung und die fachliche Semantik der aktuellen
Anwendung. Generation 0 ist eine Startperson, negative Generationen sind Vorfahren.
Die gleiche Person kann je Startperson in einer anderen Generation liegen.</p>
<p><a href="#pipeline">Berechnungsablauf</a> · <a href="#selection">Personenauswahl</a> ·
<a href="#start">Startregeln</a> · <a href="#sibling">Geschwister</a> ·
<a href="#mrca">MRCA</a> · <a href="#limit">Maximales Gen.-Limit</a> ·
<a href="#independent">Unabhängige Pfade</a> · <a href="#global">Alle Startpersonen</a> ·
<a href="#spouse">Ehepartner</a> · <a href="#kinship">Verwandtschaftsanzeige</a> ·
<a href="#render">Layout und Grafik</a> · <a href="#debug">Diagnose</a> ·
<a href="#storage">Projekt und Migration</a></p>

<h2 id="pipeline">1. Additiver Berechnungsablauf</h2>
<ol>
<li>Normale Vorfahren- und Nachfahrenregeln werden pro Startperson unabhängig berechnet.</li>
<li>Geschwisterregeln ergänzen die gewählten Seitenverwandten und ihre erforderlichen Verbindungen.</li>
<li>MRCA untersucht alle ungeordneten Paare der Startpersonen und ergänzt deren ausgewählte Ahnenkorridore.</li>
<li>Die Ehepartnerregel ergänzt Partner geeigneter, bereits enthaltener Personen.</li>
<li>Der Layoutadapter übernimmt die Vereinigung der Personen und Beziehungen für die Grafik.</li>
</ol>
<p>Personen werden anhand ihrer GEDCOM-ID zusammengeführt. Gleiche Namen sind keine
Identitätsaussage. Das Ausschalten einer Regel entfernt keine Person, die eine andere
aktive Regel weiterhin liefert. Das Operationsprotokoll weist diese Herkunft aus.</p>
<p>Die Ansicht ergänzt dokumentierte Eltern-Kind- und Partnerverbindungen zwischen
bereits enthaltenen Personen als Familienkontext. Die Herkunft einer sichtbaren Kante
kann sich dadurch von der ursprünglichen Berechnungsregel unterscheiden.</p>

<h2 id="selection">2. Personenliste, Suche und Notizen</h2>
<p>Der Minimieren-/Wiederherstellen-Knopf in der Titelleiste der Personensuche
blendet Suchfelder, Trefferliste und Personenaktionen gemeinsam aus oder ein.
Aktive Suchfilter wirken im eingeklappten Zustand weiter. Die Daten und die aktuelle
Auswahl werden nicht neu geladen. Beim Aufklappen wird die vorherige Aufteilung
zwischen Suchbereich und Beziehungsansicht wiederhergestellt.</p>
<p>Der benachbarte Vergrößern-/Wiederherstellen-Knopf blendet die Beziehungsansicht
vorübergehend aus, sodass die Suche und die Trefferliste die gesamte linke Höhe
erhalten. Er speichert die vorherige Höhenaufteilung. Auch beim Wechsel zwischen
Vergrößern und Einklappen bleiben alle Suchdaten erhalten; die rechte Startpersonen-
und Regelauswahl bleibt verfügbar.</p>
<p>Die Suche verknüpft Vorname, Nachname, Geburtsjahr und GEDCOM-ID mit UND.
Namen und IDs werden ohne Beachtung der Großschreibung auf Teilstrings geprüft.
Das Geburtsjahr ist eine Präfixsuche auf ein eindeutig aus dem Datum erkennbares Jahr.
Mehrdeutige Datumsbereiche liefern dafür kein eindeutiges Suchjahr.</p>
<p>Die Checkbox Nur Personen mit Notiz schränkt die Treffer zusätzlich auf nichtleere
Notiztexte ein. Personenbezogene und an Ereignissen innerhalb des Personendatensatzes
hinterlegte Notizen erscheinen gemeinsam. Verknüpfte GEDCOM-NOTE-Datensätze werden
aufgelöst. Fehlende Verweise werden gekennzeichnet. Die Anzeige bearbeitet die Quelle nicht.</p>
<p>Spaltenbreiten sind an den Kopfgrenzen verstellbar. Notizen werden umbrochen, die
zugehörigen Zeilenhöhen werden nach Daten- oder Breitenänderungen angepasst.
Suchfelder zurücksetzen hebt auch den Notizfilter auf. Ein Doppelklick öffnet Details,
der Hinzufügen-Button übernimmt die ausgewählte Person in die Startpersonenliste.</p>
<p>Auch der Personendialog besitzt <b>Zu Startpersonen hinzufügen</b>, sowohl in
der Suche als auch bei Personen aus Vorschau, Beziehungs- oder Analysegraphiken.
Die Person erhält die Standardregeln wie beim Hinzufügen aus der Suche. Vorhandene
Startpersonen und deren Regeln bleiben unverändert; doppelte Einträge werden
verhindert. Der Dialog bleibt offen. Netzwerkberechnung und Grafik werden erst
auf ausdrücklichen Klick auf <b>Ahnen-Netzwerk Berechnen</b> neu erstellt.</p>

<h2 id="start">3. Individuelle Vorfahren- und Nachfahrenregeln</h2>
<p>Der Standard für neue Startpersonen ist Vorfahren=Keine, Nachfahren=Keine
und beide Tiefengrenzen=Alle. Explizit gespeicherte Regeln bestehender Projekte werden
unverändert geladen; die neuen Standards ersetzen diese nicht.</p>
<p><b>Für alle Startpersonen übernehmen</b> kopiert Vorfahren, Nachfahren und beide
Tiefengrenzen aus den sichtbaren Feldern auf alle Startpersonen.
Die Markierung bleibt eine Einzelauswahl; nach dem Übernehmen dürfen einzelne Personen
wieder individuell geändert werden. <b>Alle auf Standard zurücksetzen</b> überschreibt
beide Richtungen mit Keine und beide Tiefengrenzen mit Alle. Andere Regeln und eine fest übernommene
MRCA-Verbindung bleiben erhalten. Beide Aktionen sind explizite Sammeländerungen und
starten weder Netzwerkberechnung noch Layout. Die geänderten Regeln werden im Projekt
gespeichert. Die unabhängige MRCA-Berechnung und ihre Ergebnisse ändern sich dadurch nicht.</p>
<p>Im oberen rechten Fensterbereich stehen die Startpersonenliste und die
Regeln der markierten Startperson nebeneinander, zunächst mit je etwa halber Breite.
Die senkrechte Trennlinie passt ihre Breiten an. Die waagerechte Trennlinie darunter
ändert die Höhe der oberen Bereiche. Ahnen-Netzwerk Berechnen bleibt unter beiden sichtbar,
während die allgemeinen Geschwister-, MRCA- und Partnerregeln darunter scrollen.</p>
<p>Ein Klick auf eine Person in der Startpersonenliste wählt die Person, deren Regeln bearbeitet werden.
Alle verfolgt die vollständige erreichbare biologische Richtung. Keine lässt diese
Richtung aus. Die Startperson selbst bleibt Teil der normalen Auswahl.</p>
<p>Bei X wird nur der erste Schritt eingeschränkt: auf die Mutter bei Vorfahren
oder auf Töchter bei Nachfahren. Danach folgt die Suche sämtlichen biologischen
Verzweigungen dieser Personen. Y arbeitet entsprechend mit Vater beziehungsweise Söhnen.
X und Y sind damit eine Auswahl des ersten Familienzweigs, keine durchgehend
auf ein Geschlecht eingeschränkte Kette.</p>
<p>Vorfahrentiefe bietet Alle oder −1 bis −15. Das Vorzeichen beschreibt die Anzeige.
Intern ist die Tiefe eine positive Anzahl Elternschritte. −1 lässt Eltern zu,
−2 Eltern und Großeltern. Bei Vorfahren = Keine bleibt ein gespeicherter Tiefenwert
erhalten, das Eingabefeld ist deaktiviert.</p>
<p>Nachfahrentiefe bietet Alle oder +1 bis +15 und zählt biologische Eltern-Kind-Schritte
ab der Startperson. Für nach individuellen Regeln einbezogene eigene Geschwister zählt
dieselbe Tiefe ab dem Geschwister. Bei Nachfahren = Keine bleibt der gespeicherte Wert erhalten.</p>
<p>Diese Grenze gilt für die normale Vorfahrenberechnung. MRCA hat eine eigenständige,
von der Richtungsauswahl unabhängige Suche und sein eigenes maximales Gen.-Limit.</p>

<h2 id="sibling">4. Geschwister</h2>
<p>Mit <b>Geschwister nie anzeigen</b> in den individuellen Regeln entfallen für diese
Startperson eigene Geschwister, Geschwister von Vorfahren und die darüber ergänzten
Familienzweige. Andere Startpersonen und Regeln können dieselben Personen weiterhin
einbeziehen. Das Häkchen wird pro Startperson im Projekt gespeichert.</p>
<p>Biologische Geschwister werden über gemeinsame biologische Elternverbindungen
ermittelt. Halbgeschwister sind damit eingeschlossen. Für die grafische Verbindung
werden die gemeinsamen Eltern und die erforderlichen Ahnenpfade ergänzt.
Dadurch kann ein gemeinsamer Elternteil eine Generation über dem ausgewählten
Geschwisterbereich erscheinen.</p>
<p>Bei ausgeschaltetem Nur für Personen mit aktivierten Vorfahren wird die vollständige
biologische Ahnenreihe jeder Startperson als Suchkontext betrachtet, auch bei
Vorfahren = Keine. Bei eingeschaltetem Häkchen werden ausschließlich Vorfahren aus
der normalen individuellen Vorfahrenberechnung berücksichtigt, einschließlich X/Y
und Vorfahrentiefe.</p>
<table>
<tr><th>Gen.-limit −3</th><th>Erfasster Bereich des Vorfahren, dessen Geschwister gesucht werden</th></tr>
<tr><td>Nach Grenze</td><td>−1 bis einschließlich −3</td></tr>
<tr><td>Vor Grenze</td><td>−4 und weiter zurück, begrenzt durch die individuelle Vorfahrentiefe</td></tr>
</table>
<p>Bei Gen.-limit 0 werden keine Geschwister aus Vorfahrengenerationen ergänzt.
Nach Grenze filtert die eigenen Geschwister und kann deren biologische Nachfahren unabhängig
von der individuellen Nachfahrenregel hinzufügen. Die gemeinsamen Eltern dienen als Verbindung.</p>
<p>Bei Gen.-limit Alle gilt Nach Grenze für sämtliche Vorfahrengenerationen ohne zusätzliche
Begrenzung durch die individuelle Vorfahrentiefe. Vor Grenze ist dann deaktiviert.
Die Option Nur für Personen mit aktivierten Vorfahren begrenzt weiterhin die Vorfahrenauswahl.
Wenn dieselbe Person über verschiedene Ahnenwege auf beiden Seiten der Grenze liegt,
können beide Geschwisterfilter zu ihrer Aufnahme beitragen.</p>
<ul>
<li>Keine Geschwister wählt in diesem Bereich keine Geschwister aus.</li>
<li>Alle Geschwister wählt alle gefundenen biologischen Geschwister aus.</li>
<li>Mit Ehe/Partnerschaft setzt eine dokumentierte Partnerschaft voraus.</li>
<li>Mit biologischen Kindern setzt mindestens ein biologisches Kind voraus. Die gesamte Nebenlinie wird verfolgt, aber jede aufgenommene Person muss selbst biologische Kinder haben. Ausnahme: Kinder immer darstellen ab.</li>
<li>Mit biologischen Nachfahren setzt biologische Kinder voraus und nimmt deren
biologische Nachfahren über weitere Generationen auf.</li>
</ul>
<p>Für Geschwister von Vorfahren werden weiterhin dokumentierte Partner und unmittelbare
biologische Kinder als Familieneinheit ergänzt. Mit biologischen Kindern verfolgt alle Generationen der Nebenlinie, sofern die Personen selbst biologische Kinder haben; Mit biologischen Nachfahren verfolgt auch kinderlose Endpersonen. Eigene Geschwister einbeziehen ist separat: Es wählt
Geschwister der Startpersonen unabhängig von Vor-/Nach-Grenze und dem Häkchen zur aktivierten
Vorfahrenregel. <b>Partner eigener Geschwister anzeigen</b> schaltet dokumentierte Partner
dieser Geschwister separat hinzu. Für die Nachfahren dieser
eigenen Geschwister wird dagegen die individuelle Nachfahrenregel der zugehörigen Startperson
angewendet: Keine = keine Kinder, Alle = alle biologischen Nachfahren, X = zunächst Töchter,
Y = zunächst Söhne; nach dem ersten Schritt jeweils sämtliche weiteren biologischen Nachfahren.
Der Geschlechtsfilter wird an jedem eigenen Geschwister neu angesetzt. Unbekanntes Geschlecht
wird im ersten Schritt von X/Y nicht ausgewählt. Adoptiv-/Pflegekinder werden dadurch nicht ergänzt.</p>
<p>Die Nachfahrenregel wird auch dann übertragen, wenn die Startperson selbst keine Kinder hat.
Bei mehreren Startpersonen bleibt ihre Herkunft getrennt und das Gesamtergebnis additiv:
Keine schließt eine Person nicht global aus, wenn eine andere Regel sie aufnimmt. Bestehende
Projekte verwenden automatisch ihre gespeicherte Nachfahrenregel. Fehlt in einem älteren
Projekt die Einstellung für Partner eigener Geschwister, ist sie ausgeschaltet.</p>

<h2 id="mrca">5. Vorfahren/Verbindungswege – MRCA-Auswahlmodus</h2>
<p>Mit mindestens zwei Startpersonen lässt sich MRCA aktivieren. Für jedes
ungeordnete Paar wird der Schnitt der biologisch erreichbaren Vorfahren bestimmt.
Die Suchgraphen enthalten die Startpersonen selbst mit Abstand 0, sodass auch direkte
Abstammung zwischen zwei Startpersonen erkannt werden kann.</p>
<p>Für einen gemeinsamen Vorfahren C seien dA und dB die kürzesten Anzahlen von
Elternschritten ab A und B. Die Anzeige verwendet dafür −dA und −dB.</p>
<ul>
<li><b>Alle gemeinsamen Vorfahren</b> behält alle zulässigen Kandidaten.</li>
<li><b>Nur jüngsten MRCA</b> minimiert zuerst dA + dB und bei Gleichstand max(dA, dB).
Alle bei beiden Werten gleichrangigen Kandidaten werden beibehalten, etwa ein Elternpaar.
Jüngste bezeichnet hier Generationenabstände, keine Sortierung nach Geburtsdatum.</li>
<li><b>Generation −k</b> verlangt dA = k oder dB = k. Die andere Seite darf zunächst
einen abweichenden Abstand haben. Für −2/−3 erscheint der Kandidat bei −2 und bei −3.</li>
</ul>
<p>Die Generation zählt ab der jeweiligen Startperson, nicht ab einem bereits
ermittelten jüngsten gemeinsamen Vorfahren. Die MRCA-Pfade können Personen ergänzen,
deren normale Vorfahrenregel ausgeschaltet ist.</p>

<h2 id="limit">6. Maximales Gen.-Limit und Auswahlmodus zusammen</h2>
<p>Alle hebt die zusätzliche Obergrenze auf. Bei −N sind nur Kandidaten zugelassen,
deren Abstand auf <b>jeder beteiligten Seite höchstens N</b> beträgt.
Die Grenze wird vor der Wahl der jüngsten zulässigen Kandidaten angewendet.
Auch alternative Ahnenpfade werden beim Aufbau der MRCA-Korridore auf die Tiefe begrenzt.</p>
<table>
<tr><th>Abstände A/B</th><th>Auswahl −5, Limit Alle</th><th>Auswahl Alle, Limit −5</th><th>Auswahl −5, Limit −5</th></tr>
<tr><td>−3/−4</td><td>Nein</td><td>Ja</td><td>Nein</td></tr>
<tr><td>−5/−5</td><td>Ja</td><td>Ja</td><td>Ja</td></tr>
<tr><td>−5/−8</td><td>Ja</td><td>Nein</td><td>Nein</td></tr>
</table>
<p>Wähle Alle + maximales Limit −5, um sämtliche Verbindungen innerhalb von fünf
Generationen auf beiden Seiten zu erhalten. Wähle Generation −5, um gezielt Kandidaten
auf genau dieser Ebene mindestens einer Seite auszuwählen. Mit Limit −3 kann
Auswahl −5 keinen Kandidaten liefern.</p>
<p>Die Obergrenze betrifft die MRCA-Ergänzung. Andere aktive Regeln können ältere
Vorfahren oder weitere Verwandte unabhängig davon auswählen. Ein leerer MRCA-Korridor
lässt die Startpersonen und alle Beiträge der anderen Regeln bestehen.</p>

<h2 id="independent">7. Unabhängige MRCA-Pfade und Heiratskreise</h2>
<p>Ohne Einschränkung sind Vorfahren eines gemeinsamen Vorfahren ebenfalls gemeinsame
Vorfahren. Die Option Nur unabhängige MRCA-Pfade verlangt deshalb einen Weg, auf dem
mindestens eine Seite den Kandidaten erreicht, ohne zuvor einen anderen gemeinsamen
Vorfahren zu passieren. Auf der anderen Seite darf der Weg einen jüngeren gemeinsamen
Vorfahren enthalten. Die unabhängige Seite muss innerhalb des maximalen Limits liegen.</p>
<p>Bei einem Kandidaten mit einer solchen unabhängigen Seite werden auf dieser Seite
die Pfade bis zum ersten gemeinsamen Vorfahren verwendet. Auf der anderen Seite
kommen die zulässigen Ahnenpfade zum selben Kandidaten hinzu. Die Option ist
nützlich, um weiter zurückliegende eigenständige Familienverbindungen zu untersuchen,
anstatt bloß die gemeinsame Ahnenlinie nach oben fortzusetzen.</p>
<p>Ein scheinbarer Kreis in einer Verwandtschaftsgrafik kann durch Wiederverheiratung
oder mehrfach gemeinsame Vorfahren entstehen. Eine Person als eigener biologischer
Vorfahr wäre dagegen ein Zyklus in den Ausgangsdaten und verlangt eine Datenprüfung.</p>

<h2 id="global">8. MRCA aller Startpersonen und Farben</h2>
<p><b>Einzelansicht statt Gesamtansicht:</b> Unabhängig von den rechten Feldern
<b>Auswahlmodus</b> und <b>MRCA aller Startpersonen</b> lassen sich einzelne jüngste
MRCA-Verbindungen links in <b>Markierte Startperson – Beziehungen</b> ansehen.
Markiere eine Startperson, schalte <b>Verbindung anzeigen</b> ein und wähle gegebenenfalls
die Vergleichsperson. Die erste Position zeigt den jüngsten Zweig; <b>Vorherige / Nächste</b>
wechselt zwischen den tatsächlich vorhandenen Verbindungen. <b>Grafik anzeigen</b>
neben einem Eintrag öffnet genau dessen gespeicherten Pfad als Diagramm. Für gemeinsame
Verbindungen der ganzen Auswahl muss in dieser linken Ansicht ebenfalls
<b>MRCA aller Startpersonen</b> eingeschaltet sein. Das Durchblättern verändert weder
die rechten Berechnungseinstellungen noch eine bereits fest übernommene Verbindung.</p>
<p>Bei dieser Option werden die vollständigen Vorfahrenmengen <b>aller</b>
Startpersonen geschnitten. Es werden nicht nur die schon ausgewählten jüngsten
MRCA jedes Personenpaars miteinander verglichen. So bleibt ein älterer Vorfahr
auffindbar, der allen gemeinsam ist, obwohl einzelne Paare jüngere gemeinsame
Vorfahren haben.</p>
<p>Der Auswahlmodus wird zusätzlich auf diese globale Menge angewendet:
Jüngste minimiert die Summe aller Abstände und danach den größten Abstand.
Generation −k verlangt diesen Abstand bei mindestens einer Startperson.
Das maximale Gen.-Limit muss bei jeder Startperson eingehalten sein.
Bei unabhängigen Pfaden muss mindestens eine Startperson den Kandidaten ohne
anderen dazwischenliegenden, der gesamten Gruppe gemeinsamen Vorfahren erreichen.</p>
<p>Weitere ausgewählte paarweise MRCA-Korridore bleiben enthalten. Bei aktivierter
Hervorhebung werden deren ausschließlich paarweise Teile grün-blau dargestellt.
Die allen gemeinsame Verbindung erhält die konfigurierte MRCA-Farbe und Vorrang
auf gemeinsamen Segmenten. Gibt es keinen für die Einstellungen zulässigen global
gemeinsamen Vorfahren, meldet die Anwendung dies ohne die normale Auswahl zu verwerfen.</p>
<p>MRCA-Verbindung zeigen steuert die Hervorhebung. Die ausgewählte MRCA-Farbe wird
unter Grafik → Darstellung… festgelegt. Partnersegmente einer hervorgehobenen Familie
können ebenfalls diese Farbe erhalten. Die Familienknoten bleiben Teil der Routinggeometrie.</p>

<h2 id="spouse">9. Ehepartner</h2>
<p>Diese Regel arbeitet auf der bereits durch Startregeln, Geschwister und MRCA
bestimmten Personenmenge. Ehepartner einblenden ergänzt dokumentierte Partner
geeigneter Vorfahren. Ihr Gen.-Limit ist eine Obergrenze für die Tiefe der Person,
deren Partner ergänzt wird: −1 berücksichtigt Eltern, −2 zusätzlich Großeltern.
Die individuelle Vorfahrentiefe begrenzt diese Suche ebenfalls.</p>
<p>Ein höheres Ehepartner-Limit zieht keine weiteren Vorfahren oder deren Ahnenpfade
in die Anzeige. Endet die bisherige Auswahl bei −5, erschließt Limit −8 keine
Ahnenreihe bis −8. Es kommen Partner bereits vorhandener geeigneter Personen hinzu.
Die Partner dieser neu hinzugekommenen Partner werden nicht rekursiv gesucht.</p>
<p>Nur für Personen mit aktivierten Vorfahren schränkt die geeigneten Vorfahren
auf die normale individuelle Ahnenauswahl ein. Eigene Ehepartner ergänzt die
Partner der Startpersonen unabhängig davon und vom Gen.-Limit.
Ein dokumentierter Familieneintrag mit zwei Partnern genügt. Ein MARR-Eintrag
ist für die Verbindung nicht erforderlich.</p>
<p><b>Gültig auch für Geschwisterlinien</b> erweitert <b>Ehepartner einblenden</b>
auf ausgewählte biologische Geschwisterzweige. Das Limit bezieht sich auf die
Generation der Person, deren Partner ergänzt wird. Ein Kind eines Geschwisters
auf Ebene −2 liegt auf Ebene −1 und kann daher bei Limit −1 berücksichtigt werden.
Bei <b>Nur für Personen mit aktivierten Vorfahren</b> muss der zugehörige Vorfahr
aus der individuellen Vorfahrenregel stammen. Eigene Geschwister zählen, wenn
sie über die Geschwisterregeln ausgewählt wurden. Bereits durch andere Regeln
ausgewählte Partner bleiben sichtbar.</p>
<p>Unehelich gestrichelt behandelt das Fehlen eines Heiratseintrags als
Darstellungseigenschaft. Daraus folgt keine gesicherte historische Aussage
über den Familienstand.</p>

<h2 id="kinship">10. Beziehung im Personenfeld und Verbindungsliste</h2>
<p>Markierte Startperson – Beziehungen besitzt ein zweispaltiges Bedienfeld.
Vergleichsperson steht standardmäßig auf Alle und enthält nur die anderen Startpersonen.
Bei aktivierter Verbindungsanzeige filtert ein Name die angezeigte Paarbeziehung.
Ohne Verbindungsanzeige erscheinen weiterhin die kurzen Beziehungen zu allen anderen
Startpersonen; der gespeicherte Vergleichsfilter wird dann nicht angewendet.</p>
<p><b>Ehepartner anzeigen</b> ergänzt in Text- und Listenansicht die eingetragenen Partner
der Vergleichspersonen und der Personen auf den Zweigen zum gemeinsamen Vorfahren.
Der angezeigte Verwandtschaftsgrad der Partner bezieht sich auf die markierte Startperson.
Mit <b>DNA-Gleichheit anzeigen</b> wird die DNA-Verwandtschaft zur markierten Startperson
aus dem dokumentierten Stammbaum geschätzt. Bei gleichzeitig eingeblendeten Partnern
erscheint auch die DNA-Gleichheit innerhalb des jeweiligen Paares.</p>
<p>Die voreingestellte <b>Listenansicht</b> zeigt die gemeinsamen Vorfahren in einer eigenen Tabelle.
Sie enthält denselben Verwandtschaftsgrad und dieselben optionalen Partner- und DNA-Angaben
wie die Personen auf den Verbindungswegen.</p>
<p>MRCA aller Startpersonen verwendet den Schnitt der vollständigen biologischen
Vorfahrenmengen aller Startpersonen. Erst danach wird der jüngste gemeinsame Kandidat
nach Summe und größtem Abstand gewählt. Jüngere paarweise MRCA dürfen daher vom
gemeinsamen Gruppen-MRCA abweichen. +/− und gleichwertige CAs wirken in diesem Modus
auf die ganze Gruppe. Die Auswahl der Vergleichsperson verändert weder Kandidaten
noch Generationsebene: Sie beschränkt nur die angezeigten Zweige auf markierte Person
und Vergleichsperson. Alle zeigt jeden Startpersonenzweig einmal. Gemeinsame Eltern
werden nur zusammengefasst, wenn die abgehenden Wege aller Startpersonen übereinstimmen.</p>
<p>Der gemeinsame Vorfahrenblock steht vor den Zweigen. Jeder Zweig führt von dort
zur beschrifteten Startperson. Kein gemeinsamer Vorfahr und leere Generationsebenen
werden als Text gemeldet. Die Ansicht ist unabhängig von der grafischen MRCA-Auswahl
und ändert weder Berechnungseinstellungen noch gespeicherte Netzwerkregeln.</p>
<p>Die Verbindungsliste nennt die Zahl der dargestellten Vorfahrengruppen und konkreten
Wege getrennt. Eine Gruppe ist ein gemeinsamer Vorfahr oder ein zusammengefasstes
gemeinsames Elternpaar. Mehrere verschiedene Personenfolgen können dieselbe Gruppe
erreichen. Gleiche Namen oder gleiche Grade beweisen keine identischen Wege. Die Anzahl
bezieht sich auf die aktuelle Ansicht, nicht auf möglicherweise ausgefilterte Einträge.</p>
<p>Vollständige Verbindungsmatrix ist standardmäßig aus. In der reduzierten Ansicht wird
pro Vorfahrengruppe die gültige Kombination mit der kleinsten Summe der Weglängen gewählt;
bei Gleichstand entscheiden die größere Weglänge und anschließend die Personenfolgen.
Max. Grad-Tiefe lässt anfangs alle Grade zu. Max. Pfade pro Grad begrenzt anfangs auf drei
unterschiedliche Gruppen je Grad, bevorzugt nach derselben kurzen Weglänge. Beide Felder
bieten Alle. Generationsverschiebungen zählen zum selben zugrunde liegenden Cousin-Grad:
Onkel/Neffe 2. Grades entspricht Basisgrad 1, Onkel/Neffe 3. Grades Basisgrad 2.
Direkte Verwandtschaft, Geschwister und einfache Onkel/Tanten bilden für die Pfadanzahl gemeinsam Grad 0 und bleiben vom
Cousin-Grad-Limit zugelassen. Bei MRCA aller Startpersonen gilt der höchste paarweise Grad
der gesamten Auswahl; die Vergleichsperson verändert die Auswahl nicht. Sichtbare Einträge
erhalten eigene fortlaufende Zähler und Ebenenbuchstaben. Leere Ansichten durch Grenzen
werden ausdrücklich von fehlender biologischer Verwandtschaft unterschieden.</p>
<p>Mit vollständiger Matrix sind beide Begrenzungen außer Kraft und ausgegraut. Alle
gültigen Wegvarianten, auch mehrere zum selben Vorfahrenpaar, bleiben dann einzeln
erreichbar, vorbehaltlich der zusätzlichen globalen Ebenengrenze. Die Grenzen sind reine Ansichtsfilter: Sie verändern keine Netzwerkregeln,
keine GEDCOM-Daten und keine bereits berechneten vollständigen Kataloge.</p>
<p>Max. Verbindungen pro MRCA-Tiefe wirkt ausschließlich bei MRCA aller Startpersonen
und auch in der vollständigen Matrix. Gezählt werden Einträge derselben relativen Ebene,
zum Beispiel alle MRCA−3A/B/C-Wege gemeinsam, nicht die Generationen oder Personen innerhalb
eines Wegs. Voreinstellung 10; Werte 1/2/3/5/10/20/50/100/Alle. In der reduzierten Ansicht
wirkt diese Grenze nach den Cousin-Grad-Filtern. Die Auswahl nimmt zunächst den ersten,
kurzen Weg jeder unterschiedlichen Vorfahrengruppe in Katalogreihenfolge auf, danach
abwechselnd weitere Varianten dieser Gruppen bis zur Grenze. Die sichtbaren Einträge
behalten die stabile Katalogreihenfolge; ihre Zähler und Ebenenbuchstaben werden neu vergeben.</p>
<p>Vorherige/Nächste und Alle Verbindungen dieser Ebene anzeigen verwenden nur diesen
begrenzten Ansichtskatalog. Die Vergleichsperson filtert weiterhin nur die sichtbaren
Zweige, nicht die für alle Startpersonen getroffene Auswahl. Alle stellt den ungekürzten
Katalog wieder her. Die interne Suche bleibt vollständig und kann weiterhin Zeit benötigen;
das Feld begrenzt die angebotenen Wege, nicht die Berechnung der Vorfahren oder des Netzwerks.</p>
<p>Die Grafik-Links verwenden die im ausgewählten Katalogeintrag gespeicherten konkreten
Personenfolgen. Es wird kein neuer Kürzestweg gesucht; unterschiedliche Varianten desselben
Vorfahrenpaars bleiben somit auch grafisch unterscheidbar. Gemeinsame dokumentierte Eltern
des Eintrags bleiben als Paar erhalten. Die Detailgrafik ergänzt keine fremden Personen,
keine weiteren Ahnenzweige und keine Partnerschaften ohne Bezug zu diesen Eltern-Kind-Wegen.</p>
<p>Grafik dieser Verbindung anzeigen zeichnet im Beziehungen-Frame die gesamte sichtbare
Verbindung. Bei MRCA aller Startpersonen gilt der Vergleichsfilter auch für die Grafik;
der gemeinsame Vorfahrenblock stammt unverändert aus dem Eintrag für die gesamte Auswahl.
Die angeklickte Überschrift Weg zur Startperson … beschränkt die Grafik auf diesen einen
gespeicherten Zweig. Zurück zur Liste erhält die Listenposition. Eine Änderung der Person,
Navigation, Sprache oder Ansichtsfilter führt zur aktuellen Liste zurück.</p>
<p>Die Berechnung erfolgt erst auf Klick über denselben abbrechbaren Layoutprozess wie
die Heiratskreis-Grafiken. Abbruch oder Fehler verändern die Liste nicht und zeigen keine
Teilgrafik. Bis zu 32 Detailgrafiken werden je Sitzung zwischengespeichert, einschließlich
Zoomposition; ein Dokumentwechsel leert diesen Cache. Grafikoptionen und Sprache werden
bei der Wiederverwendung berücksichtigt. Große Ansicht öffnet dieselbe Geometrie in einem
separaten Fenster mit Export. Die Netzwerkberechnung und GEDCOM-Daten bleiben unverändert.</p>
<h3>Eine konkrete Beziehung als Netzwerkgrundlage übernehmen</h3>
<p>Für eine bloße Tiefenauswahl genügt der Hinweis <b>Pfadtiefe</b> direkt am jeweiligen
Listeneintrag: Er verwendet die maximale tatsächliche Länge der gespeicherten Pfade,
nicht den relativen MRCA−n-Offset und nicht die kürzeste sonst mögliche Verbindung.
Mit Auswahlmodus Alle gemeinsamen Vorfahren und maximalem Gen.-Limit −d werden die
zulässigen Verbindungen auf höchstens d Elternschritte je Startperson begrenzt.
Das wählt keine bestimmte Personenfolge aus. Bei MRCA aller Startpersonen zählt der
längste Pfad aller Beteiligten, auch wenn der Vergleichsfilter nur zwei Zweige zeigt.
Jeder gemeinsam angezeigte Listeneintrag erhält seinen eigenen Hinweis.
Tiefen jenseits von −15 werden exakt angezeigt; die aktuelle Auswahl bietet dafür nur
Alle und somit keine entsprechende numerische Obergrenze. Der Hinweis verändert keine Regeln.</p>
<p><b>Übernahme aus aktueller Beziehung</b> im MRCA-Bereich speichert einen exakten
Katalogeintrag: Startpersonen, gemeinsamen Vorfahren beziehungsweise Elternpaar und die
konkreten biologischen Personenfolgen. Der normale Button <b>Ahnen-Netzwerk berechnen</b>
verwendet dann diesen Eintrag anstelle einer neuen MRCA-Suche. So werden keine anderen
Varianten derselben Tiefe und keine zusätzlichen paarweisen MRCA-Korridore ergänzt.
Die Ansichtsbeschränkung bei MRCA aller Startpersonen betrifft nur die sichtbaren Zweige;
übernommen werden trotzdem die vollständigen Wege aller beteiligten Startpersonen.</p>
<p>Die Auswahl wird auf die Startpersonen dieses Eintrags begrenzt. Alle gewöhnlichen
Vorfahren-, Nachfahren-, Geschwister- und Partnererweiterungen werden zunächst deaktiviert.
Diese Regeln können anschließend additiv zugeschaltet werden; der übernommene Kern bleibt
fest. Layout und Farben werden weiterhin über die üblichen Grafikoptionen bestimmt.
Gleiche Personen und Kanten bedeuten daher nicht zwingend identische Boxpositionen.</p>
<p>MRCA−nA ist eine relative Bezeichnung der Beziehungsliste. Die zugehörigen Zahlenfelder
im Berechnungsbereich zeigen stattdessen die größte tatsächliche Elternschritt-Tiefe des
Eintrags an; oberhalb von 15 steht dort Alle. Diese Felder sind während einer Übernahme
gesperrt. Die exakte Auswahl beruht auf den gespeicherten Pfaden, nicht auf diesen Zahlen.
Bei mehreren sichtbaren Einträgen wird der Button erst eindeutig verfügbar, wenn ein
Eintrag über seinen Grafiklink gewählt oder die Listenansicht auf einen Eintrag begrenzt wurde.</p>
<p>Listen-Navigation und Ansichtsfilter ändern den festgehaltenen Eintrag nicht.
<b>Übernahme aufheben</b> stellt die Startauswahl und Berechnungsregeln vor der ersten
Übernahme wieder her. Eine erneute Übernahme ersetzt den Eintrag, erhält aber diesen
ursprünglichen Rückkehrpunkt. Projektdateien speichern Eintrag und Rückkehrpunkt.
Eine geänderte Startpersonenauswahl löst die Bindung mit einem Hinweis.
Beim Laden werden Personen und biologische Verbindungen gegen die GEDCOM geprüft;
eine ungültig gewordene Auswahl wird mit Hinweis aufgehoben statt still ersetzt.
Das Debugprotokoll nennt Vorfahren und konkrete Pfade der Übernahme.</p>
<p>Die Beziehung beschreibt die jeweils andere Startperson aus Sicht der
markierten Person. Bei gleich entfernten Vorfahren in Abstand d ist die seitliche
Verwandtschaft bei d ≥ 2 Cousin/Cousine (d − 1). Grades.
Bei unterschiedlichen Generationen werden deutsche Onkel-/Tanten- beziehungsweise
Neffen-/Nichtenbezeichnungen verwendet. Eine Generation Versatz ergibt bei der älteren
Person Onkel/Tante, bei der jüngeren Neffe/Nichte. Die Ordnungszahl ist dabei der kleinere
der beiden Elternschritt-Abstände: −3/−2 ergibt Onkel 2. Grades oder umgekehrt Neffe
2. Grades. Beim kleineren Abstand 1 entfällt der Zusatz 1. Grades. Zwei Generationen
Versatz ergeben Großonkel/Großneffe, drei Urgroßonkel/Urgroßneffe usw., jeweils auch
in weiblicher Form. Geschlechtsneutrale Angaben nennen beide Formen.
Diese genealogischen Bezeichnungen sind nicht mit dem rechtlichen Verwandtschaftsgrad
gleichzusetzen. Die englische Ansicht verwendet weiterhin cousin once/twice removed.
Direkte Vorfahren/Nachfahren, Geschwister und bekannte Halbgeschwister haben eigene Bezeichnungen.</p>
<p>Die Anzeige nennt die nächste biologische Beziehung, gegebenenfalls zusätzlich
eine dokumentierte Partnerschaft oder direkte Adoptiv-/Pflegebeziehung.
Sie ist eine Information aus der GEDCOM-Abstammung und kein DNA-Messergebnis.
Sie wird unabhängig von den Filtern der grafischen MRCA-Auswahl ermittelt.</p>
<p>Verbindung anzeigen bildet einen Katalog aller unterschiedlichen gültigen biologischen
Wegkombinationen. Es wird nicht nur ein kürzester Weg je Vorfahr verwendet: Derselbe
gemeinsame Vorfahr kann über mehrere Zweige mit unterschiedlichen Graden verbinden.
Bei einem Personenpaar dürfen die beiden Wege unterhalb des gemeinsamen Treffpunkts
keine Person gemeinsam haben. Führt eine Kombination erst über eine jüngere gemeinsame
Person und dann zu deren Eltern, entsteht kein zusätzlicher Eintrag: Reine Hoch-und-zurück-Wege
bleiben ausgeschlossen. Tatsächlich andere Zweige zu älteren Vorfahren bleiben erhalten.</p>
<p>Die Identität einer Verbindung besteht aus den GEDCOM-IDs und den vollständigen unteren
Personenfolgen. Dokumentierte gemeinsame Eltern werden nur bei identischen unteren Zweigen
zusammengefasst. Ein Elternpaar kann daher in mehreren Einträgen mit unterschiedlichen Wegen
vorkommen. Die Zahl der Vorfahrengruppen und die Zahl der konkreten Verbindungswege werden
getrennt genannt. Gleiche Namen oder gleiche Grade führen nicht zum Zusammenlegen.</p>
<p>Der aktive Verwandtschaftsgrad folgt den Elternschritten der tatsächlich angezeigten Wege.
Bei weiteren Verbindungen bleibt die nächste Verwandtschaft grau darüber stehen; beide
Angaben sind unterstrichen. Bei MRCA aller Startpersonen darf eine Teilgruppe bereits
früher zusammentreffen. Ausgeschlossen wird eine obere Fortsetzung, wenn alle Wege schon
unterhalb des Kandidaten zusammentreffen. Der paarweise Grad folgt weiterhin dem ersten
Treffpunkt des jeweiligen Wegpaars, auch wenn dieser jünger als der gemeinsame Block aller
Startpersonen ist. Die Vergleichsauswahl filtert nur sichtbare Zweige, nicht den globalen Katalog.</p>
<p>Größere Suchen laufen in einem separaten, abbrechbaren Prozess; kleine Suchräume werden
direkt bearbeitet. Es gibt keine stille Stichprobenbegrenzung der Beziehungsliste.
Abbrechen beendet laufende und wartende Suchen; fertige Kataloge bleiben zwischengespeichert.
Erneut suchen wiederholt abgebrochene oder fehlgeschlagene Suchen. Ein Abbruch oder Fehler
wird nicht als fehlende Verwandtschaft ausgegeben. Ein Dokumentwechsel verwirft alte
Kataloge und laufende Ergebnisse. Sprachwechsel und Vergleichsfilter verändern keine Wege.
Die Suchzeit und Ergebniszahl können bei starkem Ahnenimplex deutlich steigen.</p>
<p>Vorherige und Nächste durchlaufen einen stabilen Katalog verschiedener Verbindungen.
Sortiert wird zuerst nach relativer Ebene, dann nach gesamter Weglänge und schließlich
nach GEDCOM-IDs und Personenfolgen. Die größere kürzeste Entfernung zum jüngsten MRCA
bildet die Ausgangstiefe. MRCA−n ist die größere tatsächliche Weglänge der Verbindung minus
dieser Ausgangstiefe, mindestens null. Beispiel: Bei Ausgangsabständen −4/−4 erhält eine
Verbindung mit Wegen von fünf und vier Elternschritten MRCA−1. Unterschiedlich lange Wege
zum selben Vorfahrenpaar können somit auf verschiedenen Ebenen liegen. A, B, C unterscheiden
mehrere Verbindungen derselben Ebene; anfangs heißen sie MRCA-A und MRCA-B.</p>
<p>Der Zähler nennt Verbindung i von N. Alle Verbindungen dieser Ebene anzeigen ist
zunächst aus. Mit Häkchen werden alle neuen Wege der aktuellen Ebene zusammen gezeigt;
dann wechseln die Knöpfe zwischen solchen Ebenen und der Zähler nennt Ebene i von N.
Die getrennten Ansichten merken sich ihre jeweilige Position. Leere und ausschließlich
wiederholte Ebenen werden übersprungen. Am Anfang beziehungsweise Ende ist der jeweilige
Navigationsknopf deaktiviert; am Ende bleibt die letzte Verbindung sichtbar.</p>
<p>Position 0 ist die <b>Verbindungsübersicht</b>. Sie übernimmt die aktuellen
Vergleichs- und Ansichtsfilter. Jede Zeile nennt Nummer und Grad eines Wegs.
Ein Klick wählt die betreffende Vergleichsperson aus und wechselt zur
Einzelverbindung. Bei MRCA aller Startpersonen bleibt die gesamte Gruppe
Berechnungsgrundlage. Lange Übersichten werden seitenweise angezeigt.</p>
<p>Die Vergleichsperson beschränkt auch die angebotenen Navigationsschritte. Bei Alle
werden passende Kennzeichnungen der verglichenen Paare gemeinsam durchlaufen. Hat ein
Paar an dieser Position keinen Weg, erscheint in seinem Abschnitt ein Hinweis statt
einer wiederholten Verbindung. Die Verbindungsnummern in den Abschnitten beziehen sich
jeweils auf dieses Paar. Bei MRCA aller Startpersonen bleibt der Katalog unabhängig
vom Vergleichsfilter für die gesamte Startpersonenauswahl gültig.</p>
<p>Ein Häkchenwechsel oder Sprachwechsel verändert keine Berechnungsregeln. Beim Aktivieren
von Verbindung anzeigen und beim Wechsel zu einer neuen Datei beginnt die Navigation bei
der Übersicht auf Position 0. Ohne Verbindung
anzeigen sind die Navigation, Anzeige und das Häkchen ausgegraut. Eine 2-Pixel-Linie
trennt gemeinsam angezeigte Wege, eine 4-Pixel-Linie die Personenpaare.</p>
<p>Für jede Verbindungsperson erscheint eine Zeile mit Namen und bekannten Lebensjahren.
Bei fehlendem Geburtsjahr wird ein vorhandenes Taufjahr mit getauft gekennzeichnet.
Unbekannte Jahre werden nicht als Tatsachen ergänzt. Sternchen passen sich der
Feldbreite an und grenzen den gemeinsamen Vorfahrenblock ab. Schwarze Linien
trennen die Personenpaare. Die Trennbalken der Oberfläche erlauben Größenänderungen.</p>

<h2 id="render">11. Layout, Schnellversuch, Grafik und Export</h2>
<p>Die Grafikerstellung läuft in einem getrennten Rechenprozess, damit das
Fortschrittsfenster bedienbar bleibt. Abbrechen, Escape und das Schließen des
Fortschrittsfensters merken den Abbruch dauerhaft für diesen Lauf vor.
Der Bedienprozess prüft den Abbruch alle 100 ms und reagiert zusätzlich direkt
auf den Klick. Unter Windows beendet er die zu diesem Lauf gehörende Prozessgruppe
einschließlich Graphviz; ein blockierender externer Aufruf muss nicht erst zurückkehren.
Die Abstände sind keine Echtzeitgarantie des Betriebssystems. Verworfene Teilergebnisse
werden nicht dargestellt. Projektdaten, Regelergebnisse und Routingregeln bleiben
unverändert; andere laufende Programme werden nicht beendet.</p>
<p>Die Familienknoten-Engine ordnet Generationen und Familien an und erstellt
orthogonale Routen. Partnerverbindungen werden gemeinsam geführt.
Sichtbare Kinder eines Paars gehen von einem gemeinsamen Familienknoten aus.
Elternausgänge verlaufen seitlich zum direkt benachbarten Partner oder nach unten.
Kindereingänge liegen bevorzugt oben. Bei Hindernissen können andere zulässige
Anschlüsse nötig sein. Eltern und Kinder erhalten eine absteigende Generationenordnung.</p>
<p>Personen, die über unterschiedliche Startpersonen auf verschiedene Ebenen
gelangen, werden gemeinsam eingeordnet. Historische Jahresinformationen können
die Platzierung unterstützen. Intern geschätzte Zeitwerte sind Layoutmetadaten
und werden nicht als GEDCOM-Lebensdaten ausgegeben.</p>
<p>Unter Grafik → Abstände… werden Objektabstand, paralleler Linienabstand und
Generationsabstände eingestellt. Dichte Bereiche können automatisch mehr
Routingraum verlangen. Die Engine liefert bei nicht gelöstem Routing eine
Fehlermeldung. Ein Abstandswert garantiert keine bestimmte Zeichnungsgröße.</p>
<p>Der parallele Linienabstand gilt zwischen verschiedenen Familien auch von
Knickpunkten und Linienenden zur jeweils anderen Linie. Rechtwinklige Kreuzungen
mit genügend Abstand zu solchen Punkten sind weiterhin möglich.</p>
<p>Schnellversuch verwendet zuerst begrenzte Suchräume. Kann er keine regelkonforme
Darstellung bestätigen, übernimmt die vollständige Engine dieselbe Personenauswahl.
Zusatzpartner möglichst direkt daneben platzieren prüft freie Nachbarplätze für
zusätzlich eingeblendete Partner ohne weitere sichtbare Verbindungen. Nur die
geeignete Partnerbox wird bei zulässigem Platz verschoben.</p>
<p><b>Layout → Kollisionsprüfung beschleunigen</b> nutzt die Positionen der Personenboxen
und bereits belegten Linien, um je Abschnitt nur Hindernisse innerhalb des relevanten
Abstands zu prüfen. Die Routensuche verwendet dieselben Kollisionsregeln. Das Projekt
speichert die Option. Bei neuen Projekten sind alle vier Optionen im Layout-Menü aktiviert.</p>
<p>Grafik → Darstellung… enthält Knotendurchmesser, Farben und Dicken von Kinder-
und Partnerkanten, die MRCA-Farbe, Boxfüllfarben und die Personenskalierung.
Unter <b>Boxfüllung der MRCA-Personen</b> wird die Füllung der ausgewählten gemeinsamen
Vorfahren eingestellt, nicht sämtlicher Verbindungspersonen. Die Reihenfolge ist:
Startpersonenfarbe, MRCA-Boxfarbe, Geschlechtsfarbe. Das gilt auch für ausgewählte
ältere Verbindungen und gemeinsame Vorfahren aller Startpersonen. Verbindungsgrafiken
und Heiratskreise übernehmen die Farbe ihrer ausgewiesenen gemeinsamen Vorfahren.
Ohne MRCA-Berechnung werden gewöhnliche Vorfahren nicht pauschal als MRCA markiert.
Die Farbe wird im Projekt gespeichert und in Vorschau, SVG und PDF gemeinsam verwendet.
F/M folgen dem GEDCOM-Geschlecht, auch ohne Heiratseintrag.</p>
<p>Vorschau, SVG und PDF verwenden dieselben sichtbaren Routensegmente.
PDF speichert die vollständige Grafik auf einer entsprechend großen einzelnen Seite.
Für Papierausdruck kann eine Skalierung im Druckprogramm nötig sein.</p>

<h2 id="debug">12. Diagnose und Fehleranalyse</h2>
<p>Layout → Debuginfo / Operationsprotokoll öffnet nach der Berechnung die aktiven
Regeln, Personenzahlen pro Berechnungsschritt und die Herkunft jeder Person.
Die Layoutvorschau ergänzt Boxen, geometrische Routen, sichtbare Segmente und Hinweise.
Die Routingdauer zeigt die Summe und die Einzelzeiten aller Routingversuche ohne Personenplatzierung.
Interne Suchkontexte können viel größer als die tatsächliche Auswahl sein.</p>
<p>Ein Klick auf ein Routensegment nennt Kanten-IDs, Personen, Familie, Elternrolle,
Provenienz, Boxkoordinaten, die vollständige Kantenroute und zugehörige Familienknoten.
Mehrere Kanten-IDs auf einem Segment können einen bewusst gemeinsam gezeichneten
Familienabschnitt beschreiben. Für Fehlerberichte sind dieses Protokoll und ein
markierter Screenshot besonders aussagekräftig.</p>

<h2 id="storage">13. Projekte, Sicherungen, Sprache und alte Seitenlinieneinstellungen</h2>
<p>Hilfe → Sprache / Language bietet Deutsch und Englisch als gegenseitig ausschließende Auswahl. Die Sprache wird lokal gespeichert. Oberfläche, Meldungen und beide Hilfevarianten wechseln gemeinsam. Namen, Orte, Notizen und andere GEDCOM-Inhalte werden nicht übersetzt.</p>
<p>Projekte archivieren die importierte GEDCOM-Quelle und speichern unter anderem
Startpersonen, individuelle Regeln, Geschwister- und Partnerregeln, MRCA-Auswahl,
maximales Limit und Grafikeinstellungen. Die normale Datenquelle wird durch
Berechnung und Layout nicht umgeschrieben. Datei bietet Neues Projekt, Projekt öffnen,
Letztes Projekt laden, Projekt speichern, Projekt jetzt sichern, Sicherungsordner,
Quelldateiprüfung und Wiederherstellung aus einer Sicherung.</p>
<p>Eine aktualisierte Quelldatei wird über GEDCOM-Quelle prüfen / aktualisieren…
verglichen und als neue Projektquelle übernommen. Prüfe anschließend Personen-IDs
und Regeln. Personen-IDs müssen zu der jeweils verwendeten GEDCOM passen.</p>
<p>Verbindende Seitenlinien wurde mit MRCA zusammengeführt. Es gibt keine Aktivierung
mehr je Startperson. Wenn ein altes Projekt ausschließlich aktive Seitenlinien
enthält, wird daraus MRCA = Alle mit dem früheren Seitenlinien-Limit als maximalem
Limit. War MRCA bereits aktiv, bleiben seine bisherigen Auswahloptionen maßgeblich.
Die alte Auswahl pro Person wird in beiden Fällen durch den Vergleich aller
Personenpaare ersetzt. Beim ersten Laden solcher Einstellungen erscheint ein Hinweis.</p>
<p>Die separate Funktion <b>Verbindungen der Startpersonen anzeigen</b> nimmt alle Kanten
auf, die auf einem zulässigen Weg zwischen zwei Startpersonen liegen. Ein Weg darf
hinauf zu Vorfahren und danach hinunter zu Nachfahren führen. Der Wechsel über ein
gemeinsames Kind zurück zu dessen anderem Elternteil zählt nur, wenn dieses Kind selbst
eine Startperson ist. Die direkte Partnerschaft zählt dann als eigener Übergang,
wenn die Brückenoption aktiv ist. Jeder Weg besucht jede Person höchstens einmal. Die
MRCA-Grenzen gelten nur für MRCA. Das Routenpunktelimit gilt für jeden einzelnen Weg,
auch wenn es zwischen denselben Startpersonen weitere, kürzere Wege gibt.
Die Brückenoption und das Routenpunktelimit sind bei aktiver Verbindungssuche verfügbar.
Diese Einstellungen werden im Projekt gespeichert.</p>
<p>Nach dem Speichern ist das Projekt auf die neue gemeinsame MRCA-Einstellung umgestellt.
Die eingeblendete Verbindungsliste im Personenfeld ist eine Arbeitsansicht und wird
bei Auswahlwechsel frisch aus der importierten Abstammung ermittelt.</p>
"""


EASY += """
<h2 id="analysis">9. Ahnenimplex, Verwandtenpartnerschaften und Heiratskreise</h2>
<p>Im Frame Markierte Startperson – Beziehungen gibt es fünf Reiter. Beziehungen bleibt
wie bisher. Die drei Analyse-Reiter gehören zur gerade markierten Startperson und
untersuchen die geladene GEDCOM-Abstammung unabhängig von den Netzwerkregeln.</p>
<table><tr><th>Reiter</th><th>Welche Frage beantwortet er?</th></tr>
<tr><td>Ahnenimplex</td><td>Welche Vorfahren kommen über mehrere Wege vor, und wie viele Ahnenplätze belegen sie?</td></tr>
<tr><td>Verwandtenpartnerschaften</td><td>Welche dokumentierten Partnerpaare sind biologisch miteinander verwandt?</td></tr>
<tr><td>Heiratskreise</td><td>Über welche gemeinsamen Vorfahren und getrennten Zweige sind diese Partner verbunden?</td></tr></table>
<p>Die Tooltips auf den Reiterüberschriften und im Inhalt erklären jeweils genau diese
Ansicht. Auch Untersuchen, Vorfahrentiefe und Status haben passende Hinweise.
Untersuchen bereitet die jeweilige Liste vor; eine Grafik wird erst über Wege anzeigen
oder Kreis anzeigen erzeugt.</p>
<ul><li><a name="implex"></a><b>Ahnenimplex:</b> listet Vorfahren, die über mehrere Abstammungswege vorkommen.
Eine Ahnenposition ist ein Platz in der Abstammung: zwei Eltern, vier Großeltern,
acht Urgroßeltern. Dieselbe Person kann mehrere Plätze belegen. Die Generationstabelle
trennt mögliche Positionen, bekannte Positionen, verschiedene Personen, Wiederholungen
und unbekannte Positionen. Fehlende Forschung ist kein nachgewiesener Ahnenimplex.</li>
<li><a name="related-partners"></a><b>Verwandtenpartnerschaften:</b> zeigt biologisch verwandte Partnerpaare innerhalb
der Abstammung sowie eigene verwandte Partner. Eine Partnerschaft zählt auch ohne
Heiratseintrag. Die Paare sind nach dem Geburts- oder Taufjahr des jüngeren Partners
sortiert, jüngste zuerst; unbekannte Jahre stehen am Ende. <b>DNA-Gleichheit der Ehe / %</b>
vergleicht die beiden Partner der Zeile. Verbindungen ermitteln führt zur passenden Heiratskreis-Liste.</li>
<li><a name="marriage-loops"></a><b>Heiratskreise:</b> Partnerpaar aufklappen, um seine Verbindungen untersuchen zu lassen.
Die Spalte <b>DNA-Gleichheit Ehe / %</b> zeigt den Stammbaumwert für das Startpaar und für
jedes Vorfahrenpaar in der jeweiligen Zeile. <b>F / %</b> gehört zu den einzelnen Personen.
Mit <b>Übernahme aus aktuellem Heiratskreis</b> unter Vorfahren/Verbindungswege kannst du
den markierten Kreis als Grundlage für <b>Ahnen-Netzwerk berechnen</b> verwenden.
Einen untergeordneten Eintrag auswählen und Kreis anzeigen anklicken. Erst jetzt entsteht
seine Grafik direkt im Frame. Zurück zur Liste, Vorheriger/Nächster Kreis und Großansicht
helfen beim Durchgehen. Die Großansicht bietet SVG und PDF.</li></ul>
<p>Die eigene Vorfahrentiefe gilt nur für diese Analyse. Alle untersucht die erreichbare
Abstammung. Die Listen werden im Hintergrund berechnet und sind abbrechbar. Ein Abbruch
bedeutet nicht, dass keine Treffer existieren. Ergebnisse und fertige Grafiken werden
während der Sitzung zwischengespeichert. Jede Vorfahrengruppe zeigt einen exemplarischen,
geprüften Verbindungsweg. Bei sehr vielen Wegen zu einem Mehrfachvorfahren wird ein
gekennzeichneter Auszug von höchstens 100 Wegen geladen. Wege als Liste zeigt diese Wege
mit Lebensjahren und Kekulé-Nummern. Ein Doppelklick auf einen Mehrfachvorfahren oder ein
Klick auf eine Grafikbox öffnet Personendetails. In den Lebensdaten steht ~ für ein
bekanntes Taufjahr, wenn kein Geburtsjahr vorhanden ist.</p>
"""

COMPLEX += """
<h2 id="analysis">14. Getrennte Ahnenanalyse für die markierte Startperson</h2>
<p>Die Reiter Ahnenimplex, Verwandtenpartnerschaften und Heiratskreise sind Leseansichten
auf der importierten biologischen Abstammung. Individuelle Startregeln, MRCA-Filter,
Geschwister- und Partnerergänzungen des Hauptnetzwerks bestimmen diese Analyse nicht.
Eine eigene Vorfahrentiefe wird zwischen den Analyse-Reitern synchronisiert, verändert
aber weder Projekteinstellungen noch die Personenauswahl des Hauptnetzwerks.</p>
<h3>Die drei Betrachtungen und ihre Tooltips</h3>
<p>Ahnenimplex betrifft einzelne Vorfahren, die mehrere Positionen in der Abstammung
belegen. Verwandtenpartnerschaften betrachtet dokumentierte Paare mit gemeinsamer
biologischer Abstammung. Heiratskreise betrachtet die konkreten Wege zwischen einem
solchen Paar und seinen gemeinsamen Vorfahren. Dass zwei Personen gemeinsame Vorfahren
haben, ist ohne ihre dokumentierte Partnerschaft noch kein Heiratskreis dieses Paars.</p>
<p>Jeder Reiter hat eine eigene Begriffs- und Bedienerklärung auf seiner Überschrift
und im Seiteninhalt. Untersuchen erklärt je Ansicht die Zählung, die Paarliste oder die
Vorbereitung der Kreissuche. Vorfahrentiefe und Status erläutern jeweils ihren Bezug zur
aktuellen Auswertung. Feldbezogene Hinweise auf Tabellen, Spalten und Buttons ergänzen
diese Erklärungen; die allgemeine Beziehungsbeschreibung wird nicht auf die Analysen vererbt.</p>
<h3 id="implex">Ahnenimplex – Ahnenpositionen und Forschungslücken</h3>
<p>Für jede Generation werden die besetzten Abstammungspositionen durch Weitergabe ihrer
Anzahlen an die biologischen Eltern gezählt. Mehrere Wege zu derselben GEDCOM-ID zählen
mehrere Positionen. Doppelte FAM-Datensätze derselben biologischen Verbindung werden nicht
mehrfach gezählt. Bekannte Positionen minus verschiedene Personen ergeben die zusätzlichen
Belegungen; mögliche Positionen minus bekannte Positionen ergeben Forschungslücken.
Die theoretische Anzahl ist 2 hoch Generation. Eine Person wird auch als Mehrfachvorfahr
geführt, wenn sie über verschiedene Wege in unterschiedlichen Generationen vorkommt.</p>
<p>Alle zählt bis zum Ende der erreichbaren Abstammung. Ein endliches Limit zählt Positionen
nur bis zu dieser Weglänge; leere Generationen innerhalb des Limits zeigen die unbekannten
Positionen. Für Partneranalysen begrenzt das Limit den erreichbaren Ahnenbereich nach
kürzester Entfernung zur Startperson. Ein Kreis kann innerhalb dieses Bereichs ungleich
lange Zweige haben. Eigene Partner werden mit ihrem entsprechend begrenzten Ahnenbereich
untersucht. Adoptiv- und Pflegeverbindungen zählen nicht als biologische Abstammung.
Ein Abstammungszyklus erzeugt eine erklärende Fehlermeldung statt unbegrenzter Zählung.</p>
<h3 id="related-partners">Verwandtenpartnerschaften</h3>
<p>Berücksichtigt werden dokumentierte Partnerpaare, deren beide Personen in der
untersuchten Abstammung liegen, sowie eigene Partnerschaften der Startperson.
Ein Heiratseintrag ist nicht erforderlich. Mehrere Familiennummern desselben Paars
werden zusammengefasst. Die Paarzeile nennt die nächste ermittelte biologische Beziehung
und die aus allen GEDCOM-Linien berechnete DNA-Gleichheit des Paars.</p>
<h3 id="marriage-loops">Heiratskreise</h3>
<p>Erst beim Aufklappen eines Paars werden konkrete Kreise ermittelt. Für einen gemeinsamen
Vorfahren wird geprüft, ob zwei Abstammungswege existieren, die unterhalb dieses Vorfahren
keine Person gemeinsam haben. Gemeinsame obere Elternfortsetzungen eines bereits
zusammengeführten Zweigs zählen dadurch nicht erneut. Ein weiter zurückliegender Vorfahr
kann dennoch eine eigene Verbindung ergeben, wenn ein anderer getrennt verlaufender Zweig
existiert; bloße kürzeste Wege könnten diesen Fall verdecken.</p>
<p>Pro gemeinsamer Vorfahrengruppe wird ein exemplarisches gültiges Wegepaar gespeichert.
Ein als Partnerpaar dokumentiertes gemeinsames Elternpaar wird zusammengefasst, wenn
seine unteren Zweige übereinstimmen. Dies ist keine vollständige Aufzählung aller denkbaren
Wegkombinationen bei starkem Ahnenimplex. Der unterstrichene Grad eines Eintrags wird aus
seinen beiden tatsächlichen Zweigen ermittelt und kann vom Grad der Paarzeile abweichen.</p>
<p>Die DNA-Gleichheit eines Paars berücksichtigt alle biologischen Linien im GEDCOM,
auch solche außerhalb der gewählten Anzeigetiefe. Die Hälfte dieses Werts entspricht
dem erwarteten F eines gemeinsamen Kindes. Bei einem einzelnen gemeinsamen Vorfahren
bleibt die DNA-Spalte leer. Ein nicht berechenbarer Paarwert steht als n/a.</p>
<h3>Grafiken, Grenzen und Zwischenspeicherung</h3>
<p>Eine Grafik entsteht nur durch Wege anzeigen oder Kreis anzeigen. Sie enthält nur die
verifizierten biologischen Pfade und dokumentierte Partnerschaften zwischen enthaltenen
Personen. Die bestehenden Farben, Linienbreiten, Boxfüllungen und Knotenpunktgrößen werden
übernommen; die Hauptnetzwerk-MRCA-Hervorhebung wird nicht auf diese Analyse übertragen.
Die eingebettete Ansicht unterstützt Zoom und Verschieben. Großansicht verwendet die
bereits fertige Geometrie und ermöglicht den einseitigen PDF- und SVG-Export.</p>
<p>Für <b>Übernahme aus aktuellem Heiratskreis</b> markiere einen Eintrag unter dem
Partnerpaar oder öffne dessen Kreisgrafik. Das Partnerpaar wird zur Startauswahl.
Die gemeinsamen Vorfahren, die konkreten Abstammungswege und die sichtbaren
Partnerschaften des Kreises bilden den festen Kern für <b>Ahnen-Netzwerk berechnen</b>.
Weitere Regeln kannst du danach ergänzen. <b>Übernahme aufheben</b> stellt die vorherige
Startauswahl und die früheren Berechnungsregeln wieder her.</p>
<p>Mehrfachvorfahren-Wege werden erst auf Klick ermittelt, zielgerichtet und auf höchstens
100 angezeigte Wege begrenzt. Sind weitere vorhanden, erscheint eine Auszugsmeldung.
Die statistischen Anzahlen bleiben vollständig. Wege als Liste zeigt die geladenen
Wege mit Kekulé-Nummern, soweit die Elternrollen eindeutig sind. Es werden keine
unbekannten Jahreszahlen ergänzt; ~ bezeichnet ein vorhandenes Taufjahr.</p>
<p>Analyse und Routing laufen in getrennten Prozessen und lassen sich abbrechen. Die
Abbruchanforderung bleibt nach einem Klick bestehen und wird zusätzlich alle 100 ms
geprüft. Ein Abbruch oder eine unvollständige Tiefensuche wird nicht als vollständiger
Negativbefund ausgegeben. Fertige Listen und Grafiken bleiben verfügbar. Ergebnisse,
Auswahl, Scrollposition und Grafikzoom werden je Startperson und Tiefe während der
Sitzung bewahrt. Eine andere GEDCOM-Datei verwirft diese Zwischenspeicher.</p>
"""

EASY = EASY.replace('<a href="#project">Projekte</a>', '<a href="#project">Projekte</a> · <a href="#analysis">Analysen</a>', 1)
COMPLEX = COMPLEX.replace('<a href="#debug">Diagnose</a>', '<a href="#debug">Diagnose</a> · <a href="#analysis">Analysen</a>', 1)

_LEGAL_HELP = """
<h2 id="legal">Lizenz und Kontakt</h2>
<p>Unter <b>Hilfe → Impressum und Lizenzen…</b> stehen Kontaktangaben,
die Projektlizenz und Hinweise auf Drittkomponenten. Programmcode und eigene Dokumentation
stehen unter der <b>MIT-Lizenz</b>, Copyright © 2026 Heiko Plaas.
Der vollständige englische Lizenztext wird aus der mitgelieferten Datei LICENSE angezeigt
und ist auch ohne Internet lesbar. Bei Weitergabe von Kopien oder wesentlichen Teilen
müssen Copyright- und Lizenzhinweis erhalten bleiben. Eine sichtbare Namensnennung in
jeder Benutzeroberfläche wird nicht zusätzlich verlangt.</p>
<p>Python, PySide6/Qt und Graphviz behalten ihre eigenen Lizenzen. Importierte GEDCOM-Dateien,
Personendaten, fremde Medien und private Projekte werden durch diese Projektlizenz nicht
freigegeben. Nicht vollständig hinterlegte Anbieterangaben sind als Entwurf gekennzeichnet;
der Lizenzteil ist unabhängig davon nutzbar. Es werden keine Adressen aus dem Stammbaum übernommen.</p>
"""
EASY += _LEGAL_HELP
COMPLEX += _LEGAL_HELP

_RELATIVE_SEARCH_PARTNERS = """
<p>Die voreingestellte <b>Listenansicht</b> zeigt eine Tabellenzeile pro Treffer. Ziehe
am Rand einer Spaltenüberschrift, um die Breite zu ändern. Klicke auf eine Überschrift,
um auf- oder absteigend zu sortieren. Fehlende Werte stehen zuletzt.
<b>Inhalte kopieren</b> kopiert in der Listenansicht die ganze Tabelle mit Überschriften
und Tabulatoren. Füge sie in Excel oder LibreOffice Calc ein. Wähle Tabulator als
Spaltentrenner, falls das Programm danach fragt. Bei mehreren Beziehungen stehen
die Angaben zusammen in einer Zelle. Grafiklinks werden weggelassen.</p>
<p><b>Öffnen als neues Fenster</b> zeigt die aktuelle Text- oder Listenansicht in einem
maximierbaren Fenster. Über den Treffern stehen die Bezugsperson mit ihren bekannten Lebensjahren,
die gesuchte Verwandtschaft, der Generationsbereich, der Grad bei Seitenverwandten und die Optionen
für beide Geschlechter und Ehepartner. Kopieren, Grafiklinks, Spaltenbreiten und Sortierung
funktionieren auch dort.
Beide Ansichten teilen die Sortierreihenfolge. Die Spaltenbreiten lassen sich je Fenster einstellen.</p>
<p>Mit <b>Ehepartner anzeigen</b> stehen die im GEDCOM eingetragenen Partner rechts
neben dem jeweiligen Treffer, auch wenn kein Heiratseintrag vorliegt.
<b>DNA-Gleichheit berechnen</b> blendet die DNA-Werte der Treffer und ihrer
eingeblendeten Partner zur Bezugsperson ein. <b>DNA-Gleichheit der Ehe / %</b> vergleicht
den Treffer mit jedem seiner Partner. Ohne Partner steht dort ein Strich.</p>
<p>Die Partnerspalte zeigt ihre nächste biologische Verwandtschaft zur markierten Bezugsperson, auch wenn sie
außerhalb der gesuchten Grade liegt. Wenn ein Weg ermittelt wird, lässt er sich als Grafik
öffnen. Die Optionen für DNA-Gleichheit und Inzuchtkoeffizient gelten auch für die Partner.
Die Listenansicht hat eigene Partnerspalten für Name, Verwandtschaft, DNA und F.
Bei mehreren Partnern stehen die Werte in der gleichen Reihenfolge untereinander. Für die
Sortierung der Partnerspalten ist der erste angezeigte Partner maßgeblich.
<b>n/a</b> kennzeichnet einen nicht berechenbaren F-Wert. Die Trefferzahl bezieht sich auf die gesuchten Personen.</p>
"""
_RELATIVE_SEARCH_EASY = """
<h2 id="relatives">Verwandtensuche</h2>
<p>Markiere rechts eine Startperson und öffne links den Reiter <b>Verwandtensuche</b>.
Wähle die Verwandtschaft und drücke <b>Berechnen</b>. Gesucht wird im gesamten
geladenen GEDCOM, unabhängig von den Regeln für das Ahnen-Netzwerk.</p>
<p><b>Generationsstufe</b> und <b>Grad</b> sind getrennt: Bei Opa wählst du Opa,
Uropa, Urur-Opa usw.; bei Onkel Onkel, Großonkel, Urgroßonkel usw. Der Grad bestimmt
dagegen die seitliche Verwandtschaft. Ein Onkel 2. Grades ist ein Cousin eines
Elternteils. Bei Eltern, Großeltern und Kindern ist das Gradfeld ausgegraut.</p>
<p><b>Beide anzeigen</b> ergänzt etwa Oma zu Opa oder Tante zu Onkel. Für
<b>Cousin/Cousine</b> wird dieselbe Generation gesucht. Mit <b>Bereich</b> kannst du
z. B. <b>von Grad 4 bis Grad 6</b> suchen. In der Zeile <b>Generationsstufe</b> gibt
es einen eigenen <b>Bereich</b>, etwa von Opa bis Urur-Opa. Beide Grenzen zählen mit.</p>
<p>Jede gefundene Person steht einmal in der Liste, mit Namen, Geburts-/Tauf- und
Sterbejahr, soweit bekannt. <b>Grafik anzeigen</b> zeichnet den passenden Weg erst
auf Klick. Bei mehreren passenden Graden gibt es mehrere Grafiklinks. Zurück zur
Trefferliste erhält die Liste. Große Ansicht bietet SVG/PDF-Export. Die Suche ist
abbrechbar und verändert weder Startpersonen noch Netzwerkregeln.</p>
<p>Mit <b>Sortierung nach</b> ordnest du die fertige Liste nach jüngstem Grad,
Nachname, Vorname oder Geburtsjahr. Bei mehreren Graden zählt der niedrigste.
Geburtsjahre stehen aufsteigend. Fehlende Jahre stehen am Ende, nach Nachname sortiert.
Berechnete Werte lassen sich nach <b>DNA-Gleichheit</b> oder <b>F-Coeff.</b> sortieren,
höchste zuerst. Fehlende Werte stehen am Ende.</p>
<p><b>DNA-Gleichheit berechnen</b> zeigt je Person den erwarteten autosomalen
Verwandtschaftswert aus dem Stammbaum. Weitere biologische Linien können den Wert
erhöhen, auch außerhalb der gesuchten Grade. Der tatsächlich geerbte Anteil kann abweichen.</p>
"""
_RELATIVE_SEARCH_COMPLEX = """
<h2 id="relatives">Verwandtensuche: Suchraum, Generationen und Grade</h2>
<p>Die Sortierung verändert die Anzeige sofort. <b>Jüngster Grad</b> verwendet je
Person den kleinsten gefundenen Grad. <b>Geburtsjahr</b> verwendet das dokumentierte
Geburtsjahr. Fehlende oder mehrdeutige Jahre stehen zuletzt, alphabetisch nach Nachname.</p>
<p>Nach der DNA-Berechnung steht <b>DNA-Gleichheit</b> als Sortierung zur Verfügung.
Die höchsten angezeigten Werte stehen zuerst, unberechenbare Werte zuletzt.
Gekennzeichnete Teilwerte werden nach ihrem berechneten Zahlenwert einsortiert.</p>
<p><b>DNA-Gleichheit berechnen</b> ermittelt im Hintergrund den autosomalen additiven
Verwandtschaftskoeffizienten zwischen der Bezugsperson und jedem Treffer. Angezeigt
wird der doppelte Kinship-Koeffizient in Prozent. Er wird rekursiv über die
biologischen Eltern beider Personen berechnet. Die Berechnung verwendet die
gesamte dokumentierte Abstammung, auch ältere und zusätzliche mütterliche oder
väterliche Pfade. Gemeinsame obere Fortsetzungen werden nicht als neue Verbindung
addiert. Verwandtschaft der Eltern untereinander wird mitgerechnet.</p>
<p>Fehlende Eltern werden als voneinander unabhängige Stammeltern behandelt.
Bei widersprüchlichen biologischen Elternangaben wird der betroffene Anschluss
ausgelassen und der Wert als Teilwert aus eindeutigen Linien gekennzeichnet.
Die Werte sind Stammbaumerwartungen. Bei starkem Ahnenverlust kann der
additive Koeffizient über 100 % liegen. Die Methode ist in
<a href="https://doi.org/10.1186/s12711-015-0108-6">García-Cortés (2015), Gleichung 1</a> beschrieben.</p>
<p>Der Reiter verwendet ausschließlich die rechts markierte Startperson als Bezug
und sucht biologische Verwandte im gesamten importierten GEDCOM. Andere ausgewählte
Startpersonen, MRCA-Optionen und Netzwerkregeln begrenzen diese Suche nicht. Ein
Wechsel der Bezugsperson oder der Suchparameter verwirft veraltete Treffer; eine
neue Berechnung erfolgt erst auf Klick. Die Suchauswahl ist eine eigenständige Ansicht.</p>
<p><b>Verwandtschaft</b>: Opa, Oma, Vater, Mutter, Sohn, Tochter, Onkel, Tante,
Nichte, Neffe, Cousin und Cousine. <b>Beide anzeigen</b> berücksichtigt das jeweils
männliche und weibliche Gegenstück. Unbekanntes Geschlecht wird keiner Kategorie
zugeordnet. Angeheiratete, Adoptiv- und Pflegeverbindungen erzeugen keine biologischen
Treffer. Halbverwandte können über einen gemeinsamen biologischen Elternteil passen.</p>
<p><b>Generationsstufe</b> verändert den Generationenabstand, nicht den Cousin-Grad:
Opa → Uropa → Urur-Opa → 3x ur-Opa; Onkel → Großonkel → Urgroßonkel usw.
Bei Sohn/Tochter folgen Enkel und Urenkel. Bis zu 15 zusätzliche Stufen sind
auswählbar. Bei Cousin/Cousine ist das Feld deaktiviert: Diese Auswahl meint hier
dieselbe Generation. Verbindungen mit Generationenversatz werden über Onkel/Tante
beziehungsweise Neffe/Nichte gesucht.</p>
<p><b>Grad</b> ist der Cousin- beziehungsweise deutsche Onkel-/Neffen-Grad und kein
juristischer Verwandtschaftsgrad nach Zahl aller Verbindungsschritte. Cousin 1. Grades
teilt Großeltern; Onkel 1. Grades ist ein Geschwister eines Elternteils; Onkel 2. Grades
ist ein Cousin 1. Grades eines Elternteils. Grad und Generationsstufe lassen sich bei
Onkel/Tante und Neffe/Nichte unabhängig kombinieren. Bei direkter Vorfahren- und
Nachfahrenlinie sind Grad und Bereich deaktiviert. Grade 1 bis 30 sind wählbar.</p>
<p><b>Bereich</b> aktiviert in der jeweiligen Zeile <b>bis Grad</b> oder <b>bis Stufe</b>.
Beide Grenzen zählen mit. Die obere Grenze kann nicht unter der unteren liegen.
Ohne Bereich gilt in der jeweiligen Zeile nur der gewählte Wert. Sind beide Bereiche
aktiv, prüft die Suche bei Onkel/Tante und Neffe/Nichte jede gewählte Kombination.</p>
<p>Die Suche verlangt passende tatsächliche biologische Pfade mit den vorgegebenen
Abständen. Beide Zweige dürfen unterhalb des gemeinsamen Vorfahren keine Person
gemeinsam haben. Dadurch zählen bloße ältere Fortsetzungen eines bereits gemeinsamen
Zweigs nicht zusätzlich. Andere unabhängige Wege können dieselbe Person bei weiteren
Graden oder Generationsstufen qualifizieren, auch wenn eine nähere Beziehung existiert.
Pro Person und Kombination aus Grad und Generationsstufe wird ein passender Beispielweg gespeichert.</p>
<p>Die Treffer sind nach Person zusammengefasst. Namen und Lebensjahre bleiben
GEDCOM-Inhalte; bei fehlendem Geburtsjahr wird ein bekanntes Taufjahr mit ~ angezeigt.
Jede passende Beziehung ist unterstrichen und hat einen eigenen Grafiklink. Das Diagramm
verwendet exakt den gespeicherten Weg, gruppiert geeignete gemeinsame Elternpaare und
ergänzt keine weiteren Ahnen. Es entsteht erst auf Klick; Layout-Abbruch, große Ansicht,
Personendetails und SVG-/einseitiger PDF-Export funktionieren wie in den anderen Ansichten.</p>
<p>Die Berechnung läuft in einem getrennten, abbrechbaren Prozess. Abbruch wird
gespeichert; verspätete Ergebnisse einer alten Anfrage werden ignoriert. Keine Treffer
ist ein reguläres Ergebnis. Ein biologischer Abstammungskreis wird als Datenfehler
gemeldet. Netzwerkregeln, GEDCOM-Daten und die Startpersonenliste bleiben unverändert.</p>
"""
EASY += _RELATIVE_SEARCH_EASY + _RELATIVE_SEARCH_PARTNERS
COMPLEX += _RELATIVE_SEARCH_COMPLEX + _RELATIVE_SEARCH_PARTNERS

EASY += """
<h2 id="groups">Globale Gruppensuche</h2>
<p>In <b>Personensuche</b> wechselst du zwischen den Reitern <b>Einzelpersonen</b> und
<b>Gruppensuche</b>. Im zweiten Reiter suchst du unabhängig von Startpersonen
nach Personengruppen. Wähle den Geburtszeitraum und <b>Alle</b>, <b>Cousins / Cousinen</b>
oder <b>Onkel / Neffe</b>. Letzteres schließt Tante und Nichte ein.</p>
<p>Bei Cousins und Onkel/Neffe kannst du einen Grad oder mit <b>Bereich</b> beispielsweise
Grad 3 bis 5 gleichzeitig suchen. Beide Grenzen sind eingeschlossen. Onkel/Neffe meint
eine Generation Versatz; Grad 2 entspricht einem Cousin eines Elternteils.</p>
<p><b>Alle untereinander verwandt</b>: Jedes Paar innerhalb einer Gruppe muss zur Auswahl
passen. Ohne Häkchen genügen Verbindungsketten. Bei <b>Alle</b> erzeugt
<b>Nur Blutsverwandte</b> biologisch verbundene Gruppen; ohne dieses Häkchen werden alle
Personen des Zeitraums gemeinsam aufgelistet, auch ohne Verwandtschaft.</p>
<p><b>Geschwister als Gruppe</b> fasst gleich angebundene Geschwister zusammen.
Vier Geschwister auf jeder Cousin-Seite ergeben dann eine Cousin-Gruppe mit acht Personen
statt vieler Zweiergruppen. Die Geschwister einer Seite müssen untereinander keine Cousins
sein. Geburtszeitraum und gewünschter Grad zwischen den Seiten gelten weiterhin.</p>
<p><b>Berechnen</b> startet die abbrechbare Suche. Klappe Gruppen auf und doppelklicke
auf Personen für ihre Details. Personen ohne passende Verbindung stehen separat.
Der Zeitraum betrifft nur die Mitglieder, nicht die älteren Verbindungsahnen.
Namensfilter, Startpersonen und Hauptnetzwerkregeln bleiben davon unabhängig.</p>
<p>Hinter jeder gefundenen Gruppe steht <b>Als Startpersonen übernehmen</b>.
Ein Klick ergänzt alle Mitglieder dieser Gruppe. Bereits ausgewählte Personen werden
nicht doppelt eingefügt und behalten ihre Regeln. Anschließend kannst du die Regeln
rechts einstellen und <b>Ahnen-Netzwerk Berechnen</b> drücken.
Beim Wechsel zwischen den Suchreitern bleiben Suchfelder und Ergebnisse erhalten.</p>
"""
COMPLEX += """
<h2 id="groups">Globale Gruppensuche: Zeitfenster und Gruppenbildung</h2>
<p><b>Personensuche</b> enthält die Reiter <b>Einzelpersonen</b> und <b>Gruppensuche</b>.
Die Suche benötigt keine Startpersonen und übernimmt keine Namens-, Notiz- oder sonstigen
Suchfilter des Einzelpersonen-Reiters. Die Kriterien und Ergebnisse bleiben bei einem
Reiterwechsel erhalten. Die Kriterien gelten bis zum Schließen der Anwendung, werden jedoch
nicht als Netzwerkregeln oder Projektzustand gespeichert.</p>
<p>Nur Personen mit einem eingetragenen eindeutigen Geburtsjahr innerhalb der einschließlich
geltenden Grenzen werden Gruppenmitglieder. Taufdaten, fehlende Jahre, Datumsintervalle,
offene Grenzen wie BEF/AFT und doppelte Jahre werden ausgelassen. Ein eingetragenes ABT-,
CAL- oder EST-Jahr wird als Jahreswert verwendet; die Suche schätzt selbst keine Jahre.
Für Verbindungen dürfen biologische Vorfahren außerhalb des Zeitfensters benutzt werden.
Ausgeschlossene Personen und nicht biologische Eltern-Kind-Beziehungen werden nicht verwendet.</p>
<p>Bei <b>Alle</b> mit <b>Nur Blutsverwandte</b> passt ein Paar bei direkter biologischer
Abstammung oder mindestens einem gemeinsamen biologischen Vorfahren. Partner allein sind
keine Blutsverwandten. Ohne dieses Häkchen entsteht eine gemeinsame Liste sämtlicher Personen
des Zeitraums. In den beiden speziellen Modi ist die biologische Prüfung immer aktiv.</p>
<p><b>Cousins / Cousinen</b> Grad d verlangt zwei Zweige mit je d+1 Elternschritten.
<b>Onkel / Neffe</b> verlangt d beziehungsweise d+1 Schritte, unabhängig von Geschlecht
und Richtung. Es geht um genau eine Generation Versatz, nicht um Großonkel-Stufen.
Die beiden Zweige dürfen unterhalb des gemeinsamen Vorfahren keine Person teilen:
Bloße ältere Fortsetzungen derselben Verbindung erzeugen keine höheren Grade.
Unabhängige weitere Wege können einen anderen Grad erfüllen. Bei <b>Bereich</b> gilt
mindestens einer der Grade einschließlich der beiden Grenzen, maximal Grad 30.
Jedes passende Personenpaar zählt nur einmal, unabhängig von der Anzahl seiner Wege.</p>
<p>Ohne <b>Alle untereinander verwandt</b> werden zusammenhängende Gruppen gebildet:
A–B und B–C können eine Gruppe ergeben, auch wenn A–C nicht passt. Mit Häkchen wird jede
maximale Gruppe ausgegeben, in der <em>jedes</em> Paar passt. Solche Gruppen können sich
überschneiden; ein einzelner gemeinsamer MRCA aller Mitglieder wird nicht verlangt.
Einzelpersonen ohne passende Verbindung stehen separat. Die Gruppensuche ist weder
eine vollständige Verbindungsmatrix noch eine automatische Änderung der Startpersonenliste.</p>
<p><b>Als Startpersonen übernehmen</b> steht direkt hinter jeder gefundenen Gruppe.
Die Übernahme ergänzt alle Mitglieder in einem Schritt und lässt andere Startpersonen
sowie ihre individuellen Regeln unverändert. Duplikate – auch aus überschneidenden
Gruppen – werden übersprungen. Neue Mitglieder erhalten die normalen Standardregeln
(keine Vorfahren und keine Nachfahren). Die Anzahl neu hinzugefügter und bereits vorhandener
Mitglieder wird angezeigt. Die Hauptnetzwerkberechnung startet nicht automatisch;
dafür gilt weiterhin <b>Ahnen-Netzwerk Berechnen</b>. Eine reine Auswahl einer
Ergebniszeile oder ein Doppelklick für Personendetails übernimmt keine ganze Gruppe.</p>
<p><b>Geschwister als Gruppe</b> ist standardmäßig ausgeschaltet. Aktiv werden
Geschwister mit derselben belegten biologischen Elternzuordnung und denselben passenden
Verbindungen außerhalb ihres Geschwisterzweigs vor der Gruppenbildung als Einheit
behandelt. Dadurch entsteht bei vier Geschwistern auf jeder Cousin-Seite eine Gruppe
mit acht Personen statt 16 Zweierkombinationen. Mit <b>Alle untereinander verwandt</b>
müssen die Beziehungen zwischen den Einheiten zum gewählten Grad passen; innerhalb
einer Geschwistereinheit ist diese Bedingung aufgehoben. Eine nur für einen Geschwisterteil
passende Verbindung wird nicht auf alle anderen übertragen. Halbgeschwister mit abweichender
Elternzuordnung und Personen ohne belegte Eltern werden nicht pauschal zusammengelegt.
Es werden keine zusätzlichen Personen außerhalb des Geburtszeitraums ergänzt. Bei der
reinen Gesamtliste (Alle ohne Nur Blutsverwandte) ist die Checkbox deaktiviert.</p>
<p>Die Berechnung läuft in einem getrennten, abbrechbaren Prozess. Ändern der Kriterien,
Wechsel der GEDCOM-Datei und Schließen der Anwendung brechen laufende Anfragen ab;
ein bloßer Reiterwechsel erhält die laufende Suche und vorhandene Ergebnisse.
verspätete Ergebnisse werden verworfen. Ein Abstammungskreis ist ein expliziter Datenfehler.
Bei mehr als 10.000 vollständig passenden Gruppen wird eine Eingrenzung verlangt und
kein unvollständiges Ergebnis ausgegeben. Bei großen Trefferlisten werden Mitglieder
erst beim Aufklappen einer Gruppe geladen. Spaltenbreiten sind verstellbar; Doppelklick
auf ein Mitglied öffnet die bestehenden Personendetails.</p>
"""

_INBREEDING_EASY = """
<h3 id="coefficient">Inzuchtkoeffizient</h3>
<p>Unter <b>Layout → F/DNA runden</b> stellst du für alle Desktop-Ansichten und
kopierten Ergebnisse maximal 0 bis 4 Nachkommastellen ein. Die Voreinstellung ist 3.
Bei 0 Nachkommastellen erscheint Null als 0 %, sonst als 0,0 %.
Bei fehlendem oder nicht berechenbarem F steht n/a.</p>
<p>Berechnung und Sortierung verwenden die ursprünglichen Werte.</p>
<p>Unter Heiratskreise stehen in der Spalte <b>F / %</b> die Inzuchtkoeffizienten in der
Reihenfolge der Namen. In der Paarzeile gelten sie für die beiden Partner, in der
Kreiszeile für die gemeinsamen Vorfahren. Wähle einen Kreis, um darunter die Spalte
<b>F / %</b> für alle Personen des Kreises zu sehen. Ziehe die Trennleiste, um die Höhe
dieses Bereichs zu ändern.
In Beziehungen und Verwandtensuche schaltet <b>Inzest-Coeff. anzeigen</b>
die Werte ein. In den eingebetteten Diagrammen stehen sie in einer separaten Liste.</p>
<p>In <b>Personensuche → Einzelpersonen</b> startet der Knopf <b>F</b> neben
<b>Nur Personen mit Notiz</b> die Berechnung für die gesamte GEDCOM-Datei im
Hintergrund. Danach erscheint die sortierbare Spalte <b>Inz.-coeff.</b> ganz rechts
in der Trefferliste. Die Suchfilter wirken auf die angezeigten Treffer.</p>
<p>Der Wert beschreibt die gemeinsame Abstammung der biologischen Eltern einer
Person. Berücksichtigt wird der ganze geladene Stammbaum. Sind die Eltern zum
Beispiel einfach Cousin und Cousine ersten Grades, beträgt der Wert des Kindes 6,25 %.</p>
"""
_INBREEDING_COMPLEX = _INBREEDING_EASY + """
<p>Der Wert entspricht der Hälfte des additiven autosomalen Verwandtschaftskoeffizienten
der beiden Eltern. Alle dokumentierten biologischen Abstammungswege fließen ein,
einschließlich älterer Wege außerhalb der Anzeigegrenzen. Ein exakter Nullwert bedeutet, dass
aus den erfassten Elternlinien keine gemeinsame Abstammung hervorgeht. Fehlen
eindeutige biologische Eltern, ist der Wert nicht berechenbar. Bei widersprüchlichen
älteren Elternangaben wird ein positiver Wert aus eindeutigen Linien als Teilwert
gekennzeichnet. Die DNA-Gleichheit in der Verwandtensuche vergleicht die
Bezugsperson direkt mit dem jeweiligen Treffer.</p>
"""
EASY += _INBREEDING_EASY
COMPLEX += _INBREEDING_COMPLEX

_COPY_HELP = '\n<h2 id="copy-results">Ergebnislisten in die Zwischenablage kopieren</h2>\n<p>Jeder Reiter unter <b>Markierte Startperson – Beziehungen</b> besitzt <b>Inhalte kopieren</b>.\nDer Button kopiert den vollständigen Ergebnistext, nicht nur markierte oder sichtbare Zeilen.\nReine Grafiklinks werden weggelassen. Beziehungen und Verwandtensuche exportieren die aktuelle\nberechnete Ansicht einschließlich ihrer eingestellten Filter. Ahnenimplex enthält Mehrfachvorfahren\nund Generationentabelle, Verwandtenpartnerschaften die gesamte Paarliste. Bei Heiratskreisen\nwerden alle Paar-Unterlisten berücksichtigt, auch bislang nicht aufgeklappte; nötige Berechnungen\nlaufen abbrechbar im Hintergrund. Bei Abbruch oder Fehler bleibt die bisherige Zwischenablage erhalten.\nDie gewählte Vorfahrentiefe bleibt gültig. Grafiken werden nicht neu erzeugt.</p>\n'
EASY += _COPY_HELP
COMPLEX += _COPY_HELP

_LARGE_SEARCH_HELP = '<h2 id="large-search">Viele Startpersonen und begrenzte Bildschirmhöhe</h2>\n<p>Die reduzierte Beziehungsansicht ermittelt bei großen Suchräumen die kürzesten unabhängigen Verbindungen direkt,\nohne zunächst sämtliche Kombinationen der einzelnen Ahnenwege zu speichern. Die Filter für Grad und Pfade gelten weiterhin.\nGemeinsame obere Elternfortsetzungen erzeugen keine zusätzliche Verbindung.</p>\n<p>Die vollständige Verbindungsmatrix kann bei vielen Startpersonen extrem groß werden. Oberhalb von 500.000\nrechnerisch möglichen Wegkombinationen wird sie mit einer verständlichen Meldung abgelehnt; die reduzierte Ansicht\nbleibt verfügbar. Es wird keine unvollständige Matrix als vollständig ausgegeben. Ausschalten der Matrix startet\ndie reduzierte Suche erneut. Die Hintergrundsuche bleibt abbrechbar.</p>\n<p>Wenn die linke Such- und Beziehungsansicht nicht in die Fenstergröße passt, erhält sie Scrollbalken.\nDie Teilungsleisten sowie Ein-/Ausklappen und Vergrößern der Suche bleiben nutzbar.</p>'
EASY += _LARGE_SEARCH_HELP
COMPLEX += _LARGE_SEARCH_HELP

_RELATIONSHIP_MAX_HELP = '<p>Das Vergrößern-Symbol oben rechts im Rahmen „Markierte Startperson – Beziehungen“ nutzt direkt die ganze Höhe links. Die Personensuche wird vorübergehend ausgeblendet. Erneutes Klicken stellt die vorherige Aufteilung und den Zustand der Suche wieder her; Ergebnisse und Regeln bleiben erhalten.</p>'
EASY += _RELATIONSHIP_MAX_HELP
COMPLEX += _RELATIONSHIP_MAX_HELP

_NOTE_PLACE_SEARCH_HELP = '<h2 id="notes-search">Nach Notizen und Orten suchen</h2><p>In der Personensuche durchsucht <b>Notizen</b> die Notiztexte der Person, auch verknüpfte GEDCOM-Notizen. <b>Ort</b> durchsucht Geburts- und Sterbeorte sowie weitere persönliche Ereignisorte, etwa Taufe, Bestattung und Wohnort. Ein Teil des Textes genügt; Groß-/Kleinschreibung wird ignoriert. Beide Felder werden mit allen anderen ausgefüllten Suchfeldern UND-verknüpft. „Nur Personen mit Notiz“ bleibt als zusätzlicher Filter nutzbar. „Suchfelder zurücksetzen“ leert auch die beiden neuen Felder. Ein Sprachwechsel behält die Suchbegriffe bei.</p>'
_NOTE_PLACE_SEARCH_HELP += """
<h3>Suchalternativen und Platzhalter</h3>
<p>In jedem Suchfeld kannst du Alternativen mit <b>OR</b> trennen, etwa
<code>Westermann OR Haumann</code>. Pro ausgefülltem Feld muss mindestens eine
Alternative zutreffen. <b>%</b> steht für null oder mehr Zeichen. Das Muster
<code>gro%e%Herrent%ey</code> findet etwa Große Herrenthey und Grosse-Herrentey.
<code>18% OR 190%</code> funktioniert auch im Feld Geburtsjahr.</p>
<p>Ein Muster mit % gilt für den ganzen Feldwert. Verwende % am Anfang oder Ende,
um auch Zeichen vor oder nach dem gesuchten Teil zuzulassen. Im Ortsfeld wird
jeder erfasste Ort einzeln geprüft.</p>
"""
EASY += _NOTE_PLACE_SEARCH_HELP
COMPLEX += _NOTE_PLACE_SEARCH_HELP

_LARGE_PDF_HELP = '<h2 id="large-pdf">Sehr große PDF-Grafiken</h2><p>Der PDF-Export bleibt einseitig. Sehr große Zeichnungen werden proportional so verkleinert, dass keine Seitenkante mehr als14.400 PDF-Punkte beträgt. Dadurch können übliche PDF-Anzeigeprogramme die ganze Seite anzeigen. Texte, Linien und Boxen bleiben Vektorgrafik und lassen sich weiter vergrößern. Auch außerhalb der gemeldeten Zeichenfläche liegende Routen, Punkte und Boxen werden für die Seitengrenzen berücksichtigt. Kleine Zeichnungen behalten ihren Maßstab. Die Vorschau und das eigentliche Layout werden dabei nicht verändert.</p>'
EASY += _LARGE_PDF_HELP
COMPLEX += _LARGE_PDF_HELP

_LAYOUT_PROGRESS_HELP = '''
<h2 id="layout-progress">Fortschritt und Zeitlimit für das Layout</h2>
<p>Das Fortschrittsfenster zeigt den Platzierungsversuch und den aktuellen Schritt.
Beim Routing von Partnerverbindungen und Kinderzweigen zeigt die Anzeige, welche
Verbindung gerade bearbeitet wird. Bei einem neuen Versuch beginnt diese Zählung erneut.</p>
<p>Das Gesamtzeitlimit beträgt anfangs 10 Minuten und ist von 1 bis 120 Minuten einstellbar.
Änderungen gelten sofort, gemessen ab Beginn des Laufs, und werden für spätere Läufe
gespeichert. Alle Versuche teilen sich dieses Zeitlimit. Ist es erreicht, endet die
Layoutberechnung und die Meldung nennt den letzten gemeldeten Schritt. Die Personenauswahl
und die Netzwerkberechnung bleiben dabei erhalten.</p>
'''
EASY += _LAYOUT_PROGRESS_HELP
COMPLEX += _LAYOUT_PROGRESS_HELP

EASY = index_help(EASY)
COMPLEX = index_help(COMPLEX)
