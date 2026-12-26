"""Permanent deletion of an artwork and all of its files."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from artwall.art_root.scanner import file_sha256, has_image_name, scan_art_root
from artwall.artworks.record import ArtworkRecord, without_path
from artwall.catalog.files.removing import CatalogRemover
from artwall.catalog.store import Catalog
from artwall.deleting.filesystem import DeletionFiles, DeletionRecoveryError
from artwall.scanning.lifecycle import ScanManager


@dataclass(frozen=True)
class DeleteExpectation:
    """The work identity and places the user confirmed."""

    sha256: str
    places: tuple[str, ...]


class DeletionError(Exception):
    """A deletion could not be completed."""


class ArtworkNotFoundError(DeletionError):
    """The artwork is not in the current catalog."""


class ArtworkChangedError(DeletionError):
    """The work or one of its files changed after the confirmation."""


class ArtworkDeleter:
    """Delete a whole artwork through one public operation."""

    def __init__(
        self,
        art_root: Path,
        data_dir: Path,
        catalog: Catalog,
        scan_manager: ScanManager,
        remover: CatalogRemover | None = None,
    ) -> None:
        self._art_root = art_root.resolve()
        self._catalog = catalog
        self._scan_manager = scan_manager
        self._remover = remover or CatalogRemover(catalog.data_dir)
        self._files = DeletionFiles(self._art_root, data_dir)

    def delete(self, artwork_id: str, expected: DeleteExpectation) -> None:
        """Delete every place and sidecar of the confirmed artwork."""
        self._scan_manager.delete_artwork(lambda: self._delete(artwork_id, expected))

    def recover(self) -> None:
        """Restore or finish deletions interrupted before or after the commit."""
        if not self._art_root.is_dir():
            return
        for deletion in self._files.pending():
            committed = self._remover.was_committed(deletion.journal.stem)
            self._files.recover(deletion, committed=committed)

    def _delete(self, artwork_id: str, expected: DeleteExpectation) -> None:
        record = self._catalog.get(artwork_id)
        if record is None:
            missing = self._remover.get_missing(artwork_id)
            if missing is None:
                raise ArtworkNotFoundError(artwork_id)
            if missing.sha256 != expected.sha256 or {
                place.relative_path for place in missing.places
            } != set(expected.places):
                raise ArtworkChangedError(artwork_id)
            if self._fresh_places(expected.sha256):
                raise ArtworkChangedError(artwork_id)
            self._delete_missing(artwork_id, expected)
            return
        if record.sha256 != expected.sha256 or {
            place.relative_path for place in record.places
        } != set(expected.places):
            raise ArtworkChangedError(artwork_id)
        if self._fresh_places(record.sha256) != set(expected.places):
            raise ArtworkChangedError(artwork_id)
        targets, expected_hashes = self._targets(record)
        staged = self._files.stage(
            targets,
            artwork_id=record.id,
            sha256=record.sha256,
            expected_hashes=expected_hashes,
        )
        try:
            self._files.verify(staged, committed=False)
            removed = self._remover.delete(
                record.id,
                sha256=expected.sha256,
                places=expected.places,
                operation_id=staged.journal.stem,
            )
            if removed is None:
                raise ArtworkChangedError(record.id)
        except DeletionRecoveryError:
            raise
        except BaseException:
            self._files.recover(staged, committed=False)
            raise
        self._files.recover(staged, committed=True)

    def _delete_missing(self, artwork_id: str, expected: DeleteExpectation) -> None:
        id_ = without_path(artwork_id)
        targets, expected_hashes = self._missing_targets(id_, expected)
        staged = self._files.stage(
            targets,
            artwork_id=id_,
            sha256=expected.sha256,
            expected_hashes=expected_hashes,
        )
        try:
            self._files.verify(staged, committed=False)
            removed = self._remover.delete(
                id_,
                sha256=expected.sha256,
                places=expected.places,
                operation_id=staged.journal.stem,
            )
            if removed is None:
                raise ArtworkChangedError(id_)
        except DeletionRecoveryError:
            raise
        except BaseException:
            self._files.recover(staged, committed=False)
            raise
        self._files.recover(staged, committed=True)

    def _fresh_places(self, sha256: str) -> set[str]:
        """Find identical files as the art root is now, including new ones."""
        if not self._art_root.is_dir():
            return set()
        stored = self._catalog.stored_records()
        return {
            record.relative_path
            for record in scan_art_root(self._art_root, reuse=stored.of)
            if record.sha256 == sha256
        }

    def _cataloged_paths(self) -> set[Path]:
        paths: set[Path] = set()
        for path in self._remover.places():
            try:
                paths.add(self._resolve(path))
            except ValueError:
                # A symlink is present on disk and is covered by the directory
                # candidates; only missing cataloged paths need this set.
                continue
        return paths

    def _targets(self, record: ArtworkRecord) -> tuple[list[Path], dict[Path, str]]:
        if not record.places:
            raise ArtworkChangedError(record.id)
        images: list[Path] = []
        expected_hashes: dict[Path, str] = {}
        for place in record.places:
            image = self._target(place.relative_path, record.id)
            if place.missing or not image.is_file():
                raise ArtworkChangedError(record.id)
            if file_sha256(image) != record.sha256:
                raise ArtworkChangedError(record.id)
            images.append(image)
            expected_hashes[image] = record.sha256
        cataloged = self._cataloged_paths()
        sidecars: list[Path] = []
        for image in images:
            sidecar = image.with_suffix(".json")
            if sidecar.exists() or sidecar.is_symlink():
                resolved = self._target(
                    sidecar.relative_to(self._art_root).as_posix(), record.id
                )
                if not self._sidecar_in_use(resolved, images, cataloged):
                    sidecars.append(resolved)
                    expected_hashes[resolved] = file_sha256(resolved)
        return list(dict.fromkeys([*images, *sidecars])), expected_hashes

    def _sidecar_in_use(
        self, sidecar: Path, images: list[Path], cataloged: set[Path]
    ) -> bool:
        targets = set(images)
        candidates = {*sidecar.parent.iterdir(), *cataloged}
        return any(
            candidate != sidecar
            and has_image_name(candidate)
            and self._same_sidecar(candidate, sidecar)
            and candidate not in targets
            for candidate in candidates
        )

    @staticmethod
    def _same_sidecar(candidate: Path, sidecar: Path) -> bool:
        other = candidate.with_suffix(".json")
        try:
            return other.samefile(sidecar)
        except OSError:
            return other == sidecar

    def _missing_targets(
        self, artwork_id: str, expected: DeleteExpectation
    ) -> tuple[list[Path], dict[Path, str]]:
        image_paths = [self._target(path, artwork_id) for path in expected.places]
        images: list[Path] = []
        expected_hashes: dict[Path, str] = {}
        for image in image_paths:
            if image.exists():
                if not image.is_file() or file_sha256(image) != expected.sha256:
                    raise ArtworkChangedError(artwork_id)
                images.append(image)
                expected_hashes[image] = expected.sha256
        cataloged = self._cataloged_paths()
        sidecars: list[Path] = []
        for image in image_paths:
            sidecar = image.with_suffix(".json")
            if sidecar.exists() or sidecar.is_symlink():
                resolved = self._target(
                    sidecar.relative_to(self._art_root).as_posix(), artwork_id
                )
                if not self._sidecar_in_use(resolved, image_paths, cataloged):
                    sidecars.append(resolved)
                    expected_hashes[resolved] = file_sha256(resolved)
        return list(dict.fromkeys([*images, *sidecars])), expected_hashes

    def _target(self, relative_path: str, artwork_id: str) -> Path:
        try:
            return self._resolve(relative_path)
        except ValueError as error:
            raise ArtworkChangedError(artwork_id) from error

    def _resolve(self, relative_path: str) -> Path:
        relative = PurePosixPath(relative_path)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Artwork path escapes the art root")
        unresolved = self._art_root.joinpath(*relative.parts)
        if unresolved.is_symlink():
            raise ValueError("Artwork path is a symlink")
        resolved = unresolved.resolve()
        try:
            resolved.relative_to(self._art_root)
        except ValueError as error:
            raise ValueError("Artwork path escapes the art root") from error
        return resolved
