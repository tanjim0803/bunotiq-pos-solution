"""The permission catalogue.

The catalogue is the contract between the backend's enforcement and the
frontend's screens. If the two ever disagree, the frontend either hides a
button the user should have, or shows one the server will refuse.

So the catalogue is checked from both ends:

- the Python module is internally consistent, and
- the frontend's TypeScript file carries **exactly** the same 66 keys, in
  the same 15 groups, with the same 5 role seed sets.

The frontend file is generated from the Python one by
`app/core/generate_frontend_catalogue.py`. This test is what stops a
hand-edit to the frontend from silently drifting away from the server.
"""

import re
from pathlib import Path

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
EXPECTED_PERMISSION_COUNT = 66
EXPECTED_GROUP_COUNT = 15

#: The frontend file that mirrors the catalogue.
FRONTEND_CATALOGUE = (
    Path(__file__).resolve().parents[2]
    / "frontend"
    / "src"
    / "components"
    / "staff"
    / "permission-data.ts"
)


def test_the_catalogue_holds_66_permissions() -> None:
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

    A camelCase key would look out of place beside the other 64 and would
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

    It was not before — the seed listed 24 of the 66, so the tag was a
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


# --- The frontend catalogue ----------------------------------------------------


def test_the_frontend_catalogue_file_exists() -> None:
    """The frontend mirror is there."""
    assert FRONTEND_CATALOGUE.exists(), (
        f"{FRONTEND_CATALOGUE} is missing. Regenerate it with "
        "`python -m app.core.generate_frontend_catalogue`."
    )


@pytest.fixture(scope="module")
def frontend_catalogue() -> str:
    """The frontend catalogue file's contents."""
    return FRONTEND_CATALOGUE.read_text(encoding="utf-8")


def test_the_frontend_carries_the_same_66_keys(
    frontend_catalogue: str,
) -> None:
    """The frontend's permission keys are exactly the catalogue's.

    The group's permissions carry a `description` field, which is how they
    are told apart from the role entries.
    """
    found = set(
        re.findall(
            r'\{ id: "([a-z_.]+)", label: "[^"]*", description:',
            frontend_catalogue,
        )
    )
    assert found == set(PERMISSION_KEYS)
    assert len(found) == EXPECTED_PERMISSION_COUNT


def test_the_frontend_carries_the_same_14_groups(
    frontend_catalogue: str,
) -> None:
    """The frontend's groups are exactly the catalogue's."""
    found = re.findall(r'^    id: "([a-z_]+)",$', frontend_catalogue, re.MULTILINE)
    assert tuple(found) == PERMISSION_GROUP_KEYS


@pytest.mark.parametrize("role_key", sorted(ROLE_SEEDS))
def test_the_frontend_role_seeds_match_the_backend(
    frontend_catalogue: str, role_key: str
) -> None:
    """Each role's default set is the same on both sides."""
    block = re.search(
        rf'"{re.escape(role_key)}": \[(.*?)\n  \],', frontend_catalogue, re.DOTALL
    )
    assert block is not None, f"{role_key} is missing from the frontend file"

    found = set(re.findall(r'"([a-z_.]+)"', block.group(1)))
    assert found == set(ROLE_SEEDS[role_key])


def test_the_frontend_carries_the_same_five_roles(
    frontend_catalogue: str,
) -> None:
    """The frontend's role list is the same five."""
    found = tuple(
        re.findall(r'\{ id: "([a-z-]+)", label: "[^"]+" \},', frontend_catalogue)
    )
    assert found == SYSTEM_ROLE_KEYS


def test_the_frontend_names_no_permission_the_backend_does_not(
    frontend_catalogue: str,
) -> None:
    """No camelCase leftovers.

    The old file used keys like `inventory.viewMedicines`. If any of them
    survived, the frontend would be sending a key the server has never
    heard of.
    """
    camel_case = re.findall(r'"([a-z]+\.[a-z]+[A-Z][A-Za-z]*)"', frontend_catalogue)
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
