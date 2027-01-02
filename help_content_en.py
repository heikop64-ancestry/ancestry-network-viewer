"""English offline documentation for Ancestry-Network-Viewer."""
from help_content import STYLE
from help_index import index_help

EASY_EN = STYLE + """
<h1>Easy – the main features</h1>
<p>Ancestry-Network-Viewer selects people from your GEDCOM file according to your rules
and draws their family connections. Several rules can contribute people at the same time.</p>
<p><a href="#start">Getting started</a> · <a href="#persons">People</a> ·
<a href="#rules">Starting rules</a> · <a href="#siblings">Siblings</a> ·
<a href="#mrca">MRCA</a> · <a href="#partners">Partners</a> ·
<a href="#view">Appearance</a> · <a href="#project">Projects</a></p>
<h2 id="start">1. Getting started</h2>
<ol>
<li>Open a GEDCOM file or an existing project under <b>File</b>.</li>
<li>Search for a person on the left and click <b>Add selected person →</b>.
Repeat this for any other starting people.</li>
<li>The upper-right area contains <b>Starting people</b> alongside <b>Rules for the highlighted
starting person</b>. The table shows name, year of birth and GEDCOM ID.
Click a row to set that starting person's ancestors and descendants.</li>
<li>Click <b>Calculate Ancestry Network</b> below these areas.</li>
<li>Check the result and click <b>Layout preview / Export…</b>.</li>
</ol>
<p>To try a relationship-only view, select two people, set both their ancestor and descendant
rules to <b>None</b>, enable MRCA and select <b>Nearest MRCA only</b>.
Turn off additional sibling and partner rules if you do not need them.</p>
<p>Switch languages under <b>Help → Sprache / Language</b>. Only one language can be selected.
The choice is remembered on this computer. Names and other GEDCOM content stay unchanged.</p>
<h2 id="persons">2. Search and person information</h2>
<p>Drag the horizontal divider between <b>Person search</b> and
<b>Highlighted starting person – Relationships</b> up or down to adjust their heights.
You can scroll within either area when space is limited.</p>
<p>The top-right button in <b>Person search</b> collapses the entire search area,
including filters, results and person actions. Its title bar stays visible for restoring
the area. Filters, table selection and column widths are retained; the freed space
is available to the relationship view.</p>
<p>The second button enlarges Person search, including its results, to use the full
height of the left area. Click it again to restore the previous division. Filters,
selection and column widths are retained.</p>
<p>The single line below the GEDCOM filename shows import information, including the GEDCOM
version and the current number of selected starting people.</p>
<p>Given name, surname, birth year and GEDCOM ID can be combined. Every completed field must
match. A year prefix such as <b>19</b> finds unambiguous birth years from 1900 to 1999.
<b>Only people with a note</b> restricts results further. <b>Reset search fields</b> clears all filters.</p>
<p>The <b>Notes</b> column displays available text. Drag between column headings to change widths.
Double-click a person to open their details.</p>
<p>In person details, <b>Add to starting people</b> adds the person to the starting
list, including when opened from a diagram. Existing starting people are not added
twice. Afterwards, click <b>Calculate Ancestry Network</b> when needed; the currently
open diagram is retained until you calculate again.</p>
<h3 id="kinship">Relationships</h3>
<p><b>Highlighted starting person – Relationships</b> shows the person selected on the right and their nearest
relationship to the other starting people. <b>Show connection</b> displays a path through their
nearest common ancestors, with one person per line. Common parents are grouped as a couple.
Stars surround the common ancestor block; black lines separate person pairs.</p>
<p><b>Previous</b> and <b>Next</b> move directly between distinct connections.
Labels such as <b>MRCA−3A</b> and <b>MRCA−3B</b> distinguish paths at the same level.
The same ancestor couple can be reached through several family branches; each path remains
selectable. Common parents with identical lower branches are grouped as one connection.
Connection 4 of 13 shows the position.</p>
<p><b>Show connection</b> starts with the overview at position 0. Click a degree to
jump to that connection, or use <b>Next</b> to open connection 1. Click <b>Overview</b>
to return at any time.</p>
<p><b>Complete connection matrix</b> is off by default. Each ancestor group is represented
by its shortest valid path. <b>Max. kinship degree</b> starts at All and <b>Max. paths per
degree</b> at 3. This is an underlying cousin-degree filter, not a generation-depth
limit. This offers different ancestor groups before repeated variants of the same
couple. Change either limit as needed; All removes that limit. The complete matrix shows
every valid variant and disables both limits.</p>
<p>With <b>MRCA of all starting people</b>, <b>Max. connections per MRCA depth</b> additionally
limits the list at each level, for example MRCA−3. The default is 10; options are 1, 2, 3, 5,
10, 20, 50, 100 and All. This limit also applies to the complete matrix. Different ancestor
groups are offered first, then further variants. All removes the limit. The field is
disabled when Show connection or MRCA of all starting people is off.</p>
<p><b>Show diagram of this connection</b> opens that exact listed path as a diagram inside
the same frame. With MRCA of all starting people, it draws the currently visible starting-person
branches; clicking <b>Path to starting person …</b> shows only that individual branch up to
the common ancestors. Diagrams are generated only on click. <b>Back to list</b> retains the
list; <b>Large view</b> offers zoom and SVG/PDF export. Click a person box for details.</p>
<p>Each entry also shows its <b>Path depth</b> and the matching controls on the right.
Depth counts parent steps from the starting people; for unequal distances it uses the
longest selected path. For example, −3 and −5 require a <b>Maximum generation limit of −5</b>.
With <b>Selection mode All common ancestors</b>, this includes eligible connections up to
that depth. No adoption is necessary and the hint changes no settings. The MRCA−1B list
label is relative to the youngest MRCA and may therefore show a different number.</p>
<p>To continue with exactly that connection in the normal network, select
<b>Adopt current connection</b> under Ancestors / connection paths, then <b>Calculate ancestry network</b>.
The chosen ancestors and person paths are fixed. The starting-person selection is aligned
with the connection, and other ancestor, descendant, sibling and partner additions are
initially disabled. You may then add partners, for example. Browsing the list does not
change the adopted connection. If several entries are displayed, first open the desired
entry's diagram. With MRCA of all starting people, every branch is adopted even when
the comparison filter shows only two. <b>Undo adoption</b> restores the previous starting
selection and rules. Projects save the adoption; the GEDCOM file is unchanged.</p>
<p><b>Show all connections at this level</b> displays those paths together. The buttons
then move between levels with new connections, and the counter shows Level 2 of 7.
Empty and already known levels are skipped. These controls are disabled when Show connection is off.</p>
<p>The <u>relationship degree</u> is always underlined. For older connections, Current connection
shows the degree through the ancestor currently displayed. The nearest MRCA relationship
remains above it in grey. Equivalent ancestor groups can yield different degrees;
each displayed connection is evaluated separately.</p>
<p>The German interface names relatives in different generations as Onkel/Tante or
Neffe/Nichte with the appropriate ordinal. A parent's first cousin is Onkel/Tante
2. Grades; a first cousin's child is Neffe/Nichte 2. Grades. Larger generation gaps use
Groß-/Urgroß- forms. The English interface retains terms such as 1st cousin once removed.</p>
<p>If the two paths already meet at a younger person, the display ends there.
Shared parent paths above that meeting point are removed and do not increase the degree.
These continuations do not add another navigation step. Common parents remain
grouped, and identical connections are shown only once.</p>
<p>Older levels show only connections not already encountered at a younger level,
including in the combined level view. Navigation moves directly to the next new
connection and stops when no further connection is available.</p>
<p><b>Show spouses</b> shows the recorded partners of comparison people and people
along each connection path. <b>Show DNA relatedness</b> adds the estimated DNA
relatedness to the highlighted starting person. With both options selected,
the estimated DNA relatedness within each couple also appears. This applies in both views.</p>
<p>The controls use two columns. <b>Comparison person</b> offers all other starting people or
one person to keep the detailed list short. Without Show connection, the compact relationship
overview still shows everyone.</p>
<p><b>MRCA of all starting people</b> searches for ancestors shared by the entire selection.
The comparison selector remains active and only filters the visible branches: a name shows
the highlighted and comparison person's paths, while All shows everyone. The common ancestor
block appears once. Thin black lines separate the individual starting-person paths.
A message explains if no shared ancestor exists. Network rules are unaffected.</p>
<p>After searching, <b>ancestor groups</b> and <b>connection paths</b> are counted separately:
one parent couple may connect through several different sequences of people. Older
continuations of the same shared line are not counted again. These connections do not
establish a marriage between the compared people.</p>
<p>Larger connection searches run in the background. Click <b>Cancel</b> once to stop;
<b>Search again</b> restarts the search. Cancellation does not mean no relationship exists.
Completed results remain available. This search changes neither network rules nor the
person selection for the diagram.</p>
<p>A known baptism year may appear if a birth year is missing. Drag the interface dividers to
change the information area's width and height.</p>
<h2 id="rules">3. Rules for each starting person</h2>
<p>New starting people default to <b>Ancestors: None</b> and <b>Descendants: None</b>,
so large ancestral or descendant trees are not added automatically. MRCA search still
finds its connecting paths independently.</p>
<p><b>Apply to all starting people</b> copies the ancestor and descendant rules and both depth
limits to every starting person. <b>Reset all to defaults</b> sets ancestors and descendants to
<b>None</b> and both depth limits to <b>All</b>, then disables the depth fields.
MRCA and other additional rules remain unchanged. Calculation starts
only when you click its button.</p>
<p>These settings apply to the currently highlighted starting person. <b>All</b> includes all
reachable biological ancestors or descendants; <b>None</b> excludes that direction.</p>
<p><b>Mother / daughter (X)</b> starts with the mother for ancestors or daughters for descendants,
then follows all biological branches. <b>Father / son (Y)</b> works similarly for the father or sons.</p>
<p><b>Ancestor depth</b> limits the normal ancestor selection: −1 includes parents, −2 also
grandparents, up to −15. <b>All</b> removes the limit. The field is disabled when Ancestors is None.
MRCA has its own independent search and limit.</p>
<p><b>Descendant depth</b> limits descendants. +1 includes children, +2 also includes
grandchildren, up to +15. <b>All</b> is the default. The field is disabled when Descendants is None.</p>
<h2 id="siblings">4. Siblings</h2>
<p><b>Never show siblings</b> under the highlighted starting person's rules skips sibling
rules for that starting person.</p>
<p>Adds biological siblings of ancestors, including half-siblings. Their shared parents may also
be needed to draw the connection. At <b>Gen. limit −3</b>, <b>After limit</b> covers generations
-1 to -3; <b>Before limit</b> means -4 and older, restricted by the individual ancestor depth.
Choose 0 through −10 or All. At <b>0</b>, <b>After limit</b> applies only to own siblings.
Choose <b>With biological descendants</b> there to see their descendants too. Before limit is disabled
at 0 and with All. All applies After limit to every ancestor generation.</p>
<p>Each range can include no siblings, all siblings, siblings with partners, siblings with
biological children, or siblings with biological descendants. The last option follows their
biological descendants through further generations. Selected siblings also receive their immediate family. In With biological children mode, every generation of the sibling branch is followed, but individuals are included only if they themselves have biological children, unless the year rule includes them. <b>Partners of siblings’ descendants</b> adds recorded partners of every selected biological descendant (including own siblings’ descendants). Off by default; no additional family branches of those partners are followed.</p>
<p><b>Always show children from</b> adds biological children of all visible people, including direct ancestors and additional partners, if their parent's birth year reaches the selected threshold. This applies recursively and to own siblings. Missing birth years are estimated from the last known biological family birth year using 30 years per generation; without a known date no extension is made. Never (default) disables this rule.</p>
<p><b>Only for people with ancestors enabled</b> restricts the rule to ancestors selected by the
normal individual ancestor rules. Without it, ancestors are searched even when Ancestors is None.
<b>Include own siblings</b> separately adds siblings of the starting people, independently of these limits.</p>
<p>For <b>own siblings</b>, the <b>individual starting person's descendant rule</b> controls
which descendants are added: None adds no children; All includes every biological descendant.
X starts with each sibling's daughters, Y with their sons; subsequent biological descendants
are followed regardless of sex. <b>Show partners of own siblings</b> adds their recorded
partners. It is off by default and available when <b>Include own siblings</b> is checked. Results
from different starting people remain additive; another rule may still include the same person.</p>
<h2 id="mrca">5. Ancestors / connection paths</h2>
<p>MRCA means most recent common ancestor. Enable <b>Include MRCA connections</b> for at least
two starting people. This works independently of their individual ancestor and descendant rules.</p>
<p><b>Show connections between starting people</b> finds routes through biological
parent-child links in either direction, including when there is no common ancestor.
<b>Allow partners as bridges</b> lets these routes cross recorded partnerships as well.
Starting people without a connection remain visible.</p>
<p>An unselected child does not act as a link between their parents.
Use the <b>Siblings</b> section to add siblings explicitly, for example with <b>Include own siblings</b>.</p>
<p><b>Max. intermediate people between starts</b> counts only people in between.
The default of 1 allows A → X → B. A → X → Y → B needs at least 2.
Choose 1 to 30 or Unlimited.</p>
<ul>
<li><b>All common ancestors</b> includes every eligible shared ancestor.</li>
<li><b>Nearest MRCA only</b> selects the nearest shared ancestors by generation distances.</li>
<li><b>Generation −5</b>, for example, selects shared ancestors exactly five parent steps from
at least one starting person. It does not mean five generations above the nearest MRCA.</li>
</ul>
<p><b>Maximum gen. limit</b> additionally limits the distance on every side. At −5,
distances −5/−5 are allowed but −5/−8 are not. All removes this upper limit.
Other active rules can still include older people independently.</p>
<p><b>Highlight MRCA connections</b> uses thicker lines and the MRCA colour chosen under Graphics.
<b>MRCA of all starting people</b> finds ancestors shared by the whole group, even when individual
pairs have nearer common ancestors. Other pairwise connections remain visible in teal.
The all-common highlight has priority where paths overlap. A message appears if no eligible
ancestor is common to everyone.</p>
<p><b>Independent MRCA paths only</b> helps reveal separate family connections further back:
at least one side must reach the common ancestor without passing through a younger common ancestor.</p>
<p><b>Inspect individual MRCA branches:</b> The <b>Selection mode</b> and
<b>MRCA of all starting people</b> controls on the right govern the overall calculation.
For an individual connection, highlight a starting person, go to <b>Highlighted starting
person – Relationships</b> on the left and enable <b>Show connection</b>. The list starts
with the nearest MRCA branch. Use <b>Previous / Next</b> to browse further connections,
then <b>Show diagram</b> beside the desired entry to draw that branch. For a branch
shared by everyone, also enable <b>MRCA of all starting people</b> in the left view.</p>
<h2 id="partners">6. Spouses / partners</h2>
<p><b>Show partners</b> adds recorded partners of suitable ancestors already in the selection.
Its generation limit decides whose partners to add; it does not add more ancestor generations.
<b>Only for people with ancestors enabled</b> limits this to the normal ancestor selection.</p>
<p><b>Also apply to sibling branches</b> applies the same limit to selected siblings
and their descendants. With −1, partners can be added for people in the parents'
generation and younger generations, such as cousins in the starting person's generation.</p>
<p><b>Own partners</b> separately adds partners of the starting people. A recorded partnership
is sufficient; a marriage event is not required. <b>Dashed unmarried partnerships</b> optionally
changes how couples without a marriage event are drawn.</p>
<h2 id="view">7. Graphics, layout and export</h2>
<p><b>Graphics → Appearance… → MRCA person box fill</b> selects the colour of the
chosen common ancestors (initially pale yellow). A common parent couple is coloured
for both people. Other connection people retain their sex-based fills; starting people
keep their own colour with higher priority. MRCA box fill is independent of line highlighting.</p>
<p><b>Graphics → Spacing…</b> controls object clearance, parallel line spacing and generation gaps.
Dense areas may automatically need more routing space. <b>Graphics → Appearance…</b> controls box
size, junction size, edge colours and thicknesses, MRCA colour and box fills. The starting-person
fill takes priority over sex-based colours.</p>
<p><b>Layout → Fast attempt</b> starts with a limited search. If it cannot verify a compliant
result, the full engine processes the same people. <b>Place additional partners directly alongside
where possible</b> moves suitable extra partner boxes to free neighbouring positions.</p>
<p><b>Layout → Speed up collision checks</b> selects boxes and edges near each route
for collision checks. The configured minimum clearances still apply. All four Layout menu
options are enabled by default; saved project settings are retained.</p>
<p>Preview, SVG and PDF share the same visible routes. PDF exports the entire drawing on
one suitably sized page. The Print size button fits the drawing proportionally to maximum
width and height in millimetres and shows the effective font size in pt and mm.
Large plots default to a 5000 × 1050 mm envelope (depending on orientation). Margins default to 25 mm per side and can be set individually. They are included in the PDF and SVG dimensions. The print dialog also shows effective standard edge widths, box borders and junction dot diameters in mm. Fixed print stroke and dot sizes allows direct physical size input independent of scaling. Defaults: 0.25 mm for child and partner edges, 0.18 mm for box borders, 0.30 mm for start-person borders and 0.80 mm for junction dots. The option only affects exports; oversized strokes and dots trigger a spacing warning. MRCA highlights remain thicker. Black-and-white plot colors makes exported lines, borders and text black and person boxes white, without changing the layout or original diagram colors.
Enable <b>Print title line</b> to place a custom multi-line title in an empty part of the printable area. Use <b>::</b> for a line break and select centered or left-aligned text. Choose its font, physical font size in points, bold style and X/Y position: 0% is left/top and 100% is right/bottom within the margins. No additional paper space or rerouting is required. Potential overlaps trigger a warning.
In Graphics → Appearance, the font factor is relative to the person box size; only boxes
too small for their labels grow before routing. Zoom, Fit all and the mouse help inspect the preview.</p>
<p>A progress window displays elapsed time while the layout is calculated.
Click <b>Cancel</b> once, or close that progress window, to stop the run. The calculated
person selection and project remain available. You can start the layout again afterwards.</p>
<p><b>Layout → Debug information / operation log</b> shows person counts, rule sources and routes.
Click a line to inspect its family, people, IDs and geometry.</p>
<h2 id="project">8. Projects and backups</h2>
<p>Projects retain the original GEDCOM and your settings. Use File to create/open/save projects,
load the last project, create backups, choose a backup folder or restore a backup.
The GEDCOM source can be checked and updated separately. Calculating or drawing does not edit it.</p>
<p>On a new Windows computer, run install_windows.bat first, then start_windows.bat.
Initial setup may require Internet downloads. After setup the application works offline.</p>
"""

COMPLEX_EN = STYLE + """
<h1>Complex – rules, interactions and limits</h1>
<p>This documentation describes Ancestry-Network-Viewer's controls and calculation semantics.
Generation 0 is a starting person; negative generations are ancestors. The same person can be
at different generation depths relative to different starting people.</p>
<p><a href="#pipeline">Calculation</a> · <a href="#selection">Selection</a> ·
<a href="#start">Starting rules</a> · <a href="#sibling">Siblings</a> ·
<a href="#mrca">MRCA</a> · <a href="#limit">Maximum limit</a> ·
<a href="#independent">Independent paths</a> · <a href="#global">All starting people</a> ·
<a href="#spouse">Partners</a> · <a href="#kinship">Relationships</a> ·
<a href="#render">Layout</a> · <a href="#debug">Diagnostics</a> · <a href="#storage">Projects</a></p>
<h2 id="pipeline">1. Additive calculation pipeline</h2>
<ol>
<li>Normal ancestor and descendant rules are calculated independently for each starting person.</li>
<li>Sibling rules add selected collateral relatives and the connections needed to display them.</li>
<li>MRCA checks every unordered starting-person pair and adds their selected ancestral corridors.</li>
<li>The partner rule adds partners of suitable people already selected.</li>
<li>The layout adapter combines all selected people and relationships for drawing.</li>
</ol>
<p>People are merged by GEDCOM ID. Identical names do not prove identity. Turning off one rule
does not remove someone still contributed by another rule. The operation log records these origins.</p>
<p>Documented parent–child and partner connections between already included people are added
as family context. A visible edge's source can therefore differ from the original selection rule.</p>
<h2 id="selection">2. People, search and notes</h2>
<p>The minimise/restore button in the Person search title bar hides or shows the filters,
results and person actions together. Active filters continue to apply while collapsed.
Data and the current selection are not reloaded. Restoring the area returns the previous
division of space between search and relationship information.</p>
<p>The adjacent maximise/restore button temporarily hides the relationship view,
giving the search filters and results the full height of the left area. The previous
height division is saved. Search state survives switching between enlargement and
collapse; starting-person selection and rules on the right remain available.</p>
<p>Given name, surname, birth year and GEDCOM ID are combined with AND. Names and IDs use
case-insensitive substring matching. Birth-year search is a prefix search on an unambiguous year
recognised in the birth date. Ambiguous date ranges do not supply a unique search year.</p>
<p>Only people with a note further restricts the results to non-empty note text. Person notes
and notes on events in the person record are combined. Linked GEDCOM NOTE records are resolved;
missing references are marked. The source is not edited.</p>
<p>Column widths can be changed at heading boundaries. Notes wrap; row heights adapt after
data or width changes. Reset search fields also resets the note filter. Double-click opens
details; Add selected person includes the person in the starting list.</p>
<p>The person dialog also offers <b>Add to starting people</b>, whether opened from
search, layout preview, relationship diagrams or analysis diagrams. New entries
receive the same default rules as when added from search. Existing starting people
and their rules remain unchanged, and duplicates are prevented. The dialog stays
open. The network and diagram are only recalculated when explicitly clicking
<b>Calculate Ancestry Network</b>.</p>
<p>The import line under the filename shows GEDCOM version, selected-person count, imported
and usable person counts, ignored helper people, families, notes, media, character set and
import-message count. The selected-person count updates when people are added or removed.</p>
<h2 id="start">3. Individual ancestor and descendant rules</h2>
<p>New starting people default to Ancestors=None, Descendants=None and both depth limits=All.
Explicitly saved rules in existing projects are loaded unchanged; these defaults do not
replace stored settings.</p>
<p><b>Apply to all starting people</b> copies the displayed ancestor and descendant rules
and both depth limits to all starting people. Selection remains individual, and each
person can be changed separately afterwards. <b>Reset all to defaults</b> overwrites
both directions with None and both depth limits with All for everyone. Other rules and any pinned MRCA
connection remain intact. These explicit bulk actions do not start network calculation
or layout. Modified rules are saved with the project. The independent MRCA computation
and its results are unaffected.</p>
<p>Starting people and individual rules share the upper-right row, initially about half each.
Their vertical divider changes widths; the horizontal divider changes the row height.
Calculate Ancestry Network stays visible below while general sibling, MRCA and partner rules scroll.</p>
<p>Click a starting person to edit their rules. All follows the complete reachable biological
direction. None excludes that direction; the starting person itself remains included.</p>
<p>X restricts only the first step to the mother for ancestors or daughters for descendants.
After that, every biological branch is followed. Y similarly starts with the father or sons.
These are first-branch choices, not chains restricted to one sex throughout.</p>
<p>Ancestor depth offers All or −1 to −15. Internally it is a positive number of parent steps.
−1 permits parents; −2 also grandparents. With Ancestors = None, a saved depth is retained but
the control is disabled. MRCA has an independent search and its own maximum generation limit.</p>
<p>Descendant depth offers All or +1 to +15 and counts biological parent-child steps from
the starting person. For own siblings included by individual rules, the same depth is counted
from the sibling. With Descendants = None, the saved depth is retained.</p>
<h2 id="sibling">4. Siblings</h2>
<p><b>Never show siblings</b> in the individual rules skips own siblings, siblings of
ancestors, and branches added through them for that starting person. Other starting
people and rules can still include the same people. The checkbox is saved with each
starting person's project rules.</p>
<p>Biological siblings share a biological parent, so half-siblings are included. Shared parents
and required ancestral paths are added for the drawing. A shared parent can consequently appear
one generation above the selected sibling range.</p>
<p>When Only for people with ancestors enabled is off, each starting person's entire biological
ancestry is considered as search context, even with Ancestors = None. When on, only ancestors
from the normal individual calculation qualify, respecting X/Y and ancestor depth.</p>
<table><tr><th>Generation limit −3</th><th>Range of ancestors whose siblings are sought</th></tr>
<tr><td>After limit</td><td>−1 through −3 inclusive</td></tr>
<tr><td>Before limit</td><td>−4 and older, bounded by individual ancestor depth</td></tr></table>
<p>At generation limit 0, siblings of ancestors are excluded. After limit filters own
siblings and can add their biological descendants independently of the individual descendant rule.
Shared parents provide the connection.</p>
<p>With All as the limit, After limit covers all ancestor generations without an additional
individual ancestor depth cap; Before limit is disabled. Only for people with ancestors enabled
still restricts the ancestor selection. If a person occurs on both sides through different
ancestral paths, either range's filter can contribute them.</p>
<ul>
<li>No siblings selects none in that range.</li>
<li>All siblings selects all discovered biological siblings.</li>
<li>With spouse/partner requires a recorded partnership.</li>
<li>With biological children requires at least one biological child. Every generation of the branch is followed, applying the same filter to every descendant; the year rule can also include childless children.</li>
<li>With biological descendants requires biological children and follows their biological
descendants through further generations.</li>
</ul>
<p>Siblings of ancestors still receive recorded partners and immediate biological children
as a family unit. With biological children follows all generations while filtering out childless individuals; With biological descendants includes childless terminal individuals as well. Include own
siblings is separate: it selects starting people's siblings independently of before/after
limits and the enabled-ancestor checkbox. <b>Show partners of own siblings</b> adds their
recorded partners separately. It defaults to off for older projects without the setting. Their
descendants instead follow the corresponding starting person's individual descendant rule:
None = no children, All = every biological descendant, X = daughters first, Y = sons first;
after that first step, every further biological descendant is followed. The sex filter is
applied afresh at each own sibling. Unknown sex is not selected by X/Y on the first step.
Adoptive/foster children are not added through this rule.</p>
<p>The rule is inherited even when the starting person has no children. With multiple
starting people, provenance remains separate and results additive: None does not globally
exclude a person selected by another rule. Existing projects automatically use their saved
descendant rules; no additional checkbox or project setting is required.</p>
<h2 id="mrca">5. Ancestors / connection paths – MRCA selection mode</h2>
<p>With at least two starting people, MRCA can be enabled. For each unordered pair, the
biologically reachable ancestor sets are intersected. Search graphs include the starting people
themselves at distance 0, permitting direct ancestry between starting people to be recognised.</p>
<p>For a common ancestor C, let dA and dB be the shortest parent-step distances from A and B.
The interface displays −dA and −dB.</p>
<ul>
<li><b>All common ancestors</b> retains every eligible candidate.</li>
<li><b>Nearest MRCA only</b> first minimises dA + dB, then max(dA, dB). All candidates tied on
both values remain, for example a parent couple. Nearest refers to generations, not birth dates.</li>
<li><b>Generation −k</b> requires dA = k or dB = k. The other distance can differ.
A candidate at −2/−3 appears under both −2 and −3.</li>
</ul>
<p>This generation is measured from each starting person, not from an already identified
nearest MRCA. MRCA corridors can include people whose normal ancestor rules are disabled.</p>
<h2 id="limit">6. Maximum generation limit and selection mode</h2>
<p>All removes the additional upper bound. With −N, candidates must be at most N parent steps
away on <b>every participating side</b>. This restriction is applied before choosing the nearest
eligible candidates. Alternative ancestral paths are also depth-limited when corridors are built.</p>
<table><tr><th>A/B distances</th><th>Mode −5, limit All</th><th>Mode All, limit −5</th><th>Mode −5, limit −5</th></tr>
<tr><td>−3/−4</td><td>No</td><td>Yes</td><td>No</td></tr>
<tr><td>−5/−5</td><td>Yes</td><td>Yes</td><td>Yes</td></tr>
<tr><td>−5/−8</td><td>Yes</td><td>No</td><td>No</td></tr></table>
<p>Choose All with maximum limit −5 for every connection within five generations on both sides.
Choose Generation −5 for candidates exactly at that depth on at least one side. Mode −5 with
limit −3 cannot produce a candidate.</p>
<p>The upper bound affects MRCA additions. Other rules can independently include older
ancestors or relatives. An empty MRCA corridor leaves starting people and other rule results intact.</p>
<h2 id="independent">7. Independent MRCA paths and multiple family connections</h2>
<p>Ancestors of a common ancestor are also common ancestors. Independent MRCA paths only
requires at least one side to reach a candidate without first passing another common ancestor.
The other side may pass a nearer common ancestor. The independent side must satisfy the maximum limit.</p>
<p>For an eligible candidate, the independent side uses paths up to the first common ancestor.
Permitted paths from the other side to the same candidate are added. This helps examine separate
older family connections instead of simply continuing a shared ancestral line upwards.</p>
<p>An apparent loop in a relationship drawing can result from remarriage or multiple shared
ancestors. A person being their own biological ancestor is instead a cycle in the data and
requires checking the source.</p>
<h2 id="global">8. MRCA of all starting people and colours</h2>
<p><b>Individual rather than overall view:</b> Independently of the right-hand
<b>Selection mode</b> and <b>MRCA of all starting people</b> controls, inspect individual
nearest MRCA connections on the left under <b>Highlighted starting person – Relationships</b>.
Highlight a starting person, enable <b>Show connection</b> and choose a comparison person
if needed. The first position shows the nearest branch; <b>Previous / Next</b> moves between
actual connections. <b>Show diagram</b> beside an entry opens its stored paths as a diagram.
For connections shared by the whole selection, also enable <b>MRCA of all starting people</b>
in that left-hand view. Browsing changes neither the right-hand calculation settings nor
an already adopted connection.</p>
<p>This option intersects the complete ancestor sets of <b>all</b> starting people. It does not
merely intersect previously chosen nearest pairwise MRCAs. An older ancestor shared by everyone
remains discoverable even if individual pairs have nearer shared ancestors.</p>
<p>The selection mode is additionally applied to this global set. Nearest minimises the sum
of all distances, then the greatest distance. Generation −k requires that distance for at least
one starting person. The maximum limit applies to every starting person. With independent paths,
at least one starting person must reach the candidate without an intervening ancestor common to
the whole group.</p>
<p>Other selected pairwise corridors remain included. When highlighting is enabled, exclusively
pairwise parts appear in teal. The all-common connection uses the configured MRCA colour,
which takes priority on shared segments. If no eligible globally common ancestor exists, the
application reports this without discarding the normal selection.</p>
<p>Highlight MRCA connections controls highlighting. Set the colour under Graphics → Appearance….
The part of a partner route belonging to a highlighted parent–child path receives that colour;
a partner-only side retains the configured partner colour. Family junctions remain part of the routing geometry.</p>
<h2 id="spouse">9. Spouses / partners</h2>
<p>This rule uses the people already selected by starting rules, siblings and MRCA. Show partners
adds recorded partners of eligible ancestors. Its generation limit bounds the depth of the
person whose partner is added: −1 covers parents, −2 also grandparents. Individual ancestor
depth also limits this search.</p>
<p>A higher partner limit does not add ancestor generations or new paths to them. If the
existing selection ends at −5, limit −8 does not expand it to −8. Only partners of suitable
existing people are added; their own partners are not recursively expanded.</p>
<p>Only for people with ancestors enabled restricts eligible ancestors to the normal individual
selection. Own partners adds starting people's partners independently of this restriction and
the generation limit. A family record with two partners is sufficient; a MARR event is not required.</p>
<p><b>Also apply to sibling branches</b> extends <b>Show partners</b> to previously
selected biological sibling branches. The limit refers to the generation of the person
whose partner is added. A child of a sibling at level −2 is at level −1 and qualifies
at a limit of −1. With <b>Only for people with ancestors enabled</b>, the ancestor
from which the branch splits must be included by the individual ancestor rule.
Selected own siblings also qualify. Partners included by other rules remain visible.</p>
<p>Dashed unmarried partnerships treats the absence of a marriage event as a display property.
It does not establish a historical fact about marital status.</p>
<h2 id="kinship">10. Relationship information and connection lists</h2>
<p>Highlighted starting person – Relationships uses a two-column control area.
Comparison person initially offers All and contains only the other starting people.
With Show connection, one name filters the displayed pair. Without Show connection, the
compact relationship overview shows everyone and does not apply the retained comparison filter.</p>
<p><b>Show spouses</b> adds recorded partners beside each comparison person and each
person along the branches to the common ancestor. <b>Show DNA relatedness</b> shows
pedigree estimates relative to the highlighted starting person. When partners are
shown, the relatedness within each couple is shown alongside these estimates.</p>
<p>In the default <b>List view</b>, common ancestors have a separate table with the same relationship,
optional partner and optional DNA columns as the people along the paths.</p>
<p>MRCA of all starting people intersects the complete biological ancestor sets of the entire
selection before choosing nearest candidates by the sum and greatest distance. Nearer pairwise
MRCAs may differ from this group MRCA. Previous/Next and the level view apply to the whole group.
The comparison selector does not change candidates or generation levels: it only limits visible
branches to the highlighted and comparison person. All shows each starting-person branch once.
Common parents are grouped only when the paths of all starting people agree.</p>
<p>The common ancestor block precedes the branches, which lead from that block to their
labelled starting people. Empty levels and missing common ancestors produce text messages.
This view is independent of graphical MRCA selection and never changes network calculation
rules or marks the project as modified.</p>
<p>The connection list counts displayed ancestor groups and concrete paths separately.
A group is one common ancestor or a grouped common parent couple. Different person sequences
may reach the same group. Equal names or degrees do not prove identical paths. Counts belong
to the current view, excluding entries hidden by its limits.</p>
<p>Complete connection matrix is initially off. The reduced view chooses the valid combination
with the smallest sum of path lengths per ancestor group; ties use the greatest path length
and then person sequences. Max. kinship degree initially allows every degree. Max. paths per
degree initially limits each degree to three distinct groups, preferring short paths by the
same ordering. Both fields offer All. Generational removals count towards the same underlying
cousin degree: German Onkel/Neffe 2. Grades belongs to base degree 1, Onkel/Neffe 3. Grades
to base degree 2. Direct relatives, siblings and ordinary uncles/aunts share degree 0 for path counting and
remain eligible under the cousin-degree limit. With MRCA of all starting people, the greatest
pairwise degree of the entire selection applies; comparison filtering does not change it.
Visible entries receive their own consecutive numbers and level letters. Empty views caused
by these limits are explicitly distinguished from absence of a biological relationship.</p>
<p>The complete matrix disables and bypasses both limits. Every valid variant remains
individually accessible, including several paths to the same ancestor couple, subject to
the additional global level limit. These are
view filters only: they change no network rules, GEDCOM data or completed full catalogues.</p>
<p>Max. connections per MRCA depth applies only to MRCA of all starting people, including
the complete matrix. It counts entries at each relative level, for example all MRCA−3A/B/C
paths together, rather than generations or people within a path. Default 10; options
1/2/3/5/10/20/50/100/All. In the reduced view, this cap applies after the cousin-degree filters.
Selection first takes the first short path from each different ancestor group in catalogue
order, then further variants in rounds until reaching the cap. Visible entries keep stable
catalogue order and receive new consecutive numbers and level letters.</p>
<p>Previous/Next and Show all connections at this level use this limited view catalogue.
The comparison selector still filters only visible branches, not selection for the entire
group. All restores the unabridged catalogue. Internal searching remains complete and may
still take time; this field limits offered paths, not ancestor or network calculation.</p>
<p>Diagram links use the concrete person sequences stored in the selected catalogue entry.
No new shortest path is searched; different variants leading to the same ancestor couple
therefore remain distinct in diagrams. Recorded common parents of the entry remain grouped.
The focused diagram adds no outside people, further ancestral branches or partnerships
unrelated to these parent-child paths.</p>
<p>Show diagram of this connection draws the complete visible connection inside the
Relationships frame. With MRCA of all starting people, the comparison filter also applies
to the diagram; the common block still comes from the entry for the entire selection.
Clicking the Path to starting person … heading draws only that stored branch. Back to list
retains the list position. Changing the highlighted person, navigation, language or view
filters returns to the current list.</p>
<p>Layout is generated only on click through the same cancellable process used for
marriage-loop diagrams. Cancellation or failure leaves the list unchanged and displays
no partial diagram. Up to 32 focused diagrams are cached per session, including zoom state;
changing documents clears this cache. Graphic settings and language are considered when
reusing results. Large view opens the same geometry in a separate window with export.
Network calculation and GEDCOM data remain unchanged.</p>
<h3>Adopting one concrete connection as the network basis</h3>
<p>For a depth-based selection alone, use the <b>Path depth</b> hint beside each list entry.
It uses the greatest actual length of the stored paths, rather than the relative MRCA−n
offset or the shortest alternative route. Selection mode All common ancestors and Maximum
generation limit −d restrict eligible connections to at most d parent steps from each
starting person without selecting one concrete path. With MRCA of all starting people,
the longest path among all participants counts, even when the comparison filter displays
only two branches. Entries shown together each receive their own hint. Depths beyond −15
are shown accurately, but the current controls offer only All for them, which does not
impose that numeric upper bound. The hint changes no rules.</p>
<p><b>Adopt current connection</b> in the MRCA area stores one exact catalogue entry:
starting people, common ancestor or parent couple and concrete biological person paths.
The normal <b>Calculate ancestry network</b> button then uses this entry instead of a new
MRCA search. It adds neither other variants at the same depth nor additional pairwise
MRCA corridors. With MRCA of all starting people, every branch of the entry is adopted,
even when the comparison filter currently displays only two branches.</p>
<p>The starting-person selection is restricted to that entry's starting people. Ordinary
ancestor, descendant, sibling and partner additions are initially disabled. You may then
enable them to extend the fixed core. Layout and colours still follow the normal graphics
options; identical people and edges therefore need not have identical box positions.</p>
<p>MRCA−nA is a relative label in the connection list. The network's numeric controls show
the entry's greatest actual parent-step depth instead; beyond 15 they show All. These
controls are locked while a connection is adopted. The stored paths, rather than those
numbers, determine the exact choice. If several entries are displayed, first choose one
through its diagram link or narrow the list to a single entry.</p>
<p>Browsing or filtering the relationship list does not change the adopted entry.
<b>Undo adoption</b> restores the starting selection and rules from before the first adoption.
Adopting another entry replaces the selection while retaining that original return point.
Projects save both the entry and the return point. Changing the starting-person selection
releases the fixed connection with a notice. On loading, people and biological links are
validated against the GEDCOM; invalid selections are released with a notice instead of
being silently replaced. The debug log records the adopted ancestors and exact paths.</p>
<p>The relationship describes the other starting person relative to the highlighted person.
For equal ancestor distances d ≥ 2, the relationship is cousin degree d − 1. Unequal distances
are expressed as generations removed in English. German uses avuncular terms instead:
the older relative is Onkel/Tante and the younger Neffe/Nichte. Their ordinal is the smaller
parent-step distance: 3/2 gives Onkel/Tante 2. Grades in one direction and Neffe/Nichte
2. Grades in the other. When the smaller distance is 1, the 1. Grades suffix is omitted.
A gap of two generations uses Groß-, three uses Urgroß-, and further gaps add ur prefixes.
Both female and male forms are supported, and unknown sex shows both. These genealogical
ordinals are separate from legal degrees of kinship. Direct ancestors/descendants, siblings and known
half-siblings have their own terms.</p>
<p>The nearest biological relationship is shown, with any recorded partnership or direct
adoptive/foster relationship. It is derived from GEDCOM ancestry, not DNA measurements, and
calculated independently of the graphical MRCA filters.</p>
<p>Show connection builds a catalogue of every distinct valid biological path combination.
It does not retain just one shortest path per ancestor: the same ancestor can connect
through several branches with different relationship degrees. For a pair of people,
the paths must share no person below the common meeting point. Continuing above an
already shared younger person to their parents adds no entry: plain up-and-back paths
remain excluded. Distinct branches to older ancestors remain available.</p>
<p>A connection's identity consists of GEDCOM IDs and complete lower person sequences.
Recorded common parents are grouped only when their lower branches are identical.
The same parent couple can therefore appear in several entries with different paths.
Ancestor groups and concrete connection paths are counted separately. Equal names or
equal relationship degrees do not merge entries.</p>
<p>The active degree uses parent steps along the actual displayed paths. For additional
connections, the nearest relationship remains above it in grey; both are underlined.
With MRCA of all starting people, subsets may meet earlier. An upper continuation is
excluded when all paths already meet below that candidate. Each pair's degree still
uses the first meeting point on its own two paths, which may be nearer than the common
block of the entire selection. The comparison filter changes only visible branches,
not the global catalogue.</p>
<p>Larger searches run in a separate cancellable process; small search spaces are processed
directly. The relationship list has no silent sampling limit. Cancel stops running and
queued searches; completed catalogues remain cached. Search again retries cancelled or
failed searches. Cancellation or failure is not reported as absence of a relationship.
Changing documents discards old catalogues and pending results. Language changes and
comparison filters do not change paths. Strong pedigree collapse can significantly
increase search time and the number of results.</p>
<p>Previous and Next traverse a stable catalogue of distinct connections, ordered by
relative level, then total path length, and finally GEDCOM IDs and person sequences.
The greater shortest distance to the nearest MRCA supplies the baseline. MRCA−n is the
greater actual path length of this connection minus the baseline, with a minimum of zero.
For baseline −4/−4, paths of five and four parent steps yield MRCA−1. Different paths
to the same ancestor couple may therefore appear at different levels. A, B, C distinguish
connections at one level; at the initial level these are MRCA-A and MRCA-B.</p>
<p>The counter shows Connection i of N. Show all connections at this level starts unchecked.
Checking it displays all new paths of the current level together; navigation then switches
between such levels and the counter shows Level i of N. Each view remembers its position.
Empty and repeated levels are skipped. Previous is disabled at the beginning and Next at
the end, where the last connection remains visible.</p>
<p>Position 0 is the <b>Connection overview</b>. It follows the active comparison
and view filters. Each row gives the number and degree of one path. Clicking a
row selects its comparison person and switches to that individual path. With
MRCA of all starting people, the full group remains the basis of the calculation.
Long overviews are split into pages.</p>
<p>The comparison selector also limits navigation. With All, matching labels for the pairs
are traversed together. A pair without a path at that position shows a message instead of
repeating an earlier connection. Counts within each section belong to that pair.
With MRCA of all starting people, the catalogue still belongs to the entire selection,
independently of the comparison filter.</p>
<p>Checkbox and language changes do not affect calculation rules. Turning on Show connection
or opening a new file starts navigation at the overview at position 0. Navigation, labels and the checkbox are disabled without
Show connection. A 2-pixel line separates combined paths and a 4-pixel line separates pairs.</p>
<p>Each connecting person gets a separate line with names and known life years. A known baptism
year is marked baptised if no birth year exists. Unknown years are not invented. Stars adapt to
field width and surround the common ancestor block. Interface dividers resize the information area.</p>
<h2 id="render">11. Layout, fast attempt, graphics and export</h2>
<p>Layout generation runs in a separate process, keeping the progress window responsive.
Cancel, Escape and closing that window latch cancellation for the current run.
The interface checks the request every 100 ms and also acts directly on the click.
On Windows it stops the process group belonging to that run, including Graphviz;
it does not have to wait for an external call to return. These intervals are not an
operating-system real-time guarantee. Discarded partial results are not displayed.
Project data, calculated person selection and routing rules remain unchanged;
unrelated running programs are not terminated.</p>
<p>The family-node engine arranges generations and families and creates orthogonal routes.
Partner connections share a family route. A couple's visible children branch from one family
junction. Parent outlets go sideways towards an immediately adjacent partner or downwards.
Child inlets preferably enter from above; obstacles may require other permitted connections.
Parents and children receive a descending generation order.</p>
<p>People reached at different levels from different starting people are placed together.
Historical year information can assist placement. Estimated internal time values are layout
metadata and are not displayed as GEDCOM life data.</p>
<p>Graphics → Spacing… configures object clearance, parallel line spacing and generation gaps.
Dense regions may need extra routing space automatically. Unresolved routing produces an error.
A spacing value does not guarantee a particular drawing size.</p>
<p>Between different families, the parallel line spacing also applies from bends
and endpoints to the other line. Right-angle crossings remain possible with
enough clearance from these points.</p>
<p>Fast attempt starts with limited searches; if a compliant result cannot be verified, the
full engine takes the same person selection. Place additional partners directly alongside
where possible checks free neighbour positions for extra partners without further visible
connections, moving only suitable boxes when allowed.</p>
<p><b>Layout → Speed up collision checks</b> uses the positions of person boxes and
reserved segments to select obstacles within the relevant clearance of each segment.
The same collision rules apply. Projects save this setting. All four Layout menu options
are enabled for new projects.</p>
<p>Graphics → Appearance… contains box scale, junction diameter, child and partner edge colours
and thicknesses, MRCA colour and box fills. <b>MRCA person box fill</b> applies to the
selected common ancestors, not everyone along the connection. Priority is starting-person
fill, then MRCA fill, then sex-based fill. This includes selected older connections and
common ancestors of all starting people. Connection and marriage-loop diagrams use this
colour for their specified common ancestors. Ordinary ancestors without MRCA analysis
are not indiscriminately marked. The colour is saved with the project and shared by
preview, SVG and PDF. F/M follows GEDCOM sex, independently of marriage records.</p>
<p>Preview, SVG and PDF use the same visible route segments. PDF saves the entire drawing on
one appropriately sized page. Printing on paper may require scaling in the print application.</p>
<h2 id="debug">12. Diagnostics and investigation</h2>
<p>Layout → Debug information / operation log shows active rules, counts by calculation step
and each person's origin. Layout adds boxes, routes, visible segments and messages.
Routing time shows the total and individual times of all routing attempts, excluding person placement.
Internal search contexts can be much larger than the actual display selection.</p>
<p>Click a route segment for edge IDs, people, family, parent role, provenance, coordinates,
the complete route and associated family nodes. Multiple edge IDs on a segment can represent
an intentionally shared family section. This report and a marked screenshot are useful for investigation.</p>
<h2 id="storage">13. Projects, backups, migration and language</h2>
<p>Projects archive the imported GEDCOM and store starting people, individual rules, sibling
and partner rules, MRCA mode and limit, and graphic settings. Calculation and layout do not
rewrite the source. File provides project creation, opening, last-project loading, saving,
backup, backup-folder selection, source checks and restoration.</p>
<p>Check / update GEDCOM source… compares an updated file and adopts it as a new project source.
Check IDs and rules afterwards: IDs must match the GEDCOM version in use.</p>
<p>The earlier Connecting side lines option was merged into MRCA.
An old project with active side lines but no active MRCA migrates to MRCA = All with the former
side-line limit as its maximum. Existing active MRCA options take priority. In either case,
the old per-person selection becomes an all-pairs comparison. A message appears on migration;
saving records the unified MRCA settings.</p>
<p><b>Show connections between starting people</b> includes each edge on a path between
two selected starting people. A path can go up to ancestors and back down to descendants.
Going down to a common child and up to their other parent counts only if the child is
a starting person. A direct partnership counts as its own link whenever partner bridges
are enabled. Each route visits a person at most once. The MRCA depth limit applies only to MRCA. The intermediate-person
limit applies to each path, even if a shorter route links the same two starting people.
The bridge option and the limit are available while the connection search is enabled.
These settings are saved with the project.</p>
<p>The person-field connection list is a working view recalculated from imported ancestry when
selection changes. Help → Sprache / Language offers mutually exclusive German and English
choices. The choice is saved locally, not in the GEDCOM. Names, places, note contents and other
source data are never translated. Both Easy and Complex help are available offline in either language.</p>
"""


EASY_EN += """
<h2 id="analysis">9. Pedigree collapse, related partnerships and marriage loops</h2>
<p>The highlighted-person frame contains Relationships, Relative search and three analysis tabs. The three
analysis tabs examine the highlighted starting person's loaded biological ancestry,
independently of main network rules.</p>
<table><tr><th>Tab</th><th>Which question does it answer?</th></tr>
<tr><td>Pedigree collapse</td><td>Which ancestors occur through multiple paths, and how many ancestor positions do they occupy?</td></tr>
<tr><td>Related partnerships</td><td>Which recorded partners are biologically related to one another?</td></tr>
<tr><td>Marriage loops</td><td>Which common ancestors and separate branches connect these partners?</td></tr></table>
<p>Tooltips on tab headings and inside each page explain that particular view.
Analyze, Ancestry depth and the status display also have view-specific explanations.
Analyze prepares the respective list; a diagram is created only through Show paths
or Show loop.</p>
<ul><li><a name="implex"></a><b>Pedigree collapse:</b> lists ancestors reached through multiple descent paths.
An ancestor position is a place in the pedigree: two parents, four grandparents, eight
great-grandparents. One person can occupy multiple places. The generation table separates
possible and known positions, distinct people, repeated positions and unknown positions.
Research gaps are not proven pedigree collapse.</li>
<li><a name="related-partners"></a><b>Related partnerships:</b> lists biologically related ancestral partners and the
starting person's own related partners, including without a marriage event.
<b>Couple DNA relatedness / %</b> compares the two partners in the row.
Find connections opens the corresponding marriage-loop list.</li>
<li><a name="marriage-loops"></a><b>Marriage loops:</b> expand a partnership to examine its connections.
The <b>Couple DNA relatedness / %</b> column shows the pedigree estimate for the starting
couple and each ancestor couple on its own row. <b>F / %</b> refers to individuals. Select a child
entry and click Show loop. Its diagram is created only now, inside the frame. Back to list,
Previous/Next loop and Large view help explore the results. Large view offers SVG and PDF.
Use <b>Adopt current marriage loop</b> under Ancestors / connection paths to use the selected loop
as the basis for <b>Calculate ancestry network</b>.</li></ul>
<p>The separate ancestry depth affects only this analysis. All examines reachable ancestry.
Lists run in the background and can be cancelled; cancellation does not mean no matches
exist. Results and diagrams are cached during the session. Each ancestor group shows one
representative verified connection. Very large repeated-ancestor path sets are displayed
as an explicitly labelled sample of at most 100 paths. List paths shows these paths with
life years and Ahnentafel numbers. Double-click a repeated ancestor or click a diagram
person box for details. In life dates, ~ denotes a known baptism year when no birth year exists.</p>
"""

COMPLEX_EN += """
<h2 id="analysis">14. Separate ancestry analysis of the highlighted starting person</h2>
<p>Pedigree collapse, Related partnerships and Marriage loops are read-only views of
imported biological ancestry. Main network starting rules, MRCA filters, sibling and
partner additions do not control this analysis. Its own ancestry depth is synchronized
between analysis tabs but changes neither project settings nor the main network selection.</p>
<h3>The three perspectives and their tooltips</h3>
<p>Pedigree collapse concerns individual ancestors occupying several pedigree positions.
Related partnerships concerns recorded couples with shared biological ancestry.
Marriage loops concerns the actual paths from such a couple to their common ancestors.
Two people sharing ancestors do not form a marriage loop as a pair unless a partnership
between them is recorded.</p>
<p>Each tab has its own conceptual and usage explanation on the tab heading and page body.
Analyze explains the counts, partnership list or preparation of loop discovery for that view.
Ancestry depth and status explain their meaning in the current analysis. Field-specific
tooltips on tables, columns and buttons add detail; a generic relationship explanation
is not inherited by the analysis pages.</p>
<h3 id="implex">Pedigree collapse – ancestor positions and research gaps</h3>
<p>Position counts are passed to biological parents generation by generation. Multiple
paths to one GEDCOM ID occupy multiple positions. Duplicate FAM records of the same
biological link do not multiply counts. Known positions minus distinct people are repeated
positions; possible minus known positions are research gaps. The theoretical count is
2 to the power of the generation number. A person also counts as repeated when different
paths reach them in different generations.</p>
<p>All counts through the end of reachable ancestry. A finite limit counts positions only
up to that path length, including unknown positions at empty levels within the limit.
For partnerships, the limit selects the ancestry scope by shortest distance from the
starting person. A loop can have unequal path lengths inside this scope. Own partners
are examined with their correspondingly limited ancestry. Adoptive and foster links
are excluded from biological ancestry. An ancestry cycle produces an explanatory error.</p>
<h3 id="related-partners">Related partnerships</h3>
<p>Recorded partnerships are included when both people belong to the examined ancestry,
along with the starting person's own partnerships. A marriage event is not required.
Multiple family IDs for the same pair are grouped. The pair row gives the nearest known
biological relationship.</p>
<h3 id="marriage-loops">Marriage loops</h3>
<p>Concrete loops are examined only when expanding a pair. For each common ancestor,
the analysis checks whether two descent paths exist that share no person below that
ancestor. Shared upper parent continuations are therefore not counted again. An older
ancestor can still give a new connection through a genuinely separate branch; looking
only at shortest paths can hide this case.</p>
<p>One representative valid pair of paths is retained per common ancestor group.
Recorded common parent couples are grouped when their lower branches match. This does
not enumerate every possible path combination in a strongly collapsed pedigree. Each
entry's underlined degree uses its actual two paths and can differ from the pair-row degree.</p>
<p>DNA relatedness between partners uses all biological lines in the GEDCOM file,
including lines beyond the selected display depth. Half this value is the expected F
of a child they have together. The DNA column is blank for a single common ancestor.
An unavailable pair value is shown as n/a.</p>
<h3>Diagrams, limits and caches</h3>
<p>A diagram is created only through Show paths or Show loop. It contains verified biological
paths and recorded partnerships between included people. Existing colours, line widths,
box fills and junction sizes are reused; main-network MRCA highlighting is not applied.
The embedded view supports zoom and panning. Large view reuses completed geometry and
provides SVG and single-page PDF export.</p>
<p>To <b>Adopt current marriage loop</b>, select an entry beneath a couple or open its diagram.
That couple becomes the starting selection. The common ancestors, exact descent paths and
visible partnerships form the fixed core for <b>Calculate ancestry network</b>. Other rules
can be added afterward. <b>Undo adoption</b> restores the previous starting selection and rules.</p>
<p>Repeated-ancestor paths are loaded only on request, targeted to that ancestor, with at
most 100 displayed paths. An explicit sample message appears if further paths exist.
Statistical counts remain complete. List paths displays loaded paths with Ahnentafel
numbers where parent roles are unambiguous. Unknown years are not invented; ~ denotes
a known baptism year.</p>
<p>Analysis and routing run in separate cancellable processes. One click latches cancellation,
with an additional check every 100 ms. Cancellation and a depth-limited search are not
reported as complete negative findings. Completed lists and diagrams remain available.
Results, selections, scroll position and diagram zoom are retained per starting person
and depth for the session. Loading another GEDCOM invalidates these caches.</p>
"""

EASY_EN = EASY_EN.replace('<a href="#project">Projects</a>', '<a href="#project">Projects</a> · <a href="#analysis">Analysis</a>', 1)
COMPLEX_EN = COMPLEX_EN.replace('<a href="#debug">Diagnostics</a>', '<a href="#debug">Diagnostics</a> · <a href="#analysis">Analysis</a>', 1)

_LEGAL_HELP_EN = """
<h2 id="legal">License and contact</h2>
<p><b>Help → Legal notice and licenses…</b> displays contact details, the project license
and third-party notices. The program source code and its own documentation use the
<b>MIT License</b>, Copyright © 2026 Heiko Plaas. The complete English license text is
loaded from the included LICENSE file and can be read offline. Retain the copyright
and permission notice in copies or substantial portions of the software. No additional
mandatory on-screen credit is imposed.</p>
<p>Python, PySide6/Qt and Graphviz retain their own licenses. This project license does
not release imported GEDCOM files, personal data, third-party media or private projects.
Incomplete provider details are marked as a draft; the license page remains usable
independently. Addresses are never taken from genealogy data.</p>
"""
EASY_EN += _LEGAL_HELP_EN
COMPLEX_EN += _LEGAL_HELP_EN

_RELATIVE_SEARCH_PARTNERS_EN = """
<p>The default <b>List view</b> shows one row per match. Drag the edge of a column heading
to resize it. Click a heading to switch between ascending and descending order. Missing
values go last. In List view, <b>Copy contents</b>
copies the whole table, including its headers, as tab-separated text. Paste it into
Excel or LibreOffice Calc. If asked, select Tab as the column separator. Multiple
relationships appear in the same cell. Diagram links are omitted.</p>
<p><b>Open in new window</b> shows the active text or list view in a separate window
that you can maximize. The header shows the reference person with known life years, the relationship
searched, the generation range, the degree for collateral relationships, and the settings for both
sexes and spouses. Copying, diagram links, column resizing and sorting work there too.
The views share the sort order. Column widths can be set independently in each window.</p>
<p>Turn on <b>Show spouses</b> to see recorded partners to the right of each match,
including partnerships without a marriage event. <b>Calculate DNA relatedness</b>
shows the DNA relatedness of each match and displayed partner to the reference person.
<b>Couple DNA relatedness / %</b> compares the match with each partner. A dash indicates a match without a partner.</p>
<p>The right column shows the partner's closest
biological relationship to the highlighted reference person, even outside the degrees
selected for the search. A diagram is available when a path is found. The DNA relatedness
and inbreeding options also apply to partners. List view has separate partner columns for name,
relationship, DNA and F. For multiple partners, values appear in the same order down each column.
Partner columns sort by the first displayed partner. <b>n/a</b> indicates an unavailable
F coefficient. The match count reflects the search.</p>
"""
_RELATIVE_SEARCH_EASY_EN = """
<h2 id="relatives">Relative search</h2>
<p>Highlight a starting person on the right, then open <b>Relative search</b> on
the left. Select a relationship and click <b>Calculate</b>. The search covers the
entire loaded GEDCOM, independently of ancestry-network rules.</p>
<p><b>Generation level</b> and <b>Degree</b> are separate: grandfather →
great-grandfather → great-great-grandfather; uncle → great-uncle → great-great-uncle.
Degree selects the collateral relationship. For uncle/aunt searches, degree 2 means
a parent's first cousin, called a first cousin once removed in English. Degree
is disabled for direct ancestors and descendants.</p>
<p><b>Show both</b> includes both sexes, for example grandfather and grandmother.
<b>Male/Female cousin</b> searches the same generation. Enable <b>Range</b> to
search, for example, <b>from degree 4 to degree 6</b>. The <b>Generation level</b> row
has its own <b>Range</b>, such as grandfather through great-great-grandfather.
Both endpoints count.</p>
<p>Each person is listed once with available birth/baptism and death years.
<b>Show diagram</b> draws a matching path only on click. Multiple matching degrees
have separate diagram links. Back to results retains the list; Large view offers
SVG/PDF export. Search can be cancelled and changes no starting people or network rules.</p>
<p><b>Sort by</b> rearranges the current list by closest degree, surname, given name
or birth year. The lowest matching degree is used. Birth years are ascending,
with missing years sorted by surname at the end. Once calculated, <b>DNA relatedness</b>
and <b>F coefficient</b> can be sorted highest first, with missing values last.</p>
<p><b>Calculate DNA relatedness</b> shows the expected autosomal relationship
value from the pedigree. Additional biological lines can raise the value,
including relationships outside the searched degrees. The inherited amount may vary.</p>
"""
_RELATIVE_SEARCH_COMPLEX_EN = """
<h2 id="relatives">Relative search: scope, generations and degrees</h2>
<p>Sorting immediately changes the display order. <b>Closest degree</b> uses
each person's lowest matching degree. <b>Year of birth</b> uses the recorded
birth year. Missing or ambiguous years sort last, alphabetically by surname.</p>
<p>After calculating DNA values, <b>DNA relatedness</b> is available as a sort order.
The highest displayed values come first, and unavailable values sort last.
Partial values are sorted by their calculated amount.</p>
<p><b>Calculate DNA relatedness</b> runs a background calculation of the
autosomal additive relationship coefficient between the reference person and each
match. It expresses twice the kinship coefficient as a percentage. The recurrence
uses the recorded biological parents of both people and their full ancestry,
including older and additional maternal or paternal paths. Shared extensions
are not counted as separate connections. Relatedness between parents is included.</p>
<p>Unknown parents are treated as independent unrelated founders. When biological
parentage conflicts, the disputed parent slot is omitted and the estimate is
labelled as a partial value from unambiguous lines. These are pedigree
expectations. With extensive pedigree inbreeding the additive coefficient can
exceed 100%. The method is described in
<a href="https://doi.org/10.1186/s12711-015-0108-6">García-Cortés (2015), Equation 1</a>.</p>
<p>The highlighted starting person is the sole reference person. The search covers
biological relationships throughout the loaded GEDCOM, regardless of other starting
people, MRCA controls or network rules. Changing the reference or search controls
invalidates old results; calculation starts only on click. Search controls belong
to this independent view.</p>
<p><b>Relationship</b> offers grandfather, grandmother, father, mother, son,
daughter, uncle, aunt, niece, nephew, male cousin and female cousin. <b>Show both</b>
includes both sexes. Unknown sex is not assigned to a category. Marital, adoptive
and foster links do not create biological matches. Half-relatives can qualify
through a shared biological parent.</p>
<p><b>Generation level</b> changes generational removal independently of degree:
grandfather → great-grandfather → great-great-grandfather, or uncle → great-uncle →
great-great-uncle. Son/daughter extend to grandchildren and great-grandchildren.
Up to 15 additional levels are available. For cousins this control is disabled:
that selection means the same generation. Removed relationships can instead be
searched using the uncle/aunt or nephew/niece categories.</p>
<p><b>Degree</b> follows cousin degree and the German avuncular convention,
not civil-law distance. Cousin degree 1 means first cousin. Uncle/aunt degree 1
means a parent's sibling; degree 2 means a parent's first cousin (first cousin
once removed). Generation level independently increases the removal. Results use
normal English terms such as first cousin once removed. Degree and range are
disabled for direct ancestors and descendants. Degrees 1 through 30 are available.</p>
<p><b>Range</b> enables <b>To degree</b> or <b>To level</b> in its own row.
Both endpoints count. The upper endpoint cannot be below the lower one. Turning off
the range selects just one value in that row. For uncle/aunt and nephew/niece searches,
turning on both ranges searches every selected combination.</p>
<p>The algorithm requires actual biological paths of the specified lengths.
The two branches may share no person below the common ancestor. Mere older
continuations of an already shared branch therefore do not create additional
matches. Other independent paths can qualify the same person at additional
degrees or generation levels even when a closer relationship exists. One example
path is retained per person and combination of degree and generation level.</p>
<p>Results are grouped by person. Names and life years remain GEDCOM data; ~ denotes
a known baptism year when no birth year exists. Each underlined matching relationship
has its own diagram link. The diagram uses that stored witness, groups suitable common
parent pairs and adds no extra ancestors. It is generated only on click, with layout
cancellation, large view, person details, SVG and single-page PDF export.</p>
<p>The search uses a separate cancellable process. Cancellation is latched and late
results from obsolete requests are ignored. No matches is a normal result. Biological
ancestry cycles are reported as data errors. GEDCOM data, network rules and the starting
list remain unchanged.</p>
"""
EASY_EN += _RELATIVE_SEARCH_EASY_EN + _RELATIVE_SEARCH_PARTNERS_EN
COMPLEX_EN += _RELATIVE_SEARCH_COMPLEX_EN + _RELATIVE_SEARCH_PARTNERS_EN

EASY_EN += """
<h2 id="groups">Global Group search</h2>
<p>In <b>Person search</b>, switch between the <b>Individuals</b> and <b>Group search</b>
tabs. Group search works independently of starting people. Choose a birth-year range
and <b>All</b>, <b>Cousins</b> or <b>Uncle / nephew</b>.
The latter includes aunts and nieces.</p>
<p>For cousins and uncle/nephew, select one degree or use <b>Range</b> to include,
for example, degrees 3 through 5. Both endpoints are included. Uncle/nephew means
one generation removed; German degree 2 means a parent's first cousin.</p>
<p><b>All members mutually related</b> requires every pair in a group to match the criteria.
Without it, connection chains are sufficient. In <b>All</b>, <b>Blood relatives only</b>
forms biologically connected groups. Turn it off to list everyone in the range together,
even when unrelated.</p>
<p><b>Group siblings together</b> combines siblings with equivalent connections.
Four siblings on each cousin side then form one cousin group of eight people instead
of many pairs. Siblings on one side need not be cousins of each other. The birth-year
range and requested degree between sides still apply.</p>
<p><b>Calculate</b> starts the cancellable search. Expand groups and double-click members
for details. People without matching relationships are listed separately. The year range
limits members, not older connecting ancestors. Name filters, starting people and main
network rules remain independent.</p>
<p><b>Use as starting people</b> appears next to every found group. One click adds
all members of that group. Existing starting people are not duplicated and retain
their rules. You can then adjust rules on the right and press <b>Calculate Ancestry
Network</b>. Switching between search tabs preserves filters and results.</p>
"""
COMPLEX_EN += """
<h2 id="groups">Global Group search: birth cohorts and grouping</h2>
<p><b>Person search</b> contains <b>Individuals</b> and <b>Group search</b> tabs.
No starting people are required; name, note and other Individuals filters do not apply
to Group search. Switching tabs preserves criteria and results. Group criteria are
retained for this application session, not stored as network rules or project state.</p>
<p>Only recorded, unambiguous birth years within the inclusive range qualify people as
members. Baptism dates, missing years, date intervals, open bounds such as BEF/AFT and
dual years are omitted. A recorded ABT, CAL or EST year is used as a year value; the search
does not infer dates. Biological connecting ancestors outside the range remain available.
Excluded people and nonbiological parent-child relationships are not used.</p>
<p>In <b>All</b> with <b>Blood relatives only</b>, a pair matches if one biologically
descends from the other or they share a biological ancestor. A partnership alone does not
qualify. Without this checkbox everyone in the range is listed together. The two specific
relationship modes always use biological relationships.</p>
<p><b>Cousins</b> of degree d require two branches of d+1 parent steps each.
<b>Uncle / nephew</b> requires d versus d+1 steps, regardless of sex and direction:
exactly one generation removed, not great-uncle levels. Degrees follow the German convention;
degree 2 means first cousin once removed. The branches must share no person below the common
ancestor. Mere older continuations of the same connection therefore do not create higher
degrees; independent additional paths may qualify at another degree. <b>Range</b> accepts
any degree between the inclusive endpoints, up to 30. A matching pair counts only once,
regardless of the number of paths.</p>
<p>Without <b>All members mutually related</b>, connected components are returned: A–B and B–C
may form a group even when A–C does not match. With it, every maximal group in which every
pair matches is returned. Groups can overlap; a single MRCA shared by everyone is not
required. Unmatched people are listed separately. Group search is neither a complete
connection matrix nor an automatic change to the starting list.</p>
<p><b>Use as starting people</b> appears directly next to each found group. It adds
all group members in one operation while preserving other starting people and their
individual rules. Duplicates, including members of overlapping groups, are skipped.
New members receive the usual defaults (no ancestors and no descendants). The number
of newly added and already present members is displayed. The main network calculation
does not start automatically; use <b>Calculate Ancestry Network</b> afterwards.
Simply selecting a result row or opening person details does not adopt the entire group.</p>
<p><b>Group siblings together</b> is off by default. When enabled, siblings with the
same recorded biological parents and the same matching connections outside their sibling
branch are treated as one unit before group enumeration. Four siblings on each cousin side
thus form one group of eight people instead of 16 pair combinations. With <b>All members mutually related</b>, relationships between units must match the requested degree; this rule
does not apply within a sibling unit. A connection unique to one sibling is never attributed
to the others. Half-siblings with different recorded parents and people with no recorded
parents are not indiscriminately combined. No extra people outside the birth-year range
are added. In the unrestricted list (All without Blood relatives only), this option is disabled.</p>
<p>The search uses a separate cancellable process. Criteria changes, GEDCOM replacement
and closing the application cancel pending requests and discard obsolete replies.
Simply switching tabs preserves the running search and its results. Biological
ancestry cycles are explicit data errors. More than 10,000 pairwise matching groups requires
a narrower search, with no incomplete result returned. Large results load group members
only when a group is expanded. Column widths are adjustable;
double-clicking a member opens the existing person details.</p>
"""

_COPY_HELP = "\n<h2 id=\"copy-results\">Copying analysis results to the clipboard</h2>\n<p>Every tab under <b>Highlighted starting person – Relationships</b> has <b>Copy contents</b>.\nIt copies the complete result text, not just selected or visible rows, omitting diagram links.\nRelationships and Relative search export their current calculated view and filters. Pedigree collapse\nincludes repeated ancestors and the generation table; Related partnerships includes the entire pair list.\nMarriage loops includes every pair's child entries, even if never expanded. Missing entries are computed\nin a cancellable background process; cancellation or failure preserves the previous clipboard.\nThe selected ancestor depth still applies. No new diagrams are generated.</p>\n"
EASY_EN += _COPY_HELP
COMPLEX_EN += _COPY_HELP

_INBREEDING_EASY_EN = """
<h3 id="coefficient">Inbreeding coefficient</h3>
<p>Use <b>Layout → Round F/DNA</b> to set a maximum of 0 to 4 decimal places in all
desktop views and copied results. The default is 3.
Zero appears as 0% at 0 decimal places and as 0.0% otherwise. An unavailable F value appears as n/a.</p>
<p>Calculations and sorting use the original values.</p>
<p>In Marriage loops, the <b>F / %</b> column shows inbreeding coefficients in the order
of the names. In a couple row they refer to the two partners. In a loop row they refer
to the common ancestors. Select a loop to see the <b>F / %</b> column for every person in
that loop below the list. Drag the divider to adjust the height of this pane.
In Relationships and Relative search, turn on <b>Show inbreeding
coefficient</b>. Embedded diagrams display the numbers in a separate list.</p>
<p>In <b>Person search → Individuals</b>, the <b>F</b> button beside
<b>Only people with notes</b> starts a background calculation for the entire GEDCOM file.
When it finishes, the sortable <b>Inbreeding coeff.</b> column appears at the far right.
Search filters control which results are displayed.</p>
<p>The value describes shared ancestry between the person's biological parents.
It uses the entire loaded pedigree. For example, a child of parents who are
first cousins through a single line has an expected coefficient of 6.25%.</p>
"""
EASY_EN += _INBREEDING_EASY_EN
COMPLEX_EN += _INBREEDING_EASY_EN + """
<p>The coefficient is half the additive autosomal relationship coefficient of the
two parents. It accounts for all recorded biological paths, including older links
outside the display limits. An exact zero indicates that the recorded parental
lines show no shared ancestry. The coefficient is unavailable without two
unambiguous biological parents. A positive estimate based on unambiguous lines
is marked as partial when older parent records conflict. The DNA relatedness
value in Relative search compares the reference person directly with each match.</p>
"""

_LARGE_SEARCH_HELP = '<h2 id="large-search">Many starting people and limited screen height</h2>\n<p>For large search spaces the reduced relationship view finds the shortest independent connections directly,\nwithout storing every combination of individual ancestry paths first. Degree and path filters still apply.\nCommon upper parent continuations do not create extra connections.</p>\n<p>The complete connection matrix can grow extremely large for many starting people. Search spaces exceeding\n500,000 theoretically possible path combinations are rejected with an explanatory message; the reduced view\nremains available. A partial matrix is never presented as complete. Turning the matrix off restarts the reduced\nsearch. Background searches remain cancellable.</p>\n<p>If the left search and relationship area does not fit the window, scrollbars make it accessible.\nSplitters and search collapse/enlarge controls remain available.</p>'
EASY_EN += _LARGE_SEARCH_HELP
COMPLEX_EN += _LARGE_SEARCH_HELP

_RELATIONSHIP_MAX_HELP = '<p>The maximize button at the top right of the highlighted starting person’s relationship panel directly uses the full height on the left. Person search is temporarily hidden. Clicking again restores the previous split and search state; results and rules are retained.</p>'
EASY_EN += _RELATIONSHIP_MAX_HELP
COMPLEX_EN += _RELATIONSHIP_MAX_HELP

_NOTE_PLACE_SEARCH_HELP = '<h2 id="notes-search">Search notes and places</h2><p>In Person search, <b>Notes</b> searches personal note text, including linked GEDCOM notes. <b>Place</b> searches birth and death places and other personal event places, including baptism, burial and residence. A text fragment is sufficient; matching is case-insensitive. Both fields are AND-combined with all other populated search fields. “Only people with notes” remains available as an additional filter. Resetting search fields clears these fields too. Changing the interface language preserves search terms.</p>'
_NOTE_PLACE_SEARCH_HELP += """
<h3>Search alternatives and wildcards</h3>
<p>Separate alternatives within any search field with <b>OR</b>, for example
<code>Westermann OR Haumann</code>. Each completed field must match at least one
alternative. <b>%</b> matches zero or more characters. The pattern
<code>gro%e%Herrent%ey</code> matches Große Herrenthey and Grosse-Herrentey.
The year-of-birth field also supports expressions such as <code>18% OR 190%</code>.</p>
<p>A pattern containing % applies to the whole field value. Add % at the beginning
or end to allow characters before or after a match. The Place field checks each
recorded place separately.</p>
"""
EASY_EN += _NOTE_PLACE_SEARCH_HELP
COMPLEX_EN += _NOTE_PLACE_SEARCH_HELP

_LARGE_PDF_HELP = '<h2 id="large-pdf">Very large PDF drawings</h2><p>PDF export remains on one page. Very large drawings are uniformly reduced so that neither page dimension exceeds14,400 PDF points, allowing common PDF viewers to display the entire page. Text, lines and boxes remain vector graphics and can be zoomed. Routes, dots and boxes outside the reported canvas are included in the page bounds. Small drawings retain their scale. Preview geometry and the actual layout are unchanged.</p>'
EASY_EN += _LARGE_PDF_HELP
COMPLEX_EN += _LARGE_PDF_HELP

_LAYOUT_PROGRESS_HELP = '''
<h2 id="layout-progress">Layout progress and time limit</h2>
<p>The progress window shows the placement attempt and the current step.
During partner and child routing it displays which connection is being processed.
That counter restarts on each new attempt.</p>
<p>The total time limit defaults to 10 minutes and can be set from 1 to 120 minutes.
Changes take effect immediately, measured from the beginning of the run, and are
saved for future runs. All attempts share the same limit. When the limit expires,
layout calculation stops and the message shows the last reported step. Person
selection and network calculation are retained.</p>
'''
EASY_EN += _LAYOUT_PROGRESS_HELP
COMPLEX_EN += _LAYOUT_PROGRESS_HELP

EASY_EN = index_help(EASY_EN, english=True)
COMPLEX_EN = index_help(COMPLEX_EN, english=True)
