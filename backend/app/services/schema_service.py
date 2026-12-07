"""The database's schema, and whether it matches the running code.

**The chain is read from the migration files, not from a list kept
somewhere else.** `alembic/versions/*.py` each declare a `revision` and
a `down_revision`, and those declarations *are* the chain. A second copy
of it — a list of revision names in a Python file, or a hardcoded
"current schema" string — would be correct only until the next
migration, and it would be wrong exactly when the check matters.

Reading the files is safe because it is done with `ast`, not by
importing them. A migration file imports the models and calls
`op.create_table`; importing one to read its revision would open a
database connection as a side effect.
"""

from __future__ import annotations

import ast
from functools import lru_cache
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.version import SchemaStatus

#: Where the migration files live.
VERSIONS_DIRECTORY = Path(__file__).resolve().parents[2] / "alembic" / "versions"


def _versions_directory() -> Path:
    """The directory the migrations live in.

    Resolved from this file's own location rather than from the working
    directory, because the working directory of a container running the
    API is not the repository root and a path relative to it would not
    be found.
    """
    return VERSIONS_DIRECTORY


def _read_revision(path: Path) -> tuple[str, str | None] | None:
    """The `(revision, down_revision)` a migration file declares.

    Read with `ast`, so the file is **parsed** and never imported. A
    migration module's import side effects — opening a connection,
    reading the settings — do not happen.
    """
    try:
        source = path.read_text(encoding="utf-8")
    except OSError:
        return None

    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError:
        return None

    revision: str | None = None
    down_revision: str | None = None

    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue

        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        value = node.value

        for target in targets:
            if not isinstance(target, ast.Name):
                continue

            if target.id == "revision" and isinstance(value, ast.Constant):
                if isinstance(value.value, str):
                    revision = value.value
            elif target.id == "down_revision" and value is not None:
                # `down_revision` is either a string or a sequence of
                # strings. A sequence means a branch, which this chain
                # does not have — the branch is flattened to its first
                # element so the order is still readable.
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    down_revision = value.value
                elif isinstance(value, (ast.List, ast.Tuple)):
                    for element in value.elts:
                        if isinstance(element, ast.Constant) and isinstance(
                            element.value, str
                        ):
                            down_revision = element.value
                            break

    if revision is None:
        return None
    return revision, down_revision


@lru_cache(maxsize=1)
def revision_order() -> dict[str, int]:
    """Every revision in the chain, mapped to its position.

    The position is the number of revisions from the beginning of the
    chain. The root revision is `0`, the one after it is `1`, and so on.

    A revision that is not in the chain is **absent** from the map
    rather than given a made-up position. The caller treats an absent
    revision as "ahead", which is the safe direction.
    """
    directory = _versions_directory()
    if not directory.is_dir():
        return {}

    edges: dict[str, str | None] = {}
    for path in sorted(directory.glob("*.py")):
        if path.name.startswith("__"):
            continue
        parsed = _read_revision(path)
        if parsed is None:
            continue
        revision, down_revision = parsed
        edges[revision] = down_revision

    # Walk back from each revision to the root, counting the steps. The
    # chain is walked from every revision rather than from a guessed
    # root, so a file whose name does not sort into place still gets
    # the right position.
    positions: dict[str, int] = {}
    for revision in edges:
        steps = 0
        seen: set[str] = set()
        current = revision
        while current is not None and current in edges and current not in seen:
            seen.add(current)
            parent = edges[current]
            if parent is None:
                break
            steps += 1
            current = parent
        positions[revision] = steps

    return positions


@lru_cache(maxsize=1)
def head_revision() -> str:
    """The revision at the head of the chain.

    The head is the revision that no other revision points at — the
    one the next migration will descend from.
    """
    directory = _versions_directory()
    if not directory.is_dir():
        return ""

    edges: dict[str, str | None] = {}
    for path in sorted(directory.glob("*.py")):
        if path.name.startswith("__"):
            continue
        parsed = _read_revision(path)
        if parsed is None:
            continue
        revision, down_revision = parsed
        edges[revision] = down_revision

    parents = {parent for parent in edges.values() if parent is not None}
    heads = [revision for revision in edges if revision not in parents]

    if not heads:
        return ""
    if len(heads) > 1:
        # More than one head means the chain has branched, which is a
        # mistake in the migrations rather than in the shop's data. The
        # names are joined so the operator can see which.
        return ",".join(sorted(heads))
    return heads[0]


async def live_revision(session: AsyncSession) -> str:
    """The revision the live database is stamped with.

    An **empty string** when the database has never been migrated —
    which is a different situation from a database at an older
    revision, and is reported as such.
    """
    try:
        result = await session.execute(text("SELECT version_num FROM alembic_version"))
    except Exception:
        # A database with no `alembic_version` table at all — the
        # migrations have never been run. This is not an error here;
        # the caller decides what an unmigrated database means.
        return ""

    row = result.scalar_one_or_none()
    return row or ""


async def check_schema(session: AsyncSession) -> SchemaStatus:
    """Compare the live database's schema with the one the code expects.

    Returns the `SchemaStatus` from `app.core.version`.
    """
    from app.core.version import compare_schema

    return compare_schema(await live_revision(session))
