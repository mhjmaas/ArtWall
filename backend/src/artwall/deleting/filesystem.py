"""Staging files for a permanent artwork deletion.

The journal is written before the first rename. A staged file has a hidden name in
its original directory, so scans skip it and a crash can be recovered later.
"""

from __future__ import annotations

import json
import os
import secrets
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from artwall.art_root.scanner import file_sha256, has_image_name


@dataclass(frozen=True)
class StagedFile:
    original: Path
    staged: Path
    sha256: str | None = None


@dataclass(frozen=True)
class StagedDeletion:
    journal: Path
    artwork_id: str
    files: tuple[StagedFile, ...]
    sha256: str | None = None


class DeletionRecoveryError(RuntimeError):
    """Recovery would overwrite a file that appeared after staging."""


class DeletionFiles:
    """Stage a set of files and finish or undo the staged deletion."""

    def __init__(self, art_root: Path, data_dir: Path) -> None:
        self._art_root = art_root.resolve()
        self._journal_folder = data_dir / "files-being-deleted"

    def stage(
        self,
        paths: list[Path],
        *,
        artwork_id: str,
        sha256: str | None = None,
        expected_hashes: Mapping[Path, str] | None = None,
    ) -> StagedDeletion:
        """Move every path aside, or restore everything already moved."""
        id_ = secrets.token_hex(16)
        journal = self._journal_folder / f"{id_}.json"
        staged_files: list[StagedFile] = []
        for index, original in enumerate(paths):
            staged = original.with_name(f".artwall-deleting-{id_}-{index}")
            if original.is_symlink() or not original.is_file():
                raise DeletionRecoveryError(original)
            actual_hash = file_sha256(original)
            if expected_hashes is not None and original in expected_hashes:
                expected_hash = expected_hashes[original]
            elif sha256 is not None and has_image_name(original):
                expected_hash = sha256
            else:
                expected_hash = actual_hash
            if actual_hash != expected_hash:
                raise DeletionRecoveryError(original)
            staged_files.append(StagedFile(original, staged, expected_hash))
        deletion = StagedDeletion(journal, artwork_id, tuple(staged_files), sha256)
        try:
            self._journal_folder.mkdir(parents=True, exist_ok=True)
            self._write_journal(deletion)
            for staged_file in staged_files:
                os.replace(staged_file.original, staged_file.staged)
        except BaseException:
            self.recover(deletion, committed=False)
            raise
        return deletion

    def pending(self) -> list[StagedDeletion]:
        """Read every staged deletion left by an interrupted operation."""
        if not self._journal_folder.is_dir():
            return []
        pending: list[StagedDeletion] = []
        for journal in sorted(self._journal_folder.glob("*.json")):
            told = json.loads(journal.read_text(encoding="utf-8"))
            if told.get("version") != 1 or not isinstance(told.get("files"), list):
                raise ValueError(f"Invalid deletion journal: {journal}")
            files = tuple(
                StagedFile(
                    self._path(entry["original"]),
                    self._path(entry["staged"]),
                    entry.get("sha256"),
                )
                for entry in told["files"]
            )
            pending.append(
                StagedDeletion(
                    journal=journal,
                    artwork_id=str(told["artwork_id"]),
                    files=files,
                    sha256=told.get("sha256"),
                )
            )
        return pending

    def verify(self, deletion: StagedDeletion, *, committed: bool = False) -> None:
        """Check that staged bytes are still the bytes that were confirmed."""
        for staged_file in deletion.files:
            staged_there = (
                staged_file.staged.exists() or staged_file.staged.is_symlink()
            )
            if staged_there:
                path = staged_file.staged
            elif not committed:
                path = staged_file.original
            else:
                continue
            if not path.exists() and not path.is_symlink():
                if not committed:
                    raise DeletionRecoveryError(path)
                continue
            if (
                path.is_symlink()
                or staged_file.sha256 is None
                or file_sha256(path) != staged_file.sha256
            ):
                raise DeletionRecoveryError(path)

    def recover(self, deletion: StagedDeletion, *, committed: bool) -> None:
        """Recover one journal without overwriting a newer original file."""
        self.verify(deletion, committed=committed)
        if not committed:
            for staged_file in deletion.files:
                original_there = (
                    staged_file.original.exists() or staged_file.original.is_symlink()
                )
                staged_there = (
                    staged_file.staged.exists() or staged_file.staged.is_symlink()
                )
                if original_there and staged_there:
                    raise DeletionRecoveryError(staged_file.original)
        if committed:
            self.finish(deletion)
        else:
            self.restore(deletion)

    def restore(self, deletion: StagedDeletion) -> None:
        """Put staged files back and forget the operation."""
        for staged_file in reversed(deletion.files):
            if staged_file.staged.exists() or staged_file.staged.is_symlink():
                os.replace(staged_file.staged, staged_file.original)
        deletion.journal.unlink(missing_ok=True)

    def finish(self, deletion: StagedDeletion) -> None:
        """Permanently remove staged files and forget the operation."""
        for staged_file in deletion.files:
            staged_file.staged.unlink(missing_ok=True)
        deletion.journal.unlink(missing_ok=True)

    def _path(self, value: str) -> Path:
        relative = PurePosixPath(value)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Deletion journal path escapes the art root")
        unresolved = self._art_root.joinpath(*relative.parts)
        if unresolved.is_symlink():
            raise ValueError("Deletion journal path is a symlink")
        resolved = unresolved.resolve()
        try:
            resolved.relative_to(self._art_root)
        except ValueError as error:
            raise ValueError("Deletion journal path escapes the art root") from error
        return resolved

    def _write_journal(self, deletion: StagedDeletion) -> None:
        told = {
            "version": 1,
            "artwork_id": deletion.artwork_id,
            "sha256": deletion.sha256,
            "files": [
                {
                    "original": file.original.relative_to(self._art_root).as_posix(),
                    "staged": file.staged.relative_to(self._art_root).as_posix(),
                    "sha256": file.sha256,
                }
                for file in deletion.files
            ],
        }
        new = deletion.journal.with_suffix(".new")
        with new.open("w", encoding="utf-8") as file:
            json.dump(told, file)
            file.flush()
            os.fsync(file.fileno())
        new.replace(deletion.journal)
