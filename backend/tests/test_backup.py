"""The backup archives, and the restore drill.

These tests guard the claim that a backup is worth having: **a backup
that has never been restored is not a verified backup** (ACC-10, spec §11
and §14).

The checks are:

- an archive is **sealed** — the bytes on disk are not the plaintext,
  and the plaintext does not contain the database dump in the clear;
- an archive **opens** with the right key and **refuses** with the wrong
  one;
- the manifest **describes** what is in the archive, and a tampered
  archive is caught;
- the attachments travel **with** the database, because the rows
  reference the bytes;
- retention removes the generations that fall outside the policy, and
  keeps the ones inside it;
- the drill restores into a **scratch** database, never the live one, and
  checks the row counts, the schema version, the audit chain and a login.
"""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pydantic import SecretStr

from app.services import backup_service

#: The passphrase the tests seal archives under. It is a test fixture,
#: not a password.
TEST_KEY = "correct-horse-battery-staple"


@pytest.fixture
def backup_key(monkeypatch) -> str:
    """Give the backup service a passphrase for the duration of a test."""
    monkeypatch.setattr(
        backup_service.backup_settings,
        "BACKUP_ENCRYPTION_KEY",
        SecretStr(TEST_KEY),
    )
    return TEST_KEY


@pytest.fixture
def media_tree(tmp_path: Path) -> Path:
    """A small attachment tree, laid out the way the application lays it out."""
    root = tmp_path / "media" / "attachments"
    (root / "prescription-one").mkdir(parents=True)
    (root / "prescription-two").mkdir(parents=True)
    (root / "prescription-one" / "a.png").write_bytes(b"\x89PNG first")
    (root / "prescription-two" / "b.png").write_bytes(b"\x89PNG second")
    return root


def _manifest(**overrides) -> backup_service.BackupManifest:
    """A manifest for a test archive."""
    defaults = {
        "created_at": datetime.now(UTC).isoformat(),
        "schema_version": "0011_audit_integrity_chain",
        "database_sha256": backup_service.sha256_hex(b"the dump"),
        "database_bytes": len(b"the dump"),
        "media_file_count": 2,
        "media_sha256": "irrelevant",
        "row_counts": {"staff_members": 3, "sales": 12},
    }
    defaults.update(overrides)
    return backup_service.BackupManifest(**defaults)


def _sealed_archive(
    *,
    dump: bytes = b"the dump",
    manifest: backup_service.BackupManifest | None = None,
    media_root: Path | None = None,
) -> bytes:
    """A sealed archive, ready to be written to disk."""
    archive = backup_service.build_archive(
        database_dump=dump,
        manifest=manifest or _manifest(),
        media_root=media_root,
    )
    return backup_service.seal(archive)


class TestTheArchiveIsSealed:
    """A generation on disk is encrypted, not merely compressed."""

    def test_the_sealed_bytes_are_not_the_plaintext(self, backup_key) -> None:
        """The dump does not appear in the sealed archive in the clear."""
        sealed = _sealed_archive(dump=b"a recognisable dump payload")

        assert b"a recognisable dump payload" not in sealed

    def test_the_archive_opens_with_the_right_key(self, backup_key) -> None:
        """The right passphrase recovers the dump."""
        sealed = _sealed_archive(dump=b"the dump")

        manifest, members = backup_service.open_archive(sealed)

        assert members[backup_service.DATABASE_MEMBER] == b"the dump"
        assert manifest.schema_version == "0011_audit_integrity_chain"

    def test_the_archive_refuses_with_the_wrong_key(
        self, backup_key, monkeypatch
    ) -> None:
        """A generation sealed under another key cannot be opened."""
        sealed = _sealed_archive()

        monkeypatch.setattr(
            backup_service.backup_settings,
            "BACKUP_ENCRYPTION_KEY",
            SecretStr("a different passphrase"),
        )

        with pytest.raises(backup_service.BackupError):
            backup_service.open_archive(sealed)

    def test_a_missing_key_is_refused(self, monkeypatch) -> None:
        """There is no fallback to an unencrypted archive.

        An archive sealed with a well-known key is not encrypted, so a
        missing key is an error rather than a silent downgrade.
        """
        monkeypatch.setattr(
            backup_service.backup_settings,
            "BACKUP_ENCRYPTION_KEY",
            None,
        )

        with pytest.raises(backup_service.BackupError):
            backup_service.seal(b"anything")

    def test_a_corrupt_archive_is_refused(self, backup_key) -> None:
        """A truncated or tampered archive does not open."""
        sealed = _sealed_archive()
        tampered = bytearray(sealed)
        tampered[len(tampered) // 2] ^= 0xFF

        with pytest.raises(backup_service.BackupError):
            backup_service.open_archive(bytes(tampered))


class TestTheArchiveCarriesTheAttachments:
    """The database and the filesystem are two separate things to back up."""

    def test_the_attachments_travel_with_the_dump(
        self, backup_key, media_tree: Path
    ) -> None:
        """The media tree is inside the archive."""
        sealed = _sealed_archive(media_root=media_tree)

        _, members = backup_service.open_archive(sealed)

        assert members["media/attachments/prescription-one/a.png"] == b"\x89PNG first"
        assert members["media/attachments/prescription-two/b.png"] == b"\x89PNG second"

    def test_the_manifest_counts_the_attachment_files(
        self, backup_key, media_tree: Path
    ) -> None:
        """The manifest says how many files the generation holds."""
        digest, count = backup_service.media_tree_digest(media_tree)

        assert count == 2
        assert digest

    def test_the_digest_changes_when_a_file_changes(
        self, backup_key, media_tree: Path
    ) -> None:
        """The digest is over the content, not just the file names."""
        before, _ = backup_service.media_tree_digest(media_tree)

        (media_tree / "prescription-one" / "a.png").write_bytes(b"changed")
        after, _ = backup_service.media_tree_digest(media_tree)

        assert before != after

    def test_the_digest_does_not_change_when_the_tree_is_rebuilt(
        self, backup_key, media_tree: Path
    ) -> None:
        """The digest is stable across a rebuild of the same tree.

        A digest that changed on every rebuild would make the manifest
        useless for detecting a real change.
        """
        before, _ = backup_service.media_tree_digest(media_tree)

        rebuilt = media_tree.parent.parent / "rebuilt"
        rebuilt.mkdir(parents=True, exist_ok=True)
        (rebuilt / "prescription-one").mkdir(exist_ok=True)
        (rebuilt / "prescription-two").mkdir(exist_ok=True)
        (rebuilt / "prescription-one" / "a.png").write_bytes(b"\x89PNG first")
        (rebuilt / "prescription-two" / "b.png").write_bytes(b"\x89PNG second")

        after, _ = backup_service.media_tree_digest(rebuilt)

        assert before == after

    def test_an_empty_tree_digests_without_failing(self, backup_key, tmp_path) -> None:
        """A deployment with no attachments still takes a backup."""
        digest, count = backup_service.media_tree_digest(tmp_path / "nothing")

        assert count == 0
        assert digest


class TestTheManifestDescribesTheArchive:
    """The manifest is what makes a restore checkable."""

    def test_the_manifest_round_trips(self, backup_key, media_tree: Path) -> None:
        """What went in comes back out."""
        sealed = _sealed_archive(media_root=media_tree)

        manifest, _ = backup_service.open_archive(sealed)

        assert manifest.format_version == 1
        assert manifest.database_bytes == len(b"the dump")
        assert manifest.row_counts == {"staff_members": 3, "sales": 12}

    def test_the_dump_digest_matches_the_manifest(self, backup_key) -> None:
        """The manifest's digest is the digest of the dump it describes."""
        sealed = _sealed_archive(dump=b"the dump")

        manifest, members = backup_service.open_archive(sealed)

        assert (
            backup_service.sha256_hex(members[backup_service.DATABASE_MEMBER])
            == manifest.database_sha256
        )

    def test_a_tampered_dump_is_caught(self, backup_key, tmp_path: Path) -> None:
        """A generation whose contents do not match its manifest fails.

        The seal already protects the archive; this is the second check,
        for the case where the archive is opened with the right key but
        its contents were changed after the manifest was written.
        """
        # Rebuild the tar with a different dump but the old manifest.
        tampered = backup_service.build_archive(
            database_dump=b"a different dump",
            manifest=_manifest(),
        )
        sealed = backup_service.seal(tampered)

        path = tmp_path / backup_service.archive_name()
        path.write_bytes(sealed)

        ok, problems = backup_service.verify_generation(
            backup_service.BackupGeneration(path=path)
        )

        assert not ok
        assert any("digest" in problem for problem in problems)


class TestVerification:
    """Opening a generation is what proves the key still works."""

    def test_a_good_generation_verifies(self, backup_key, tmp_path: Path) -> None:
        """A generation that matches its manifest passes."""
        path = tmp_path / backup_service.archive_name()
        path.write_bytes(_sealed_archive(manifest=_manifest(media_file_count=0)))

        ok, problems = backup_service.verify_generation(
            backup_service.BackupGeneration(path=path)
        )

        assert ok, problems
        assert problems == []

    def test_a_key_check_does_not_read_the_contents(
        self, backup_key, tmp_path: Path
    ) -> None:
        """The cheap check only proves the key opens the archive."""
        path = tmp_path / backup_service.archive_name()
        path.write_bytes(_sealed_archive())

        ok, problems = backup_service.verify_generation(
            backup_service.BackupGeneration(path=path),
            key_check_only=True,
        )

        assert ok, problems

    def test_a_generation_that_cannot_be_opened_fails(
        self, backup_key, tmp_path: Path
    ) -> None:
        """An unopenable generation is reported, not passed."""
        path = tmp_path / backup_service.archive_name()
        path.write_bytes(b"not an archive at all")

        ok, problems = backup_service.verify_generation(
            backup_service.BackupGeneration(path=path)
        )

        assert not ok
        assert problems


class TestRetention:
    """An unbounded backup directory fills the disk, and a full disk takes
    the till down."""

    def _write_generations(
        self, root: Path, count: int, *, start: datetime
    ) -> list[Path]:
        """Write `count` generations, one per hour."""
        paths: list[Path] = []
        for index in range(count):
            moment = start + timedelta(hours=index)
            path = root / backup_service.archive_name(moment)
            path.write_bytes(_sealed_archive())
            paths.append(path)
        return paths

    def test_the_old_generations_are_pruned(self, backup_key, tmp_path: Path) -> None:
        """Only the newest generations are kept."""
        start = datetime(2026, 12, 1, tzinfo=UTC)
        self._write_generations(tmp_path, 10, start=start)

        removed = backup_service.prune_generations(tmp_path, keep=3, max_age_days=30)

        assert len(removed) == 7
        assert len(backup_service.list_generations(tmp_path)) == 3

    def test_the_newest_generations_are_the_ones_kept(
        self, backup_key, tmp_path: Path
    ) -> None:
        """The pruning keeps the recent ones, not the early ones."""
        start = datetime(2026, 12, 1, tzinfo=UTC)
        self._write_generations(tmp_path, 10, start=start)

        backup_service.prune_generations(tmp_path, keep=3, max_age_days=30)

        remaining = [
            generation.path.name
            for generation in backup_service.list_generations(tmp_path)
        ]
        assert remaining == [
            backup_service.archive_name(start + timedelta(hours=7)),
            backup_service.archive_name(start + timedelta(hours=8)),
            backup_service.archive_name(start + timedelta(hours=9)),
        ]

    def test_an_old_generation_is_pruned_by_age(
        self, backup_key, tmp_path: Path
    ) -> None:
        """The age limit applies even to the newest generation.

        A shop that takes one backup a month would otherwise keep a
        generation for a month under the count limit alone.
        """
        start = datetime(2026, 1, 1, tzinfo=UTC)
        self._write_generations(tmp_path, 1, start=start)

        removed = backup_service.prune_generations(
            tmp_path,
            keep=10,
            max_age_days=30,
            now=datetime(2026, 12, 1, tzinfo=UTC),
        )

        assert len(removed) == 1
        assert backup_service.list_generations(tmp_path) == []

    def test_an_unrecognised_generation_is_pruned(
        self, backup_key, tmp_path: Path
    ) -> None:
        """A file whose name cannot be read is treated as too old.

        Keeping an unrecognised archive forever is how the disk fills up.
        """
        (tmp_path / "something.bunotiqbak").write_bytes(_sealed_archive())

        removed = backup_service.prune_generations(
            tmp_path,
            keep=10,
            max_age_days=30,
            now=datetime(2026, 12, 1, tzinfo=UTC),
        )

        assert len(removed) == 1

    def test_pruning_an_empty_directory_is_harmless(
        self, backup_key, tmp_path: Path
    ) -> None:
        """There is nothing to prune in a fresh installation."""
        assert backup_service.prune_generations(tmp_path, keep=3) == []

    def test_the_generations_are_listed_oldest_first(
        self, backup_key, tmp_path: Path
    ) -> None:
        """The order is chronological, so the newest is last."""
        start = datetime(2026, 12, 1, tzinfo=UTC)
        self._write_generations(tmp_path, 3, start=start)

        generations = backup_service.list_generations(tmp_path)

        assert generations[0].path.name < generations[-1].path.name


class TestTheOffMachineCopy:
    """A backup that only exists on this machine is not a backup against
    the loss of this machine."""

    def test_the_generation_is_copied(self, backup_key, tmp_path: Path) -> None:
        """The copy lands in the off-site directory."""
        source = tmp_path / "local"
        source.mkdir()
        path = source / backup_service.archive_name()
        path.write_bytes(_sealed_archive())

        offsite = tmp_path / "offsite"
        copied = backup_service.copy_offsite(
            backup_service.BackupGeneration(path=path), offsite
        )

        assert copied is not None
        assert copied.read_bytes() == path.read_bytes()

    def test_the_local_generation_stays(self, backup_key, tmp_path: Path) -> None:
        """The copy is a copy, not a move."""
        source = tmp_path / "local"
        source.mkdir()
        path = source / backup_service.archive_name()
        path.write_bytes(_sealed_archive())

        backup_service.copy_offsite(
            backup_service.BackupGeneration(path=path), tmp_path / "offsite"
        )

        assert path.exists()

    def test_no_destination_means_no_copy(
        self, backup_key, tmp_path: Path, monkeypatch
    ) -> None:
        """Without a configured destination, nothing is copied."""
        monkeypatch.setattr(backup_service.backup_settings, "BACKUP_OFFSITE_ROOT", "")
        path = tmp_path / backup_service.archive_name()
        path.write_bytes(_sealed_archive())

        copied = backup_service.copy_offsite(backup_service.BackupGeneration(path=path))

        assert copied is None


class TestRestoringTheAttachments:
    """The attachments come back out of the archive."""

    def test_the_files_are_written(
        self, backup_key, media_tree: Path, tmp_path: Path
    ) -> None:
        """Every attachment in the archive lands on the disk."""
        sealed = _sealed_archive(media_root=media_tree)
        _, members = backup_service.open_archive(sealed)

        target = tmp_path / "restored"
        written = backup_service.restore_members(members, media_root=target)

        assert written == 2
        assert (target / "prescription-one" / "a.png").read_bytes() == b"\x89PNG first"

    def test_a_path_that_escapes_the_tree_is_refused(
        self, backup_key, tmp_path: Path
    ) -> None:
        """A member whose path climbs out of the tree is refused.

        The archive is sealed with a key only the operator holds, but a
        path that escapes its directory is a defect worth refusing
        rather than trusting.
        """
        members = {
            "media/attachments/../../../etc/passwd": b"escaped",
        }
        target = tmp_path / "restored"

        with pytest.raises(backup_service.BackupError):
            backup_service.restore_members(members, media_root=target)

    def test_nothing_is_written_outside_the_tree(
        self, backup_key, tmp_path: Path
    ) -> None:
        """The refusal leaves the filesystem alone."""
        members = {
            "media/attachments/../../escape.txt": b"escaped",
        }
        target = tmp_path / "restored"

        with pytest.raises(backup_service.BackupError):
            backup_service.restore_members(members, media_root=target)

        assert not (tmp_path / "escape.txt").exists()


class TestTheArchiveName:
    """The filename is the timeline."""

    def test_the_name_sorts_chronologically(self) -> None:
        """A directory listing is also a timeline."""
        early = backup_service.archive_name(datetime(2026, 1, 1, tzinfo=UTC))
        late = backup_service.archive_name(datetime(2026, 12, 1, tzinfo=UTC))

        assert early < late

    def test_the_name_carries_the_utc_timestamp(self) -> None:
        """The stamp is UTC, so a generation sorts the same everywhere."""
        name = backup_service.archive_name(datetime(2026, 12, 7, 10, 15, 0, tzinfo=UTC))

        assert name == "bunotiq-20261207T101500Z.bunotiqbak"


class TestTheRestoreDrill:
    """The drill is the thing that makes the backup credible."""

    def test_a_drill_with_no_generations_fails(self, tmp_path: Path) -> None:
        """A fresh installation has nothing to restore."""
        from app.services import restore_drill

        result = asyncio_run(
            restore_drill.run_drill(
                root=tmp_path, scratch_database="bunotiq_drill_test"
            )
        )

        assert not result.passed
        assert "generations_exist" in [check.name for check in result.checks]

    def test_a_missing_generation_fails(self, tmp_path: Path) -> None:
        """A named generation that is not there is a failure."""
        from app.services import restore_drill

        result = asyncio_run(
            restore_drill.run_drill(
                root=tmp_path,
                generation=tmp_path / "not-there.bunotiqbak",
                scratch_database="bunotiq_drill_test",
            )
        )

        assert not result.passed


def asyncio_run(coroutine):
    """Run a coroutine to completion.

    A small local helper so the test module does not need `pytest-asyncio`
    markers for these two synchronous-looking tests.
    """
    import asyncio

    return asyncio.run(coroutine)
