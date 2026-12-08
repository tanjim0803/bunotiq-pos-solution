"""What version is running, and what schema does it expect.

**Two versions, not one.** The application has a version (`1.0.0`) and the
database has a version (the Alembic revision). They move together, but
they are not the same thing, and confusing them is how an upgrade ends
up half-applied.

The failure this prevents: a new image is started against an old
database. The application expects a column the database does not have,
and the shop's till starts serving `500`s at the moment the owner
believes they are upgrading. Rather than let that happen silently, the
application **checks** the schema at startup and refuses to serve when
the two do not match — with a message that says which way round they
are wrong.

**The version is one value in one place.** `APP_VERSION` here is what
the operator sees on `/health` and what the deploy script compares
against. A version number written in two places is two numbers that
disagree, and the disagreement is discovered during an incident.
"""

from __future__ import annotations

from dataclasses import dataclass

#: The application's version.
#:
#: **Semantic versioning.** The major version changes when a schema
#: migration is not backward-compatible — when an old database cannot
#: serve the new application, or the new application cannot serve an old
#: database. The minor version changes when it is. The patch version
#: changes when nothing about the shape changes at all.
#:
#: The deploy script reads this to decide whether a rollback needs a
#: schema migration of its own, so it is **not** a decorative string.
APP_VERSION = "1.0.0"

#: The Alembic revision this build of the application expects.
#:
#: This is the **head** of the migration chain — the revision the code
#: was written against. It is checked against the live database's
#: `alembic_version` at startup.
#:
#: Every migration that is added must bump this. A forgotten bump is
#: the failure the check exists to catch, so the check is written to
#: be exact rather than forgiving.
EXPECTED_SCHEMA_REVISION = "0017_seed_notifications_view"


@dataclass(frozen=True)
class SchemaStatus:
    """How the database's schema compares with the one the code expects."""

    #: The revision the live database is stamped with. Empty when the
    #: database has never been migrated.
    actual: str

    #: The revision this build expects.
    expected: str

    #: Whether the two agree.
    matches: bool

    #: Whether the database is **ahead** of the code — it has migrations
    #: this build has never seen. This is the dangerous direction: the
    #: database may carry columns and tables this build does not know
    #: about, and a rollback would take them away.
    ahead: bool

    def describe(self) -> str:
        """A sentence the operator can act on.

        The message names the direction of the mismatch, because
        "run the migrations" and "roll back the application" are
        opposite instructions and an operator who is given the wrong
        one will do the wrong thing to a pharmacy's records.
        """
        if self.matches:
            return f"Schema {self.actual} matches this build."

        if not self.actual:
            return (
                f"The database has no schema (expected {self.expected}). "
                "Run the migrations before starting the application."
            )

        if self.ahead:
            return (
                f"The database is at schema {self.actual}, but this build "
                f"expects {self.expected}. The database is ahead of the "
                "application. Roll the application back to the version "
                "that matches the database, or restore a backup."
            )

        return (
            f"The database is at schema {self.actual}, but this build "
            f"expects {self.expected}. Run the migrations before starting "
            "the application."
        )


def compare_schema(actual: str) -> SchemaStatus:
    """Compare the live database's revision with the one the code expects.

    The comparison is on the **revision chain**, not on string equality,
    so a database at an older revision is correctly recognised as
    "behind" rather than merely "different".

    The chain is read from the migration files themselves. A hardcoded
    list would be a second copy of the chain, and it would go stale the
    first time a migration was added — which is exactly when the check
    matters most.
    """
    from app.services.schema_service import revision_order

    expected = EXPECTED_SCHEMA_REVISION
    actual = (actual or "").strip()

    if actual == expected:
        return SchemaStatus(actual=actual, expected=expected, matches=True, ahead=False)

    if not actual:
        # A database with **no** schema is behind, not ahead. The
        # migrations have never been run against it. Telling the
        # operator to roll back the application would be the wrong
        # advice in the most confusing way possible — there is nothing
        # to roll back to.
        return SchemaStatus(
            actual=actual, expected=expected, matches=False, ahead=False
        )

    order = revision_order()
    expected_index = order.get(expected)
    actual_index = order.get(actual)

    # A revision the chain does not know about — a database migrated by a
    # newer build, or a hand-edited `alembic_version` — is treated as
    # **ahead**, which is the safe direction to be wrong in: the operator
    # is told to roll back rather than to migrate forward into a schema
    # the code does not know.
    ahead = True
    if expected_index is not None and actual_index is not None:
        ahead = actual_index > expected_index

    return SchemaStatus(actual=actual, expected=expected, matches=False, ahead=ahead)
