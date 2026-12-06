"""`prescription_attachments` — the metadata of an attached prescription image.

The bytes live on the filesystem under `ATTACHMENT_ROOT`, outside the web
root, under a **generated** filename. `file_name` holds the original name
for display only — it is never used as a path, because the original name is
the traversal vector.

Files are served through an **authorising endpoint** that writes an audit
row on every access (F-53). There is no static mount. Attachments are never
cached offline: a prescription image is clinical material and must not
survive on a device that has left the pharmacy.
"""

import uuid

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin

#: The 10 MB limit (data-dictionary §13.7).
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024

#: The content types the upload endpoint accepts.
ALLOWED_ATTACHMENT_CONTENT_TYPES = (
    "image/jpeg",
    "image/png",
    "image/webp",
    "application/pdf",
)


class PrescriptionAttachment(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "prescription_attachments"

    __table_args__ = (
        CheckConstraint("file_size > 0", name="file_size"),
        CheckConstraint("file_size <= 10485760", name="file_size_max"),
        Index("ix_prescription_attachments_prescription_id", "prescription_id"),
    )

    prescription_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("prescriptions.id", ondelete="CASCADE"), nullable=False
    )
    #: The original filename. Never used as a path.
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    #: The generated path, relative to `ATTACHMENT_ROOT`.
    stored_path: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    #: SHA-256 of the content, for integrity.
    file_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(String(250))
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_members.id", ondelete="RESTRICT"), nullable=False
    )
