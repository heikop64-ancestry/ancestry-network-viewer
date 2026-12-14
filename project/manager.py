"""Transactional project storage for the Ahnentafel Generator.

The original GEDCOM is never edited. Each adopted source version is archived
byte-for-byte inside the project. The JSON project manifest is written
atomically so an interrupted save cannot leave a half-written project file.
"""
from __future__ import annotations
from i18n import tr

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any
import hashlib
import json
import os
import shutil
import uuid
import zipfile

APP_VERSION = "0.8.0"
PROJECT_SCHEMA_VERSION = 1


class ProjectError(RuntimeError):
    """Raised for invalid or incomplete project operations."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + f".{uuid.uuid4().hex}.tmp")
    try:
        with temp.open("wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass


def _record_fingerprint(node: Any) -> str:
    """Hash a parsed GEDCOM record including every retained raw line."""
    digest = hashlib.sha256()

    def visit(item: Any) -> None:
        digest.update((item.raw_line or "").encode("utf-8", errors="surrogatepass"))
        digest.update(b"\n")
        for child in item.children:
            visit(child)

    visit(node)
    return digest.hexdigest()


@dataclass(frozen=True)
class SourceStatus:
    status: str  # unchanged | metadata_changed_same_content | changed | missing
    external_path: str
    archived_path: str
    expected_sha256: str
    actual_sha256: str | None = None
    message: str = ""


@dataclass(frozen=True)
class GedcomDiff:
    added_people: tuple[str, ...]
    removed_people: tuple[str, ...]
    changed_people: tuple[str, ...]
    added_families: tuple[str, ...]
    removed_families: tuple[str, ...]
    changed_families: tuple[str, ...]
    added_other_records: tuple[str, ...]
    removed_other_records: tuple[str, ...]
    changed_other_records: tuple[str, ...]
    old_sha256: str
    new_sha256: str

    @property
    def has_changes(self) -> bool:
        return any((self.added_people, self.removed_people, self.changed_people,
                    self.added_families, self.removed_families, self.changed_families,
                    self.added_other_records, self.removed_other_records, self.changed_other_records)) or self.old_sha256 != self.new_sha256


class ProjectManager:
    """Owns one project directory and its JSON manifest."""

    def __init__(self, project_file: str | Path, manifest: dict[str, Any]):
        self.project_file = Path(project_file).resolve()
        self.root = self.project_file.parent
        self.manifest = manifest
        self._validate_manifest()

    @classmethod
    def create(cls, project_dir: str | Path, gedcom_path: str | Path,
               project_name: str | None = None) -> "ProjectManager":
        source = Path(gedcom_path).expanduser().resolve()
        if not source.is_file():
            raise ProjectError(tr('GEDCOM-Datei nicht gefunden: {0}', f'{source}'))
        root = Path(project_dir).expanduser().resolve()
        if root.exists() and any(root.iterdir()):
            raise ProjectError(tr('Der ausgewählte Projektordner ist nicht leer.'))
        root.mkdir(parents=True, exist_ok=True)
        name = (project_name or root.name or tr('Mein Stammbaum')).strip()
        safe_name = "".join(c for c in (name or tr('Mein Stammbaum')) if c not in '<>:\"/\\|?*').strip().rstrip(".")
        safe_name = safe_name or tr('Mein Stammbaum')
        project_file = root / f"{safe_name}.projekt.json"
        if project_file.exists():
            raise ProjectError(tr('Projektdatei existiert bereits: {0}', f'{project_file}'))

        from gedcom import import_gedcom
        parsed_source = import_gedcom(source)
        stat = source.stat()
        digest = sha256_file(source)
        archive_rel = "gedcom/original_001.ged"
        archive_path = root / archive_rel
        archive_path.parent.mkdir(parents=True, exist_ok=True)
        # Copy through a temporary file; archive is byte-identical to source.
        temp_archive = archive_path.with_suffix(archive_path.suffix + ".tmp")
        try:
            shutil.copyfile(source, temp_archive)
            if sha256_file(temp_archive) != digest:
                raise ProjectError(tr('Integritätsprüfung der GEDCOM-Archivkopie fehlgeschlagen.'))
            os.replace(temp_archive, archive_path)
        finally:
            temp_archive.unlink(missing_ok=True)

        manifest: dict[str, Any] = {
            "schema_version": PROJECT_SCHEMA_VERSION,
            "application_version": APP_VERSION,
            "project_id": str(uuid.uuid4()),
            "project_name": safe_name,
            "created_at": _utc_now(),
            "updated_at": _utc_now(),
            "active_source_version": 1,
            "source_versions": [{
                "version": 1,
                "external_path": str(source),
                "original_filename": source.name,
                "archive_path": archive_rel,
                "size_bytes": stat.st_size,
                "mtime_ns": stat.st_mtime_ns,
                "sha256": digest,
                "gedcom_version": parsed_source.version,
                "adopted_at": _utc_now(),
            }],
            "state": {
                "start_person_ids": [],
                "start_person_rules": {},
                "global_settings": {},
                "manual_corrections": {},
            },
            "layouts": [],
            "calculations": [],
            "backup": {
                "directory": "backups",
                "interval_days": 1,
                "keep_count": 10,
                "last_backup_at": None,
            },
        }
        manager = cls(project_file, manifest)
        manager.save()
        return manager

    @classmethod
    def open(cls, project_file: str | Path) -> "ProjectManager":
        path = Path(project_file).expanduser().resolve()
        if not path.is_file():
            raise ProjectError(tr('Projektdatei nicht gefunden: {0}', f'{path}'))
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ProjectError(tr('Projektdatei kann nicht gelesen werden: {0}', f'{exc}')) from exc
        manager = cls(path, manifest)
        manager.verify_archived_source()
        return manager

    def _validate_manifest(self) -> None:
        if not isinstance(self.manifest, dict):
            raise ProjectError(tr('Ungültige Projektdatei: Wurzelobjekt fehlt.'))
        schema = self.manifest.get("schema_version")
        if schema != PROJECT_SCHEMA_VERSION:
            raise ProjectError(
                tr('Nicht unterstützte Projektversion {0}; erwartet wird {1}.', f'{schema!r}', f'{PROJECT_SCHEMA_VERSION}')
            )
        if not self.manifest.get("source_versions"):
            raise ProjectError(tr('Projekt enthält keine archivierte GEDCOM-Version.'))
        if not self.active_source:
            raise ProjectError(tr('Aktive GEDCOM-Version fehlt.'))

    @property
    def active_source(self) -> dict[str, Any]:
        version = self.manifest.get("active_source_version")
        return next((s for s in self.manifest.get("source_versions", [])
                     if s.get("version") == version), {})

    @property
    def archived_source_path(self) -> Path:
        rel = self.active_source.get("archive_path", "")
        path = (self.root / rel).resolve()
        if not path.is_relative_to(self.root):
            raise ProjectError(tr('Projektdatei enthält einen ungültigen Archivpfad.'))
        return path

    @property
    def project_name(self) -> str:
        return str(self.manifest.get("project_name", self.root.name))

    def verify_archived_source(self) -> None:
        source = self.active_source
        path = self.archived_source_path
        if not path.is_file():
            raise ProjectError(tr('Archivierte GEDCOM-Quelldatei fehlt: {0}', f'{path}'))
        actual = sha256_file(path)
        if actual != source.get("sha256"):
            raise ProjectError(tr('Die archivierte GEDCOM-Datei ist beschädigt (SHA-256 stimmt nicht).'))

    def check_external_source(self) -> SourceStatus:
        source = self.active_source
        external_value = source.get("external_path")
        expected = str(source.get("sha256", ""))
        archived = str(self.archived_source_path)
        if not external_value:
            return SourceStatus("detached", "", archived, expected,
                                message=tr('Wiederhergestelltes Projekt: Die archivierte GEDCOM-Version ist die aktive Datenquelle. Es ist keine externe Quelldatei verknüpft.'))
        external = Path(external_value)
        if not external.is_file():
            return SourceStatus("missing", str(external), archived, expected,
                                message=tr('Die ursprüngliche GEDCOM-Datei ist nicht erreichbar. Das Projektarchiv bleibt verfügbar.'))
        stat = external.stat()
        actual = sha256_file(external)
        if actual != expected:
            return SourceStatus("changed", str(external), archived, expected, actual,
                                tr('Die externe GEDCOM-Datei wurde inhaltlich verändert.'))
        if stat.st_size != source.get("size_bytes") or stat.st_mtime_ns != source.get("mtime_ns"):
            return SourceStatus("metadata_changed_same_content", str(external), archived, expected, actual,
                                tr('Dateimetadaten haben sich geändert, der Dateiinhalt ist aber identisch.'))
        return SourceStatus("unchanged", str(external), archived, expected, actual,
                            tr('Die externe GEDCOM-Datei ist unverändert.'))

    def save(self) -> None:
        self.manifest["updated_at"] = _utc_now()
        data = (json.dumps(self.manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
        _atomic_write_bytes(self.project_file, data)

    def update_state(self, **values: Any) -> None:
        state = self.manifest.setdefault("state", {})
        state.update(values)
        self.save()

    def compare_gedcom(self, new_path: str | Path, new_document: Any) -> GedcomDiff:
        """Compare person/family records by GEDCOM xref and retained raw content."""
        from gedcom import import_gedcom

        candidate = Path(new_path).expanduser().resolve()
        if not candidate.is_file():
            raise ProjectError(tr('Neue GEDCOM-Datei nicht gefunden: {0}', f'{candidate}'))
        old_doc = import_gedcom(self.archived_source_path)
        if new_document is None:
            new_document = import_gedcom(candidate)

        def hashes(records: dict[str, Any]) -> dict[str, str]:
            return {xref: _record_fingerprint(person.raw_record)
                    for xref, person in records.items() if person.raw_record is not None}

        old_people, new_people = hashes(old_doc.people), hashes(new_document.people)
        old_fams, new_fams = hashes(old_doc.families), hashes(new_document.families)

        def other_record_hashes(document: Any) -> dict[str, str]:
            counts: dict[str, int] = {}
            result: dict[str, str] = {}
            for record in document.records:
                if record.tag in ("INDI", "FAM"):
                    continue
                counts[record.tag] = counts.get(record.tag, 0) + 1
                key = f"{record.tag}:{record.xref}" if record.xref else f"{record.tag}:#{counts[record.tag]}"
                result[key] = _record_fingerprint(record)
            return result

        old_other = other_record_hashes(old_doc)
        new_other = other_record_hashes(new_document)
        old_source = self.active_source
        return GedcomDiff(
            tuple(sorted(new_people.keys() - old_people.keys())),
            tuple(sorted(old_people.keys() - new_people.keys())),
            tuple(sorted(x for x in old_people.keys() & new_people.keys() if old_people[x] != new_people[x])),
            tuple(sorted(new_fams.keys() - old_fams.keys())),
            tuple(sorted(old_fams.keys() - new_fams.keys())),
            tuple(sorted(x for x in old_fams.keys() & new_fams.keys() if old_fams[x] != new_fams[x])),
            tuple(sorted(new_other.keys() - old_other.keys())),
            tuple(sorted(old_other.keys() - new_other.keys())),
            tuple(sorted(x for x in old_other.keys() & new_other.keys() if old_other[x] != new_other[x])),
            str(old_source.get("sha256", "")), sha256_file(candidate),
        )

    def adopt_gedcom_update(self, new_path: str | Path, gedcom_version: str = "") -> int:
        """Archive a new source version. Caller must obtain user confirmation first."""
        source = Path(new_path).expanduser().resolve()
        if not source.is_file():
            raise ProjectError(tr('GEDCOM-Datei nicht gefunden: {0}', f'{source}'))
        # Parse and snapshot before mutating the project, so invalid input or
        # failed backup cannot replace the last known-good project state.
        from gedcom import import_gedcom
        parsed = import_gedcom(source)
        self.create_backup()
        digest = sha256_file(source)
        stat = source.stat()
        next_version = max(int(s.get("version", 0)) for s in self.manifest["source_versions"]) + 1
        archive_rel = f"gedcom/original_{next_version:03d}.ged"
        archive_path = self.root / archive_rel
        archive_path.parent.mkdir(parents=True, exist_ok=True)
        temp = archive_path.with_suffix(archive_path.suffix + ".tmp")
        try:
            shutil.copyfile(source, temp)
            if sha256_file(temp) != digest:
                raise ProjectError(tr('Integritätsprüfung der neuen GEDCOM-Archivkopie fehlgeschlagen.'))
            os.replace(temp, archive_path)
        finally:
            temp.unlink(missing_ok=True)
        self.manifest["source_versions"].append({
            "version": next_version,
            "external_path": str(source),
            "original_filename": source.name,
            "archive_path": archive_rel,
            "size_bytes": stat.st_size,
            "mtime_ns": stat.st_mtime_ns,
            "sha256": digest,
            "gedcom_version": parsed.version or gedcom_version,
            "adopted_at": _utc_now(),
        })
        self.manifest["active_source_version"] = next_version
        self.save()
        return next_version

    def relink_external_source(self, new_path: str | Path) -> None:
        """Relink a missing source only when its bytes match the archived version."""
        path = Path(new_path).expanduser().resolve()
        if not path.is_file():
            raise ProjectError(tr('GEDCOM-Datei nicht gefunden: {0}', f'{path}'))
        digest = sha256_file(path)
        if digest != self.active_source.get("sha256"):
            raise ProjectError(tr('Die ausgewählte Datei hat einen anderen Inhalt als die archivierte GEDCOM-Version.'))
        stat = path.stat()
        self.active_source["external_path"] = str(path)
        self.active_source["original_filename"] = path.name
        self.active_source["size_bytes"] = stat.st_size
        self.active_source["mtime_ns"] = stat.st_mtime_ns
        self.save()

    def set_backup_directory(self, directory: str | Path) -> None:
        path = Path(directory).expanduser().resolve()
        if path == self.root:
            raise ProjectError(tr('Der Projektordner selbst kann nicht als Sicherungsordner verwendet werden.'))
        path.mkdir(parents=True, exist_ok=True)
        self.manifest.setdefault("backup", {})["directory"] = str(path)
        self.save()

    def create_backup(self) -> Path:
        """Create an atomic ZIP backup; backup output is excluded from itself."""
        backup_cfg = self.manifest.setdefault("backup", {})
        configured = Path(backup_cfg.get("directory", "backups"))
        backup_dir = configured if configured.is_absolute() else self.root / configured
        backup_dir = backup_dir.expanduser().resolve()
        backup_dir.mkdir(parents=True, exist_ok=True)
        if not os.access(backup_dir, os.W_OK):
            raise ProjectError(tr('Sicherungsordner ist nicht beschreibbar: {0}', f'{backup_dir}'))
        try:
            backup_inside = backup_dir.relative_to(self.root)
        except ValueError:
            backup_inside = None
        project_bytes = 0
        for candidate in self.root.rglob("*"):
            if not candidate.is_file():
                continue
            rel_candidate = candidate.relative_to(self.root)
            if backup_inside is not None and (rel_candidate == backup_inside or backup_inside in rel_candidate.parents):
                continue
            if not candidate.name.endswith(".tmp"):
                project_bytes += candidate.stat().st_size
        free_bytes = shutil.disk_usage(backup_dir).free
        if free_bytes < project_bytes + 1024 * 1024:
            raise ProjectError(
                tr('Nicht genügend freier Speicherplatz im Sicherungsziel. Benötigt werden ungefähr {0} MB.', f'{project_bytes / (1024 * 1024):.1f}')
            )

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        target = backup_dir / f"{self.project_name}_{timestamp}.zip"
        temp = target.with_suffix(".zip.tmp")
        backup_dir_inside = None
        try:
            backup_dir_inside = backup_dir.relative_to(self.root)
        except ValueError:
            pass
        try:
            with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
                for file in sorted(self.root.rglob("*")):
                    if not file.is_file() or file == temp or file == target:
                        continue
                    rel = file.relative_to(self.root)
                    if backup_dir_inside is not None and (rel == backup_dir_inside or backup_dir_inside in rel.parents):
                        continue
                    if file.name.endswith(".tmp"):
                        continue
                    archive.write(file, rel.as_posix())
            # Validate archive before publishing it.
            with zipfile.ZipFile(temp, "r") as archive:
                bad = archive.testzip()
                if bad:
                    raise ProjectError(tr('ZIP-Sicherung ist beschädigt: {0}', f'{bad}'))
            os.replace(temp, target)
        except Exception:
            temp.unlink(missing_ok=True)
            raise

        backup_cfg["last_backup_at"] = _utc_now()
        self.save()
        keep = max(1, int(backup_cfg.get("keep_count", 10)))
        backups = sorted(backup_dir.glob(f"{self.project_name}_*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in backups[keep:]:
            try:
                old.unlink()
            except OSError:
                pass
        return target


    @staticmethod
    def restore_backup(backup_file: str | Path, destination_dir: str | Path) -> Path:
        """Safely restore a project ZIP into a new/empty directory.

        The active project is never overwritten. The caller opens the returned
        project file after inspecting the restored copy.
        """
        archive_path = Path(backup_file).expanduser().resolve()
        destination = Path(destination_dir).expanduser().resolve()
        if not archive_path.is_file():
            raise ProjectError(tr('Sicherungsdatei nicht gefunden: {0}', f'{archive_path}'))
        if destination.exists() and not destination.is_dir():
            raise ProjectError(tr('Wiederherstellungsziel ist kein Ordner.'))
        if destination.exists() and any(destination.iterdir()):
            raise ProjectError(tr('Wiederherstellungsordner ist nicht leer.'))
        destination.mkdir(parents=True, exist_ok=True)
        temp_root = destination / f".restore_{uuid.uuid4().hex}"
        temp_root.mkdir(parents=True, exist_ok=False)
        try:
            with zipfile.ZipFile(archive_path, "r") as archive:
                bad = archive.testzip()
                if bad:
                    raise ProjectError(tr('Sicherungsdatei ist beschädigt: {0}', f'{bad}'))
                for member in archive.infolist():
                    member_name = member.filename
                    member_path = PurePosixPath(member_name)
                    if (member_path.is_absolute() or ".." in member_path.parts
                            or "\\" in member_name or (member_path.parts and ":" in member_path.parts[0])):
                        raise ProjectError(tr('Sicherungsdatei enthält einen unzulässigen Pfad.'))
                archive.extractall(temp_root)
            manifests = list(temp_root.glob("*.projekt.json"))
            if len(manifests) != 1:
                raise ProjectError(tr('Sicherung enthält nicht genau eine Projektdatei.'))
            manager = ProjectManager.open(manifests[0])
            manager.verify_archived_source()
            # A restored backup is a self-contained snapshot. Detach the old
            # machine-specific source path so it cannot be mistaken for the
            # active source or silently imported during a later source check.
            active = manager.active_source
            if active.get("external_path"):
                active["origin_external_path"] = active["external_path"]
            active["external_path"] = None
            manager.save()
            manager.verify_archived_source()
            # Move the validated project contents into the chosen destination.
            for item in temp_root.iterdir():
                shutil.move(str(item), str(destination / item.name))
            restored = destination / manifests[0].name
            return restored
        except Exception:
            shutil.rmtree(destination, ignore_errors=True)
            raise
        finally:
            shutil.rmtree(temp_root, ignore_errors=True)
