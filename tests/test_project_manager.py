from pathlib import Path
import json
import shutil
import zipfile

import pytest

from project import ProjectManager, ProjectError

FIXTURE = Path(__file__).parents[1] / "examples" / "demo.ged"


def test_create_project_archives_gedcom_byte_exactly(tmp_path):
    project_dir = tmp_path / "Projekt"
    manager = ProjectManager.create(project_dir, FIXTURE, "Testprojekt")
    archived = manager.archived_source_path
    assert archived.read_bytes() == FIXTURE.read_bytes()
    assert manager.project_file.exists()
    reopened = ProjectManager.open(manager.project_file)
    assert reopened.project_name == "Testprojekt"
    assert reopened.check_external_source().status == "unchanged"


def test_external_source_change_is_detected_without_overwriting_archive(tmp_path):
    source = tmp_path / "source.ged"
    source.write_bytes(FIXTURE.read_bytes())
    manager = ProjectManager.create(tmp_path / "Projekt", source)
    archived_before = manager.archived_source_path.read_bytes()
    source.write_bytes(source.read_bytes() + b"\n")
    status = manager.check_external_source()
    assert status.status == "changed"
    assert manager.archived_source_path.read_bytes() == archived_before


def test_missing_external_source_does_not_break_project_archive(tmp_path):
    source = tmp_path / "source.ged"
    shutil.copyfile(FIXTURE, source)
    manager = ProjectManager.create(tmp_path / "Projekt", source)
    source.unlink()
    assert manager.check_external_source().status == "missing"
    manager.verify_archived_source()


def test_adopt_update_archives_new_version_and_keeps_old(tmp_path):
    source = tmp_path / "source.ged"
    shutil.copyfile(FIXTURE, source)
    manager = ProjectManager.create(tmp_path / "Projekt", source)
    old_archive = manager.archived_source_path
    source.write_bytes(source.read_bytes() + b"\n")
    version = manager.adopt_gedcom_update(source)
    assert version == 2
    assert manager.archived_source_path.read_bytes() == source.read_bytes()
    assert old_archive.exists()
    assert len(manager.manifest["source_versions"]) == 2


def test_backup_is_valid_and_does_not_include_itself(tmp_path):
    source = tmp_path / "source.ged"
    shutil.copyfile(FIXTURE, source)
    manager = ProjectManager.create(tmp_path / "Projekt", source)
    backup_dir = tmp_path / "external_backups"
    manager.set_backup_directory(backup_dir)
    backup = manager.create_backup()
    assert backup.is_file()
    with zipfile.ZipFile(backup) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert any(name.endswith(".projekt.json") for name in names)
        assert any(name.endswith("original_001.ged") for name in names)
        assert all("external_backups" not in name for name in names)


def test_nonempty_project_folder_is_not_overwritten(tmp_path):
    project_dir = tmp_path / "Projekt"
    project_dir.mkdir()
    marker = project_dir / "important.txt"
    marker.write_text("keep", encoding="utf-8")
    with pytest.raises(ProjectError):
        ProjectManager.create(project_dir, FIXTURE)
    assert marker.read_text(encoding="utf-8") == "keep"


def test_project_manifest_is_valid_json(tmp_path):
    manager = ProjectManager.create(tmp_path / "Projekt", FIXTURE)
    payload = json.loads(manager.project_file.read_text(encoding="utf-8"))
    assert payload["schema_version"] == 1
    assert payload["active_source_version"] == 1
    assert payload["state"]["start_person_rules"] == {}


def test_backup_can_be_restored_to_a_new_folder(tmp_path):
    source = tmp_path / "source.ged"
    shutil.copyfile(FIXTURE, source)
    manager = ProjectManager.create(tmp_path / "Projekt", source, "Wiederherstellung")
    backup = manager.create_backup()
    destination = tmp_path / "Restore"
    restored_file = ProjectManager.restore_backup(backup, destination)
    restored = ProjectManager.open(restored_file)
    assert restored.project_name == "Wiederherstellung"
    assert restored.archived_source_path.read_bytes() == FIXTURE.read_bytes()
    # Restored projects are self-contained: old external paths are provenance only.
    assert restored.active_source.get("external_path") is None
    assert restored.active_source.get("origin_external_path") == str(source.resolve())
    assert restored.check_external_source().status == "detached"


def test_compare_gedcom_detects_changed_source_hash(tmp_path):
    source = tmp_path / "source.ged"
    shutil.copyfile(FIXTURE, source)
    manager = ProjectManager.create(tmp_path / "Projekt", source)
    source.write_bytes(source.read_bytes() + b"\n")
    from gedcom import import_gedcom
    diff = manager.compare_gedcom(source, import_gedcom(source))
    assert diff.old_sha256 != diff.new_sha256
    assert not diff.added_people
    assert not diff.removed_people


def test_missing_source_can_be_relinked_only_to_identical_bytes(tmp_path):
    source = tmp_path / "source.ged"
    replacement = tmp_path / "replacement.ged"
    shutil.copyfile(FIXTURE, source)
    shutil.copyfile(FIXTURE, replacement)
    manager = ProjectManager.create(tmp_path / "Projekt", source)
    source.unlink()
    manager.relink_external_source(replacement)
    assert manager.check_external_source().status == "unchanged"
    replacement.write_bytes(replacement.read_bytes() + b"\n")
    with pytest.raises(ProjectError):
        manager.relink_external_source(replacement)


def test_compare_gedcom_reports_non_person_records(tmp_path):
    source = tmp_path / "source.ged"
    shutil.copyfile(FIXTURE, source)
    manager = ProjectManager.create(tmp_path / "Projekt", source)
    source.write_bytes(source.read_bytes() + b"\n0 @N999999@ NOTE Neuer Quellenhinweis\n")
    from gedcom import import_gedcom
    diff = manager.compare_gedcom(source, import_gedcom(source))
    assert "NOTE:@N999999@" in diff.added_other_records
    assert diff.has_changes


def test_restore_rejects_zip_path_traversal(tmp_path):
    malicious = tmp_path / "malicious.zip"
    with zipfile.ZipFile(malicious, "w") as archive:
        archive.writestr("../outside.txt", "do not write")
    destination = tmp_path / "restore"
    with pytest.raises(ProjectError):
        ProjectManager.restore_backup(malicious, destination)
    assert not (tmp_path / "outside.txt").exists()


def test_restored_backup_uses_archived_gedcom_and_detaches_old_external_path(tmp_path):
    source = tmp_path / "source.ged"
    shutil.copyfile(FIXTURE, source)
    manager = ProjectManager.create(tmp_path / "Projekt", source, "Snapshot")
    backup = manager.create_backup()
    # Change the old external file after the backup was created.
    source.write_bytes(source.read_bytes() + b"\n0 @N999999@ NOTE later change\n")
    destination = tmp_path / "Restored"
    restored_file = ProjectManager.restore_backup(backup, destination)
    restored = ProjectManager.open(restored_file)
    assert restored.archived_source_path.read_bytes() == FIXTURE.read_bytes()
    assert restored.active_source.get("external_path") is None
    assert restored.active_source.get("origin_external_path") == str(source.resolve())
    assert restored.check_external_source().status == "detached"
    restored.verify_archived_source()
