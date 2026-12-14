"""Crash-safe, step-level checkpoints for long genealogical calculations."""
from __future__ import annotations
from i18n import tr

from pathlib import Path
from typing import Any
import hashlib
import json
import os
import uuid

from .manager import ProjectError, _atomic_write_bytes, _utc_now


class CalculationCheckpointStore:
    """Stores only complete step outputs, never half-finished calculations."""

    def __init__(self, project_root: str | Path, run_id: str):
        self.project_root = Path(project_root).resolve()
        self.run_id = str(run_id)
        self.run_dir = self.project_root / "berechnungen" / self.run_id
        self.checkpoint_dir = self.run_dir / "checkpoints"
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.checkpoint_dir / "index.json"
        self.index = self._load_index()

    def _load_index(self) -> dict[str, Any]:
        if not self.index_path.exists():
            return {"run_id": self.run_id, "created_at": _utc_now(), "checkpoints": []}
        try:
            data = json.loads(self.index_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ProjectError(tr('Checkpoint-Index ist nicht lesbar: {0}', f'{exc}')) from exc
        if data.get("run_id") != self.run_id:
            raise ProjectError(tr('Checkpoint-Index gehört zu einem anderen Berechnungslauf.'))
        return data

    @staticmethod
    def _fingerprint(value: Any) -> str:
        encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def write_complete_step(self, step_id: str, payload: Any, *,
                            gedcom_sha256: str, rules_fingerprint: str,
                            software_version: str) -> Path:
        """Atomically persist a completed step and then publish its index entry."""
        safe_id = "".join(c for c in step_id if c.isalnum() or c in "-_" ).strip("-_")
        if not safe_id:
            raise ValueError(tr('step_id muss mindestens ein alphanumerisches Zeichen enthalten'))
        body = {
            "step_id": safe_id,
            "complete": True,
            "completed_at": _utc_now(),
            "gedcom_sha256": gedcom_sha256,
            "rules_fingerprint": rules_fingerprint,
            "software_version": software_version,
            "payload": payload,
        }
        encoded = (json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
        checksum = hashlib.sha256(encoded).hexdigest()
        filename = f"{safe_id}.json"
        path = self.checkpoint_dir / filename
        _atomic_write_bytes(path, encoded)
        entry = {
            "step_id": safe_id,
            "file": filename,
            "sha256": checksum,
            "gedcom_sha256": gedcom_sha256,
            "rules_fingerprint": rules_fingerprint,
            "software_version": software_version,
            "complete": True,
            "completed_at": body["completed_at"],
        }
        self.index["checkpoints"] = [e for e in self.index.get("checkpoints", []) if e.get("step_id") != safe_id]
        self.index["checkpoints"].append(entry)
        index_bytes = (json.dumps(self.index, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
        _atomic_write_bytes(self.index_path, index_bytes)
        return path

    def reusable_steps(self, *, gedcom_sha256: str, rules_fingerprint: str,
                       software_version: str | None = None) -> list[str]:
        reusable: list[str] = []
        for entry in self.index.get("checkpoints", []):
            if not entry.get("complete"):
                continue
            if entry.get("gedcom_sha256") != gedcom_sha256 or entry.get("rules_fingerprint") != rules_fingerprint:
                continue
            if software_version is not None and entry.get("software_version") != software_version:
                continue
            path = self.checkpoint_dir / entry.get("file", "")
            if not path.is_file():
                continue
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != entry.get("sha256"):
                continue
            try:
                payload = json.loads(data)
            except json.JSONDecodeError:
                continue
            if payload.get("complete") is True and payload.get("step_id") == entry.get("step_id"):
                reusable.append(entry["step_id"])
        return reusable

    def read_step(self, step_id: str, *, gedcom_sha256: str,
                  rules_fingerprint: str, software_version: str | None = None) -> Any:
        if step_id not in self.reusable_steps(gedcom_sha256=gedcom_sha256,
                                              rules_fingerprint=rules_fingerprint,
                                              software_version=software_version):
            raise ProjectError(tr('Kein gültiger wiederverwendbarer Zwischenstand für Schritt {0} vorhanden.', f'{step_id!r}'))
        entry = next(e for e in self.index["checkpoints"] if e["step_id"] == step_id)
        data = json.loads((self.checkpoint_dir / entry["file"]).read_text(encoding="utf-8"))
        return data["payload"]
