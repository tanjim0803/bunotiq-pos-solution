"""The permission catalogue.

The catalogue is the contract between the backend's enforcement and the
frontend's screens. If the two ever disagree, the frontend either hides a
button the user should have, or shows one the server will refuse.

So the catalogue is checked from both ends:

- the Python module is internally consistent, and
- the **seeded database** carries exactly the same 70 keys, in the same 15
  groups, with the same 5 role seed sets.

**Why the database and not a frontend file.** The frontend used to mirror
the catalogue in a TypeScript file, and this test compared the two. The
frontend no longer does that — the permissions screen reads
`GET /permissions` and the roles screen reads each role's own keys from
the server, so a static mirror would have been a second copy of the truth
that could drift and that nothing reads.

The seeded table is the better check anyway. The guards read the **rows**,
so a key that is in the catalogue but not in the table is a right that is
documented and unenforced. That is not hypothetical: the two Phase 8 keys
`devices.view` and `settings.view_roles` were guarded by live routers and
were missing from the table until migration `0013` seeded them.
"""

import re

import pytest

from app.core.permissions import (
    CLINICAL_NOTES_PERMISSION,
    PERMISSION_GROUP_KEYS,
    PERMISSION_KEYS,
    PERMISSION_SPECS,
    ROLE_SEEDS,
    SYSTEM_ROLE_KEYS,
    group_of,
    is_permission_key,
)

# The number the docs state. If the catalogue changes, the docs change
# with it — this test is where that starts.
EXPECTED_PERMISSION_COUNT = 70
EXPECTED_GROUP_COUNT = 15


def test_the_catalogue_holds_70_permissions() -> None:
    """The catalogue has the documented size."""
    assert len(PERMISSION_SPECS) == EXPECTED_PERMISSION_COUNT
    assert len(PERMISSION_KEYS) == EXPECTED_PERMISSION_COUNT


def test_the_catalogue_spans_15_groups() -> None:
    """The catalogue has the documented number of groups.

    The specification used to say "8 groups", which is arithmetically
    impossible for these keys — they span 15 first segments.
    """
    assert len(PERMISSION_GROUP_KEYS) == EXPECTED_GROUP_COUNT


def test_permission_keys_are_unique() -> None:
    """No key appears twice."""
    keys = [spec.key for spec in PERMISSION_SPECS]
    assert len(keys) == len(set(keys))


def test_every_key_belongs_to_its_own_group() -> None:
    """A key's group is its first dotted segment."""
    for spec in PERMISSION_SPECS:
        assert spec.group_key == spec.key.split(".")[0]
        assert group_of(spec.key) == spec.group_key


def test_every_key_is_dotted_snake_case() -> None:
    """The keys are dotted snake_case, not camelCase.

    A camelCase key would look out of place beside the other 69 and would
    not match the documentation.
    """
    for key in PERMISSION_KEYS:
        assert re.fullmatch(r"[a-z]+(_[a-z]+)*(\.[a-z]+(_[a-z]+)*)+", key), key


def test_every_spec_has_a_label_and_a_description() -> None:
    """The settings screen needs both."""
    for spec in PERMISSION_SPECS:
        assert spec.label
        assert spec.description


def test_is_permission_key_recognises_real_keys() -> None:
    """The lookup helper works."""
    assert is_permission_key("sales.create") is True
    assert is_permission_key("sales.createSale") is False
    assert is_permission_key("sales.nonsense") is False


def test_the_group_keys_are_the_ones_the_spec_lists() -> None:
    """The 15 groups are the documented ones."""
    assert PERMISSION_GROUP_KEYS == (
        "inventory",
        "sales",
        "purchases",
        "customers",
        "finance",
        "reports",
        "settings",
        "prescriptions",
        "sync",
        "dashboard",
        "stock",
        "devices",
        "audit_logs",
        "notifications",
        "help",
    )


# --- The role seeds ------------------------------------------------------------


def test_there_are_five_system_roles() -> None:
    """The five documented roles are seeded."""
    assert set(ROLE_SEEDS) == set(SYSTEM_ROLE_KEYS)
    assert len(ROLE_SEEDS) == 5


@pytest.mark.parametrize("role_key", sorted(ROLE_SEEDS))
def test_every_role_seed_names_real_permissions(role_key: str) -> None:
    """A seed cannot name a permission that does not exist."""
    unknown = set(ROLE_SEEDS[role_key]) - PERMISSION_KEYS
    assert unknown == set()


@pytest.mark.parametrize("role_key", sorted(ROLE_SEEDS))
def test_no_role_seed_repeats_a_permission(role_key: str) -> None:
    """A seed is a set, not a list with duplicates."""
    keys = ROLE_SEEDS[role_key]
    assert len(keys) == len(set(keys))


def test_the_administrator_holds_every_permission() -> None:
    """The administrator's "All Access" tag is true.

    It was not before — the seed listed 24 of the 70, so the tag was a
    lie (known defect 7).
    """
    assert set(ROLE_SEEDS["administrator"]) == set(PERMISSION_KEYS)
    assert len(ROLE_SEEDS["administrator"]) == EXPECTED_PERMISSION_COUNT


def test_the_pharmacist_may_read_clinical_notes() -> None:
    """The pharmacist holds the clinical-notes permission (DEC-9)."""
    assert CLINICAL_NOTES_PERMISSION in ROLE_SEEDS["pharmacist"]


def test_the_cashier_may_not_read_clinical_notes() -> None:
    """The cashier may read a prescription but not its clinical notes (DEC-9)."""
    assert "prescriptions.view" in ROLE_SEEDS["cashier"]
    assert CLINICAL_NOTES_PERMISSION not in ROLE_SEEDS["cashier"]


def test_the_manager_may_not_read_clinical_notes() -> None:
    """Clinical notes are for the pharmacist and the administrator only (DEC-9)."""
    assert CLINICAL_NOTES_PERMISSION not in ROLE_SEEDS["manager"]


def test_only_the_pharmacist_and_administrator_read_clinical_notes() -> None:
    """No other role accidentally holds it."""
    holders = {
        role_key
        for role_key, keys in ROLE_SEEDS.items()
        if CLINICAL_NOTES_PERMISSION in keys
    }
    assert holders == {"pharmacist", "administrator"}


def test_the_cashier_holds_no_administrative_permission() -> None:
    """A cashier cannot manage staff, roles or devices."""
    for key in (
        "settings.manage_staff",
        "settings.manage_roles",
        "settings.general_settings",
        "devices.approve",
        "devices.revoke",
        "audit_logs.view",
    ):
        assert key not in ROLE_SEEDS["cashier"], key


def test_the_cashier_may_not_void_a_sale_or_apply_a_discount() -> None:
    """Voiding and discounting are sensitive permissions."""
    assert "sales.void" not in ROLE_SEEDS["cashier"]
    assert "sales.discount.apply" not in ROLE_SEEDS["cashier"]


# --- The seeded database -------------------------------------------------------
#
# **The catalogue is checked against the database, not against a frontend
# file.** The frontend used to mirror the catalogue in a TypeScript file,
# and a test compared the two. The frontend no longer does that: the
# permissions screen reads `GET /permissions`, and the roles screen reads
# the roles' own keys from the server. A static mirror would have been a
# second copy of the truth that could drift, and the frontend no longer
# needs one.
#
# So the check that matters is the one against the **seeded table** — the
# rows the guards actually read. A key in the catalogue that is not in the
# table is a right that is documented and unenforced, which is exactly
# the failure this section exists to catch.


@pytest.mark.asyncio
async def test_the_seeded_table_carries_every_catalogue_key(session) -> None:
    """The `permissions` table holds exactly the catalogue's keys.

    This is the check that catches a permission added to the catalogue
    but never seeded. The two Phase 8 keys — `devices.view` and
    `settings.view_roles` — are guarded by live routers, and before
    migration `0013` they were in the catalogue and absent from the
    table, so the guards had no row to match.
    """
    from sqlalchemy import select

    from app.models.permissions import Permission

    rows = (await session.execute(select(Permission.permission_key))).scalars().all()
    assert set(rows) == set(PERMISSION_KEYS)
    assert len(rows) == EXPECTED_PERMISSION_COUNT


@pytest.mark.asyncio
async def test_the_seeded_table_carries_every_group(session) -> None:
    """The seeded groups are the catalogue's 15."""
    from sqlalchemy import select

    from app.models.permissions import Permission

    rows = (await session.execute(select(Permission.group_key))).scalars().all()
    assert set(rows) == set(PERMISSION_GROUP_KEYS)
    assert len(set(rows)) == EXPECTED_GROUP_COUNT


@pytest.mark.asyncio
async def test_every_seeded_role_holds_its_catalogue_keys(session) -> None:
    """Each seeded role's grants are the catalogue's role seeds.

    The grants are what the guards read, so a role whose grants fall
    short of its catalogue set is a role that cannot do what the
    catalogue says it may do.

    The query is scoped to the five **system** roles, because other
    tests create roles of their own and a role with a random key would
    otherwise be read as a seeded role that had lost its grants.
    """
    from sqlalchemy import select

    from app.models.permissions import Permission
    from app.models.role_permissions import RolePermission
    from app.models.roles import Role

    rows = (
        await session.execute(
            select(Role.role_key, Permission.permission_key)
            .join(RolePermission, RolePermission.role_id == Role.id)
            .join(Permission, Permission.id == RolePermission.permission_id)
            .where(Role.role_key.in_(list(ROLE_SEEDS)))
        )
    ).all()

    held: dict[str, set[str]] = {}
    for role_key, permission_key in rows:
        held.setdefault(role_key, set()).add(permission_key)

    assert set(held) == set(ROLE_SEEDS)
    for role_key, expected in ROLE_SEEDS.items():
        assert held[role_key] == set(expected), role_key


@pytest.mark.asyncio
async def test_the_seeded_administrator_holds_every_permission(session) -> None:
    """The Administrator's grants are the whole catalogue.

    The "All Access" tag on the roles screen is **computed** from this,
    so a role that is missing one key would be tagged as less than full
    while the catalogue says otherwise.
    """
    from sqlalchemy import select

    from app.models.permissions import Permission
    from app.models.role_permissions import RolePermission
    from app.models.roles import Role

    rows = (
        (
            await session.execute(
                select(Permission.permission_key)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .join(Role, Role.id == RolePermission.role_id)
                .where(Role.role_key == "administrator")
            )
        )
        .scalars()
        .all()
    )

    assert set(rows) == set(PERMISSION_KEYS)
    assert len(rows) == EXPECTED_PERMISSION_COUNT


def test_no_key_is_left_in_camel_case() -> None:
    """No camelCase key survived.

    The old frontend file used keys like `inventory.viewMedicines`. If any
    of them survived in the catalogue, the frontend would be sending a key
    the server has never heard of.
    """
    camel_case = [
        key for key in PERMISSION_KEYS if re.search(r"[A-Z]", key.split(".")[-1])
    ]
    assert camel_case == []


def test_every_alias_points_at_a_real_permission() -> None:
    """The contract alias table never names a permission that is not there.

    A typo in the mapping would leave a contract name pointing at
    nothing, and the document would say something false.
    """
    from app.core.permission_aliases import CONTRACT_ALIASES

    unknown = sorted(
        target for target in CONTRACT_ALIASES.values() if target not in PERMISSION_KEYS
    )
    assert unknown == []


def test_no_alias_shadows_a_canonical_key() -> None:
    """An alias never maps onto a name that is itself canonical.

    Otherwise the mapping would be ambiguous — the same name would mean
    two different things depending on which table was consulted.
    """
    from app.core.permission_aliases import CONTRACT_ALIASES

    shadowed = sorted(alias for alias in CONTRACT_ALIASES if alias in PERMISSION_KEYS)
    assert shadowed == []


def test_a_canonical_key_maps_to_itself() -> None:
    """The mapping is idempotent on a canonical key."""
    from app.core.permission_aliases import canonical_key

    for key in PERMISSION_KEYS:
        assert canonical_key(key) == key


def test_an_alias_maps_to_its_canonical_key() -> None:
    """Every alias resolves through `canonical_key`."""
    from app.core.permission_aliases import CONTRACT_ALIASES, canonical_key

    for alias, target in CONTRACT_ALIASES.items():
        assert canonical_key(alias) == target
