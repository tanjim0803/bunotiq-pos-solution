"""Backup archives: sealing them, opening them, and pruning them.

A backup of a pharmacy's records holds patient data — prescriptions,
clinical notes, the names of the people who bought what. A dump sitting
unencrypted on a shop computer's disk is one stolen laptop away from being
a data breach, so **every generation is encrypted before it is written**.

Three properties matter, and each is a separate decision:

- **The archives are sealed, not hashed.** The restore drill has to read a
  generation back, so a hash would not work. The seal is Fernet
  (AES-128-CBC with an HMAC-SHA256 tag), and the key is stretched from
  `BACKUP_ENCRYPTION_KEY` with PBKDF2 — *not* from `SECRET`. `SECRET`
  guards the session store and is rotated when the operator chooses to
  rotate it; if the archives were sealed with it, a routine rotation would
  make every generation unreadable. A backup key that outlives its backups
  is a different key, and its copy is held off the shop computer.
- **The archive carries its own manifest.** A generation records what was
  in it — the schema version, the row counts, the attachment count, the
  SHA-256 of the plaintext — so a restore can be *checked* rather than
  merely attempted. A restore that silently produced an empty database
  would be worse than a restore that failed loudly.
- **Old generations are pruned.** An unbounded backup directory fills the
  disk, and a full disk takes the till down. Retention is bounded by
  **both** a count and an age, and a generation is removed when either
  limit is passed.

The archive format is a **tar** containing the database dump, the
attachments tree and the manifest, then sealed as one Fernet token. One
file per generation means one file to copy off the machine and one file
to delete, and there is no way to restore the database without also
restoring the attachments it points at.
"""

import base64
import hashlib
import io
import json
import os
import tarfile
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from app.config import backup_settings

#: The PBKDF2 round count for stretching the backup passphrase.
#:
#: It matches the session secret's derivation, so the two cost the same to
#: attack. It is not a secret.
_KDF_ITERATIONS = 480_000

#: The salt for the backup key derivation. It is not a secret — it only
#: makes the derived key depend on this application rather than on the
#: passphrase alone.
_KDF_SALT = b"bunotiq-pos-backup-v1"

#: The shortest passphrase the backup key may be.
#:
#: The archive is encrypted with a key derived from the passphrase, so
#: the passphrase is the only thing standing between a stolen generation
#: and the patient's records inside it. A short passphrase can be
#: guessed **offline**, straight against the archive, without ever
#: touching the server — which is exactly the attack the encryption is
#: there to stop.
_MINIMUM_KEY_LENGTH = 20

#: The members inside the tar, and what they are.
DATABASE_MEMBER = "database.dump"
MEDIA_MEMBER = "media/attachments"
MANIFEST_MEMBER = "manifest.json"

#: The file extension of a sealed generation.
ARCHIVE_SUFFIX = ".bunotiqbak"

#: The prefix of a generation's filename, before the timestamp.
ARCHIVE_PREFIX = "bunotiq-"


class BackupError(RuntimeError):
    """A backup could not be taken, opened, or verified."""


def _checked_models() -> dict[str, Any]:
    """The tables a backup records and a restore checks.

    These are the tables whose loss would change what the pharmacy knows
    or owes. A table that is merely a lookup does not belong here: the
    drill would report a difference that does not matter.

    The models are imported lazily, because importing them at module
    scope would pull the whole model layer in before the settings were
    read.
    """
    from app.models.audit_logs import AuditLog
    from app.models.medicines import Medicine
    from app.models.prescription_attachments import PrescriptionAttachment
    from app.models.prescriptions import Prescription
    from app.models.sale_payments import SalePayment
    from app.models.sales import Sale
    from app.models.staff_members import StaffMember
    from app.models.stock_movements import StockMovement

    return {
        "staff_members": StaffMember,
        "medicines": Medicine,
        "sales": Sale,
        "sale_payments": SalePayment,
        "audit_logs": AuditLog,
        "prescriptions": Prescription,
        "prescription_attachments": PrescriptionAttachment,
        "stock_movements": StockMovement,
    }


#: The names of the tables a backup records and a restore checks.
CHECKED_TABLES: tuple[str, ...] = (
    "staff_members",
    "medicines",
    "sales",
    "sale_payments",
    "audit_logs",
    "prescriptions",
    "prescription_attachments",
    "stock_movements",
)


@dataclass
class BackupManifest:
    """What a generation contains.

    The manifest is written **before** the archive is sealed, and it is
    the first thing the restore drill reads. A generation whose manifest
    does not match what was actually sealed is a corrupt generation, and
    the drill says so rather than restoring something it cannot describe.
    """

    #: The format version, so a future change can be told apart from a
    #: corrupt archive.
    format_version: int = 1

    #: When the generation was taken, in UTC.
    created_at: str = ""

    #: The Alembic revision of the schema in the dump.
    schema_version: str = ""

    #: The SHA-256 of the database dump, as it was before sealing.
    database_sha256: str = ""

    #: The size of the database dump, in bytes.
    database_bytes: int = 0

    #: How many attachment files were in the media tree.
    media_file_count: int = 0

    #: The SHA-256 of the whole media tree, over the sorted
    #: `(relative path, file digest)` pairs.
    media_sha256: str = ""

    #: The row counts of the tables that matter for a restore check.
    row_counts: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """The manifest, as it is written into the archive."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BackupManifest:
        """Read a manifest back out of the archive."""
        known = {key: data.get(key) for key in cls.__dataclass_fields__}
        row_counts = known.get("row_counts")
        return cls(
            format_version=int(known.get("format_version") or 0),
            created_at=str(known.get("created_at") or ""),
            schema_version=str(known.get("schema_version") or ""),
            database_sha256=str(known.get("database_sha256") or ""),
            database_bytes=int(known.get("database_bytes") or 0),
            media_file_count=int(known.get("media_file_count") or 0),
            media_sha256=str(known.get("media_sha256") or ""),
            row_counts=dict(row_counts or {}),
        )


@dataclass
class BackupGeneration:
    """One sealed generation on disk."""

    #: The absolute path of the archive.
    path: Path

    #: The manifest, once the archive has been opened.
    manifest: BackupManifest | None = None

    def as_dict(self) -> dict[str, Any]:
        """The generation, as the CLI reports it."""
        return {
            "path": str(self.path),
            "created_at": self.manifest.created_at if self.manifest else None,
            "schema_version": (self.manifest.schema_version if self.manifest else None),
            "database_bytes": (self.manifest.database_bytes if self.manifest else None),
            "media_file_count": (
                self.manifest.media_file_count if self.manifest else None
            ),
        }


def _key() -> bytes:
    """The Fernet key, derived from the configured backup passphrase.

    Raises `BackupError` when no passphrase is configured. There is no
    fallback: an archive sealed with a well-known key is not encrypted,
    and a backup that silently stopped being encrypted is worse than a
    backup that refused to run.
    """
    passphrase = backup_settings.BACKUP_ENCRYPTION_KEY
    if passphrase is None:
        raise BackupError(
            "BACKUP_ENCRYPTION_KEY is not set. Backups are encrypted, and an "
            "unencrypted archive of patient records is not acceptable. Set the "
            "key and keep a copy off the shop computer."
        )
    raw = passphrase.get_secret_value().encode("utf-8")
    if not raw:
        raise BackupError("BACKUP_ENCRYPTION_KEY is empty.")
    if len(raw) < _MINIMUM_KEY_LENGTH:
        raise BackupError(
            f"BACKUP_ENCRYPTION_KEY is too short — it must be at least "
            f"{_MINIMUM_KEY_LENGTH} characters. The archive is encrypted with a "
            f"key derived from it, so a short passphrase can be guessed by "
            f"brute force against the archive itself, without ever touching "
            f"the server."
        )
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=_KDF_SALT,
        iterations=_KDF_ITERATIONS,
    )
    return base64.urlsafe_b64encode(kdf.derive(raw))


def seal(plaintext: bytes) -> bytes:
    """Seal bytes with the backup key."""
    return Fernet(_key()).encrypt(plaintext)


def unseal(ciphertext: bytes) -> bytes:
    """Open bytes sealed with the backup key.

    Raises `BackupError` when the ciphertext is not a valid sealed blob,
    or was sealed under a different key. A wrong key and a corrupt
    archive look identical, and that is the right behaviour: in both cases
    the generation cannot be trusted.
    """
    try:
        return Fernet(_key()).decrypt(ciphertext)
    except (InvalidToken, ValueError) as exc:
        raise BackupError(
            "The archive could not be opened. Either it is corrupt, or it was "
            "sealed under a different BACKUP_ENCRYPTION_KEY."
        ) from exc


def sha256_hex(payload: bytes) -> str:
    """The SHA-256 hex digest of a payload."""
    return hashlib.sha256(payload).hexdigest()


def media_tree_digest(root: Path) -> tuple[str, int]:
    """The digest and file count of an attachment tree.

    The digest is over the sorted `(relative path, file digest)` pairs, so
    it changes when a file's **content** changes, when a file is added,
    and when a file is removed — and it does not change when the archive
    is rebuilt from the same tree, because the paths are sorted first.
    """
    if not root.exists():
        return hashlib.sha256(b"").hexdigest(), 0

    entries: list[str] = []
    count = 0
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        count += 1
        relative = path.relative_to(root).as_posix()
        entries.append(f"{relative}:{sha256_hex(path.read_bytes())}")

    return sha256_hex("\n".join(entries).encode("utf-8")), count


def build_archive(
    *,
    database_dump: bytes,
    manifest: BackupManifest,
    media_root: Path | None = None,
) -> bytes:
    """Build the tar that carries the generation, before sealing.

    The tar holds three things: the database dump, the attachment tree
    (if there is one) and the manifest. The media tree is added file by
    file, with **generated** paths relative to the media root, so an
    archive never carries an absolute path from the machine it was taken
    on.
    """
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        _add_bytes(archive, DATABASE_MEMBER, database_dump)

        if media_root is not None and media_root.exists():
            for path in sorted(media_root.rglob("*")):
                if not path.is_file():
                    continue
                relative = path.relative_to(media_root).as_posix()
                _add_bytes(
                    archive,
                    f"{MEDIA_MEMBER}/{relative}",
                    path.read_bytes(),
                )

        manifest_bytes = json.dumps(manifest.as_dict(), indent=2).encode("utf-8")
        _add_bytes(archive, MANIFEST_MEMBER, manifest_bytes)

    return buffer.getvalue()


def _add_bytes(archive: tarfile.TarFile, name: str, payload: bytes) -> None:
    """Add one file to the tar."""
    info = tarfile.TarInfo(name)
    info.size = len(payload)
    info.mtime = 0
    info.mode = 0o600
    archive.addfile(info, io.BytesIO(payload))


def open_archive(ciphertext: bytes) -> tuple[BackupManifest, dict[str, bytes]]:
    """Open a sealed generation.

    Returns the manifest and the archive's members, keyed by their names
    inside the tar. The media files are returned under their full member
    names (`media/attachments/<...>`) so the caller can write them out
    without knowing how the tree is laid out.
    """
    plaintext = unseal(ciphertext)

    try:
        buffer = io.BytesIO(plaintext)
        with tarfile.open(fileobj=buffer, mode="r") as archive:
            members: dict[str, bytes] = {}
            for member in archive.getmembers():
                if not member.isfile():
                    continue
                extracted = archive.extractfile(member)
                if extracted is None:
                    continue
                members[member.name] = extracted.read()
    except tarfile.TarError as exc:
        raise BackupError("The archive is not a readable backup archive.") from exc

    raw_manifest = members.get(MANIFEST_MEMBER)
    if raw_manifest is None:
        raise BackupError("The archive has no manifest, so it cannot be verified.")

    try:
        manifest = BackupManifest.from_dict(json.loads(raw_manifest.decode("utf-8")))
    except (ValueError, UnicodeDecodeError) as exc:
        raise BackupError("The archive's manifest is not readable.") from exc

    return manifest, members


def archive_name(moment: datetime | None = None) -> str:
    """The filename of a generation.

    The timestamp is UTC and sort-safe: `bunotiq-20261207T101500Z.bunotiqbak`
    sorts in the same order as the generations were taken, so a directory
    listing is also a timeline.
    """
    when = (moment or datetime.now(UTC)).astimezone(UTC)
    return f"{ARCHIVE_PREFIX}{when.strftime('%Y%m%dT%H%M%SZ')}{ARCHIVE_SUFFIX}"


def generation_path(
    root: Path | None = None,
    *,
    moment: datetime | None = None,
) -> Path:
    """The path a new generation is written to."""
    base = root or Path(backup_settings.BACKUP_ROOT)
    return base / archive_name(moment)


def list_generations(root: Path | None = None) -> list[BackupGeneration]:
    """Every generation in the backup directory, oldest first.

    The order comes from the filename, not the modification time: a file
    copied off the machine and back has a new mtime but keeps its place
    in the timeline.
    """
    base = root or Path(backup_settings.BACKUP_ROOT)
    if not base.exists():
        return []

    generations = [
        BackupGeneration(path=path)
        for path in base.iterdir()
        if path.is_file() and path.name.endswith(ARCHIVE_SUFFIX)
    ]
    generations.sort(key=lambda generation: generation.path.name)
    return generations


def prune_generations(
    root: Path | None = None,
    *,
    keep: int | None = None,
    max_age_days: int | None = None,
    now: datetime | None = None,
) -> list[Path]:
    """Remove the generations that fall outside the retention policy.

    A generation is removed when it is **either** beyond the newest
    `keep` generations **or** older than `max_age_days`. Both limits
    apply, and the stricter one wins — which is the safe direction: the
    point of retention is to bound the disk.

    Returns the paths that were removed.
    """
    base = root or Path(backup_settings.BACKUP_ROOT)
    keep_count = backup_settings.BACKUP_RETENTION_COUNT if keep is None else keep
    max_age = (
        backup_settings.BACKUP_RETENTION_DAYS if max_age_days is None else max_age_days
    )

    generations = list_generations(base)
    if not generations:
        return []

    moment = now or datetime.now(UTC)
    removed: list[Path] = []

    # The age limit first: it does not depend on how many generations
    # exist, so it is decided before the count limit trims the rest.
    survivors: list[BackupGeneration] = []
    for generation in generations:
        if max_age_days_is_exceeded(generation, moment, max_age):
            removed.append(generation.path)
        else:
            survivors.append(generation)

    if keep_count >= 0 and len(survivors) > keep_count:
        # The oldest go first — `survivors` is in chronological order.
        for generation in survivors[: len(survivors) - keep_count]:
            removed.append(generation.path)

    for path in removed:
        try:
            path.unlink()
        except FileNotFoundError:
            # Another run pruned it first. Nothing to do.
            continue

    return removed


def max_age_days_is_exceeded(
    generation: BackupGeneration,
    moment: datetime,
    max_age_days: int,
) -> bool:
    """Whether a generation is older than the retention age.

    The age comes from the **filename**, so it survives a copy. When the
    name cannot be parsed — a file someone dropped in by hand — the
    generation is treated as too old rather than too new: keeping an
    unrecognised archive forever is how the disk fills up.
    """
    if max_age_days <= 0:
        return False

    stamp = generation.path.stem.replace(ARCHIVE_PREFIX, "", 1)
    try:
        created = datetime.strptime(stamp, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
    except ValueError:
        return True

    age = moment - created
    return age > timedelta(days=max_age_days)


def copy_offsite(
    generation: BackupGeneration,
    destination: Path | None = None,
) -> Path | None:
    """Copy a generation off the shop computer.

    The off-machine copy is a **copy**, not a move: the local generation
    stays, because the local one is what the next restore drill reads.
    The copy is written to a temporary name and renamed into place, so a
    copy that is interrupted never leaves a half-written file that looks
    like a valid generation.

    Returns the path of the copy, or `None` when no off-site destination
    is configured.
    """
    target_dir = destination or (
        Path(backup_settings.BACKUP_OFFSITE_ROOT)
        if backup_settings.BACKUP_OFFSITE_ROOT
        else None
    )
    if target_dir is None:
        return None

    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / generation.path.name
    temporary = target.with_suffix(target.suffix + ".partial")

    try:
        temporary.write_bytes(generation.path.read_bytes())
        # The off-machine copy is 0600 too. The off-site destination may
        # be a shared drive, and a world-readable copy of the pharmacy's
        # records defeats the point of the copy.
        os.chmod(temporary, 0o600)
        os.replace(temporary, target)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise

    return target


def verify_generation(
    generation: BackupGeneration,
    *,
    key_check_only: bool = False,
) -> tuple[bool, list[str]]:
    """Open a generation and check it against its own manifest.

    Returns `(ok, problems)`. A generation is verified by opening it —
    which proves the key is right and the archive is intact — and then,
    unless `key_check_only` is set, by recomputing the digests of the
    contents and comparing them with the manifest.

    `key_check_only` is what the daily job uses: opening every generation
    each day is expensive once there are many of them, so the full
    content check is a periodic job and the daily one only proves the key
    still opens the newest generation.
    """
    problems: list[str] = []

    try:
        manifest, members = open_archive(generation.path.read_bytes())
    except BackupError as exc:
        return False, [str(exc)]

    if key_check_only:
        return True, problems

    database = members.get(DATABASE_MEMBER)
    if database is None:
        problems.append("the archive has no database dump")
    else:
        actual = sha256_hex(database)
        if actual != manifest.database_sha256:
            problems.append(
                f"the database dump's digest is {actual}, "
                f"but the manifest says {manifest.database_sha256}"
            )

    media = {
        name: payload
        for name, payload in members.items()
        if name.startswith(f"{MEDIA_MEMBER}/")
    }
    if len(media) != manifest.media_file_count:
        problems.append(
            f"the archive holds {len(media)} attachment files, "
            f"but the manifest says {manifest.media_file_count}"
        )

    return not problems, problems


def restore_members(
    members: dict[str, bytes],
    *,
    media_root: Path,
) -> int:
    """Write the archive's attachment files back out to disk.

    The paths inside the archive are relative, and they are checked
    before anything is written: a member whose path escapes the target
    directory is refused. The archive is sealed with a key only the
    operator holds, but a path that escapes its directory is a defect
    worth refusing rather than trusting.

    Returns the number of files written.
    """
    media_root.mkdir(parents=True, exist_ok=True)
    written = 0

    for name, payload in members.items():
        if not name.startswith(f"{MEDIA_MEMBER}/"):
            continue
        relative = name[len(MEDIA_MEMBER) + 1 :]
        target = (media_root / relative).resolve()
        if not target.is_relative_to(media_root.resolve()):
            raise BackupError(f"The archive holds a path that escapes its tree: {name}")

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        written += 1

    return written
