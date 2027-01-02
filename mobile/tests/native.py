"""Generate expected results under the desktop's Python runtime."""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1])]

from core import dispatch


if __name__ == "__main__":
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    imported = json.loads(dispatch("load", json.dumps({
        "path": str(HERE / "synthetic.ged"), "language": "de",
    })))
    results = [json.loads(dispatch(operation, json.dumps(payload))) for operation, payload in cases]
    people, full, half, unrelated, cousins, ancestors, with_partners, english, with_metrics, family_f = results
    assert imported == {"people": 10, "families": 7, "version": "5.5.1"}
    assert [person["id"] for person in people] == ["@A@"]
    assert full["paths"][0]["term"] == "Cousin 1. Grades"
    assert [p["id"] for p in full["paths"][0]["ancestors"]] == ["@G1@", "@G2@"]
    assert [p["id"] for p in full["paths"][0]["left"]] == ["@A@", "@P1@"]
    assert [p["id"] for p in full["paths"][0]["right"]] == ["@P2@", "@B@"]
    assert half["paths"][0]["term"] == "Halb-Cousine 1. Grades"
    assert not unrelated["paths"]
    assert set(cousins["people"]) == {"@B@", "@C@"}
    assert set(ancestors["people"]) == {"@P1@", "@G1@", "@G2@"}
    partners = {partner["person"]["id"]: partner for partner in with_partners["partners"]}
    assert "partners" not in full
    assert partners["@C@"]["term"] == "Halb-Cousine 1. Grades"
    assert partners["@C@"]["path"] == half["paths"][0]
    assert partners["@D@"]["path"] is None
    assert english["paths"][0]["term"] == "half 1st cousin"
    assert "dna" not in cousins["orders"] and "inbreeding" not in cousins["orders"]
    assert with_metrics["orders"]["birth"] == ["@C@", "@B@"]
    assert with_metrics["orders"]["dna"] == ["@B@", "@C@"]
    assert "inbreeding" not in with_metrics["orders"]
    hanno = with_metrics["people"]["@B@"]
    assert hanno["dna"] == "12,5 %" and hanno["inbreeding"] == "n/a"
    irma = next(partner for partner in hanno["partners"] if partner["person"]["id"] == "@C@")
    assert irma["dna"] == "6,25 %" and irma["coupleDna"] == "6,25 %"
    assert irma["inbreeding"] == "n/a" and irma["term"] == "Halb-Cousine 1. Grades"
    assert family_f["orders"]["inbreeding"][0] == "@P1@"
    assert family_f["people"]["@P1@"]["inbreeding"] == "0,0 %"
    print(json.dumps([imported, *results]))
