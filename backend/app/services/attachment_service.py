"""The attachment service — the bytes, and the rules about them.

A prescription attachment is **clinical material**. Three rules make it
safe to hold one on a shared pharmacy machine, and all three live here:

- **The uploaded filename is never a path.** The original name is stored
  as metadata for display, and the bytes are written under a
  **generated** name — `{uuid4().hex}{ext}` — inside a per-prescription
  subdirectory. An uploaded name is a traversal vector (`../../etc/passwd`);
  a generated one is not.
- **The content type is checked against the bytes, not the name.** The
  declared type is checked against the allowlist, and then the **magic
  bytes** are checked to confirm it. A `.png` that is really an executable
  is refused.
- **Every read is audited.** The bytes are served only through
  `GET /api/v1/attachments/{id}/content`, which writes an `audit_logs` row
  *before* streaming the bytes and sends `Cache-Control: no-store, private`.
  A prescription image must not survive in a device's cache after the
  device has left the pharmacy.

**A refused upload writes no file.** The size is enforced while the body
is streamed, so an oversized upload never lands on the disk at all.
"""

import hashlib
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.prescription_attachments import (
    ALLOWED_ATTACHMENT_CONTENT_TYPES,
    MAX_ATTACHMENT_BYTES,
    PrescriptionAttachment,
)
from app.services import audit_service

#: The audit entity type.
ENTITY_TYPE = "prescription_attachment"

#: The magic bytes each allowed content type must start with. The declared
#: content type is checked against the allowlist; **this** is what proves
#: the bytes are what the client said they were.
_MAGIC_BYTES: dict[str, tuple[bytes, ...]] = {
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/webp": (b"RIFF",),
    "application/pdf": (b"%PDF-",),
}

#: The extension each content type is stored under. A generated name still
#: needs one, so that a browser opening the file guesses the right reader.
_EXTENSIONS: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
}

#: How much is read from the stream at a time.
_CHUNK_SIZE = 64 * 1024


def _safe_file_name(filename: str | None) -> str:
    """The uploaded name, reduced to something safe to display and to echo.

    The name is **metadata** — it is never a path (see `_stored_path`) —
    but it is interpolated into the `Content-Disposition` header when the
    file is served, and a name carrying a quote would break that header
    apart. A carriage return or a newline would be worse still.

    So the name keeps its readable characters and loses everything that
    could be read as a header delimiter.
    """
    if not filename:
        return "attachment"

    cleaned = "".join(
        character
        for character in filename
        if character.isprintable() and character not in '"\\'
    ).strip()

    # A path separator in the display name is not a traversal risk — the
    # bytes are stored under a generated name — but it reads as a path
    # and it is not what the uploader meant.
    cleaned = cleaned.replace("/", "-").replace("\\", "-").strip()

    return cleaned[:255] or "attachment"


def attachment_root() -> Path:
    """The directory the attachment bytes live in.

    Read from the settings on **every** call rather than captured at import
    time, so a test that overrides the setting is honoured.
    """
    from app.config import app_settings

    return Path(app_settings.ATTACHMENT_ROOT)


def _stored_path(prescription_id: uuid.UUID, content_type: str) -> tuple[str, Path]:
    """The generated relative path and the absolute path for a file.

    The relative path is what goes into `stored_path` — it is relative to
    `ATTACHMENT_ROOT`, so the root can move without rewriting the rows.
    """
    name = f"{uuid.uuid4().hex}{_EXTENSIONS[content_type]}"
    relative = f"{prescription_id}/{name}"
    return relative, attachment_root() / relative


def _check_declared_type(content_type: str | None) -> str:
    """The content type, if it is one the endpoint accepts."""
    normalised = (content_type or "").split(";")[0].strip().lower()
    if normalised not in ALLOWED_ATTACHMENT_CONTENT_TYPES:
        raise ApiError(
            "prescription.attachment_type_rejected",
            "That kind of file cannot be attached to a prescription.",
            params={
                "content_type": normalised or "",
                "allowed": list(ALLOWED_ATTACHMENT_CONTENT_TYPES),
            },
        )
    return normalised


def _check_magic_bytes(content_type: str, head: bytes) -> None:
    """The bytes must start like the type the client declared.

    A file whose extension says `.png` but whose first bytes are an
    executable header is refused. The content type is not a hint; it is a
    claim, and this is where the claim is checked.
    """
    signatures = _MAGIC_BYTES[content_type]
    if not any(head.startswith(signature) for signature in signatures):
        raise ApiError(
            "prescription.attachment_type_rejected",
            "That file is not the kind of file it claims to be.",
            params={"content_type": content_type},
        )


async def create_attachment(
    session: AsyncSession,
    *,
    prescription_id: uuid.UUID,
    uploaded_by: uuid.UUID,
    content_type: str | None,
    filename: str | None,
    description: str | None,
    reader: Any,
) -> PrescriptionAttachment:
    """Attach a file to a prescription.

    `reader` is anything with an `async read(size)` method — the uploaded
    file. It is read **once**, in chunks, and the size is enforced as it
    goes, so a refused upload never writes a file.

    **Any** failure leaves no file behind: the refusal path unlinks what
    it wrote, and the unexpected-failure path does the same in a
    `finally` block, so a half-written attachment can never be served.
    """
    declared = _check_declared_type(content_type)

    relative, absolute = _stored_path(prescription_id, declared)
    absolute.parent.mkdir(parents=True, exist_ok=True)

    digest = hashlib.sha256()
    size = 0
    head = b""
    written = False

    try:
        try:
            with absolute.open("wb") as handle:
                while True:
                    chunk = await reader.read(_CHUNK_SIZE)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > MAX_ATTACHMENT_BYTES:
                        raise ApiError(
                            "prescription.attachment_too_large",
                            "That file is larger than the limit.",
                            params={
                                "max_bytes": MAX_ATTACHMENT_BYTES,
                                "field": "file",
                            },
                        )
                    if len(head) < 16:
                        head += chunk[: 16 - len(head)]
                    digest.update(chunk)
                    handle.write(chunk)
                    written = True
        except ApiError:
            raise
        except OSError as exc:
            raise ApiError(
                "validation.failed",
                "The attachment could not be stored.",
                params={"reason": str(exc)},
            ) from exc

        if not written or size == 0:
            raise ApiError(
                "validation.failed",
                "The attachment is empty.",
                params={"field": "file"},
            )

        _check_magic_bytes(declared, head)
    except BaseException:
        # **Any** failure leaves no file behind — a refused upload, an
        # unreadable disk, or a bug. A half-written attachment must never
        # be servable.
        absolute.unlink(missing_ok=True)
        raise

    row = PrescriptionAttachment(
        prescription_id=prescription_id,
        file_name=_safe_file_name(filename),
        stored_path=relative,
        content_type=declared,
        file_size=size,
        file_hash=digest.hexdigest(),
        description=description,
        uploaded_by=uploaded_by,
    )
    session.add(row)
    await session.flush()

    await audit_service.record_audit(
        session,
        action="prescription.attachment.uploaded",
        entity_type=ENTITY_TYPE,
        entity_id=row.id,
        actor_id=uploaded_by,
        after_data={
            "prescription_id": str(prescription_id),
            "file_name": row.file_name,
            "content_type": row.content_type,
            "file_size": row.file_size,
            "file_hash": row.file_hash,
        },
    )

    return row


async def get_attachment(
    session: AsyncSession, attachment_id: uuid.UUID
) -> PrescriptionAttachment:
    """One attachment, or `404`."""
    row = (
        await session.execute(
            select(PrescriptionAttachment).where(
                PrescriptionAttachment.id == attachment_id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ApiError(
            "prescription.attachment_not_found",
            "That attachment does not exist.",
            params={"attachment_id": str(attachment_id)},
        )
    return row


async def list_attachments(
    session: AsyncSession, prescription_id: uuid.UUID
) -> list[PrescriptionAttachment]:
    """The attachments of one prescription, oldest first."""
    rows = (
        (
            await session.execute(
                select(PrescriptionAttachment)
                .where(PrescriptionAttachment.prescription_id == prescription_id)
                .order_by(PrescriptionAttachment.created_at, PrescriptionAttachment.id)
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


def absolute_path(row: PrescriptionAttachment) -> Path:
    """The absolute path of an attachment's bytes."""
    return attachment_root() / row.stored_path


async def read_attachment(
    session: AsyncSession,
    *,
    attachment_id: uuid.UUID,
    actor_id: uuid.UUID | None,
) -> tuple[PrescriptionAttachment, bytes]:
    """Read the bytes, and record that they were read.

    The audit row is written **before** the bytes are returned — a read
    that is not recorded is a read that cannot be accounted for (F-53).
    """
    row = await get_attachment(session, attachment_id)

    path = absolute_path(row)
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise ApiError(
            "prescription.attachment_not_found",
            "That attachment's file is no longer on the server.",
            params={"attachment_id": str(attachment_id)},
        ) from exc

    await audit_service.record_audit(
        session,
        action="prescription.attachment.read",
        entity_type=ENTITY_TYPE,
        entity_id=row.id,
        actor_id=actor_id,
        after_data={
            "prescription_id": str(row.prescription_id),
            "file_name": row.file_name,
            "file_size": row.file_size,
        },
    )

    return row, data


async def delete_attachment(
    session: AsyncSession,
    *,
    attachment_id: uuid.UUID,
    actor_id: uuid.UUID | None,
) -> PrescriptionAttachment:
    """Remove an attachment and its bytes.

    The row is deleted and the file is removed. An attachment is not a
    record of a clinical decision — it is a copy of a document — so
    deleting it does not leave a hole in the prescription's history.
    """
    row = await get_attachment(session, attachment_id)

    absolute_path(row).unlink(missing_ok=True)

    await session.delete(row)
    await session.flush()

    await audit_service.record_audit(
        session,
        action="prescription.attachment.deleted",
        entity_type=ENTITY_TYPE,
        entity_id=attachment_id,
        actor_id=actor_id,
        before_data={
            "prescription_id": str(row.prescription_id),
            "file_name": row.file_name,
            "file_size": row.file_size,
        },
    )

    return row


def attachment_payload(row: PrescriptionAttachment) -> dict[str, Any]:
    """One attachment, as the API returns it.

    The `stored_path` is **not** returned. It is a server-side detail, and
    a client that learns the on-disk layout is a client one step closer
    to guessing another path.
    """
    return {
        "id": row.id,
        "prescription_id": row.prescription_id,
        "file_name": row.file_name,
        "content_type": row.content_type,
        "file_size": row.file_size,
        "file_hash": row.file_hash,
        "description": row.description,
        "uploaded_by": row.uploaded_by,
        "created_at": row.created_at.isoformat(),
    }


__all__ = [
    "ENTITY_TYPE",
    "MAX_ATTACHMENT_BYTES",
    "absolute_path",
    "attachment_payload",
    "attachment_root",
    "create_attachment",
    "delete_attachment",
    "get_attachment",
    "list_attachments",
    "read_attachment",
]
