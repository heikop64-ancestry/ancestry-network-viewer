from gedcom.model import Family, GedcomDocument, GedcomNode, Person
import genealogy_rules_report


def _document():
    doc = GedcomDocument(people={xref: Person(xref=xref) for xref in
                                 ("@A@", "@B@", "@P@", "@Q@", "@G@", "@AUNT@")})
    for xref, father, children in (
        ("@FA@", "@P@", ["@A@"]),
        ("@FB@", "@Q@", ["@B@"]),
        ("@FG@", "@G@", ["@P@", "@Q@", "@AUNT@"]),
    ):
        doc.families[xref] = Family(
            xref=xref, husband_xref=father, child_xrefs=children,
            raw_record=GedcomNode(0, "FAM", xref=xref),
        )
    return doc


def test_cli_supports_sibling_filters_side_line_switches_and_provenance(monkeypatch, capsys):
    monkeypatch.setattr(genealogy_rules_report, "import_gedcom", lambda _path: _document())

    exit_code = genealogy_rules_report.main([
        "fake.ged",
        "--start", "@A@", "none", "none",
        "--start", "@B@", "none", "none",
        "--siblings-boundary1", "-2",
        "--siblings-after", "all",
        "--side-lines-for", "@A@",
        "--side-lines-boundary2", "-1",
        "--show-provenance",
    ])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Zusammengeführt: 6 Personen, 5 biologische Eltern-Kind-Kanten" in output
    assert "vor=none, nach=all" in output
    assert "aktiviert für @A@" in output
    assert "Geschwister-Provenienz:" in output
    assert "Seitenlinien-Provenienz:" in output
    # The common grandparent is two steps back, so the strict −1 limit must
    # exclude this side-line connection even though siblings add its people.
    assert "@A@ -> @B@" not in output
    genealogy_rules_report.main([
        "fake.ged", "--start", "@A@", "none", "none",
        "--start", "@B@", "none", "none", "--side-lines-for", "@A@",
        "--side-lines-boundary2", "-2", "--show-provenance",
    ])
    assert "@A@ -> @B@" in capsys.readouterr().out


def test_cli_keeps_existing_rule_totals_when_new_options_are_omitted(monkeypatch, capsys):
    monkeypatch.setattr(genealogy_rules_report, "import_gedcom", lambda _path: _document())

    genealogy_rules_report.main(["fake.ged", "--start", "@A@", "none", "none"])

    output = capsys.readouterr().out
    assert "Zusammengeführt: 1 Personen, 0 biologische Eltern-Kind-Kanten" in output
    assert "aktiviert für keine Startpersonen" in output


def test_cli_help_exposes_new_options(capsys):
    parser = genealogy_rules_report.build_parser()
    help_text = parser.format_help()
    assert "--siblings-boundary1" in help_text
    assert "--siblings-before" in help_text
    assert "--siblings-after" in help_text
    assert "--side-lines-for" in help_text
    assert "--side-lines-boundary2" in help_text
    assert "--show-provenance" in help_text
    assert "--mrca" in help_text
    assert "--mrca-mode" in help_text


def test_cli_can_report_all_or_youngest_mrca_connections(monkeypatch, capsys):
    monkeypatch.setattr(genealogy_rules_report, "import_gedcom", lambda _path: _document())

    exit_code = genealogy_rules_report.main([
        "fake.ged",
        "--start", "@A@", "all", "none",
        "--start", "@B@", "all", "none",
        "--mrca", "--mrca-mode", "youngest", "--show-provenance",
    ])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "MRCA: Modus youngest; 1 verbundene Paare, 1 ausgewählte gemeinsame Vorfahren" in output
    assert "@A@ <-> @B@: @G@; Distanzen 2/2; Wertung (4, 2)" in output
