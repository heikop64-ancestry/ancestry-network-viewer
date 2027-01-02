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
    (people, full, half, unrelated, cousins, ancestors, with_partners, english,
     with_metrics, family_f, path_metrics, without_dna) = results
    assert imported == {"people": 11, "families": 8, "version": "5.5.1"}
    assert [person["id"] for person in people] == ["@A@"]
    assert full["paths"][0]["term"] == "Cousin 1. Grades"
    assert [p["id"] for p in full["paths"][0]["ancestors"]] == ["@G1@", "@G2@"]
    assert [p["id"] for p in full["paths"][0]["left"]] == ["@A@", "@P1@"]
    assert [p["id"] for p in full["paths"][0]["right"]] == ["@P2@", "@B@"]
    assert half["paths"][0]["term"] == "Halb-Cousine 1. Grades"
    assert not unrelated["paths"]
    assert set(cousins["people"]) == {"@B@", "@C@"}
    assert set(ancestors["people"]) == {"@P1@", "@G1@", "@G2@"}
    partners = {partner["person"]["id"]: partner for partner in with_partners["comparison"]["partners"]}
    assert full["details"]["@P1@"]["term"] == "Vater"
    assert "partners" not in full["details"]["@P1@"]
    assert "coupleDna" not in partners["@C@"] and "dna" not in partners["@C@"]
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
    assert path_metrics["comparison"]["dna"] == "12,5 %"
    assert not {"@G1@", "@G2@"} & path_metrics["details"].keys()
    daniel = path_metrics["details"]["@P1@"]
    assert daniel["term"] == "Vater" and daniel["dna"] == "50 %"
    assert daniel["partners"][0]["person"]["name"] == "Selma Weg"
    assert daniel["partners"][0]["dna"] == "0,0 %" and daniel["partners"][0]["coupleDna"] == "0,0 %"
    hanno = without_dna["people"]["@B@"]
    assert "dna" not in hanno and all("dna" not in p and "coupleDna" not in p for p in hanno["partners"])
    print(json.dumps([imported, *results]))
