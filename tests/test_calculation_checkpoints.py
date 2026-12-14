from pathlib import Path

from project import CalculationCheckpointStore


def test_complete_checkpoint_is_reusable_for_matching_inputs(tmp_path):
    store = CalculationCheckpointStore(tmp_path, "run_001")
    store.write_complete_step(
        "import", {"people": 10}, gedcom_sha256="abc",
        rules_fingerprint="rules1", software_version="0.6.0",
    )
    assert store.reusable_steps(gedcom_sha256="abc", rules_fingerprint="rules1") == ["import"]
    assert store.read_step("import", gedcom_sha256="abc", rules_fingerprint="rules1") == {"people": 10}


def test_checkpoint_is_not_reused_after_input_change(tmp_path):
    store = CalculationCheckpointStore(tmp_path, "run_001")
    store.write_complete_step(
        "import", {"people": 10}, gedcom_sha256="abc",
        rules_fingerprint="rules1", software_version="0.6.0",
    )
    assert store.reusable_steps(gedcom_sha256="def", rules_fingerprint="rules1") == []
    assert store.reusable_steps(gedcom_sha256="abc", rules_fingerprint="rules2") == []


def test_corrupt_checkpoint_is_ignored(tmp_path):
    store = CalculationCheckpointStore(tmp_path, "run_001")
    path = store.write_complete_step(
        "import", {"people": 10}, gedcom_sha256="abc",
        rules_fingerprint="rules1", software_version="0.6.0",
    )
    path.write_text("broken", encoding="utf-8")
    assert store.reusable_steps(gedcom_sha256="abc", rules_fingerprint="rules1") == []
