"""Regenerate the frontend permission catalogue from the Python one.

Run from `backend/`:

    python -m app.core.generate_frontend_catalogue

The **backend** is the source of truth. This script writes
`frontend/src/components/staff/permission-data.ts` from
`app/core/permissions.py`, so the two cannot drift apart. The test
`tests/test_permission_catalogue.py` then checks that the committed file
still matches — a hand-edited frontend file that was not regenerated
fails the test.
"""

from pathlib import Path

from app.core.permissions import PERMISSION_GROUP_KEYS, PERMISSION_SPECS, ROLE_SEEDS

#: The display label of each group.
GROUP_LABELS = {
    "inventory": "Inventory",
    "sales": "Sales",
    "purchases": "Purchases",
    "customers": "Customers",
    "finance": "Finance",
    "reports": "Reports",
    "settings": "Settings",
    "prescriptions": "Prescriptions",
    "sync": "Sync",
    "dashboard": "Dashboard",
    "stock": "Stock",
    "devices": "Devices",
    "audit_logs": "Audit Logs",
    "notifications": "Notifications",
    "help": "Help",
}

#: The display label of each role.
ROLE_LABELS = {
    "administrator": "Administrator",
    "pharmacist": "Pharmacist",
    "cashier": "Cashier",
    "inventory-clerk": "Inventory Clerk",
    "manager": "Manager",
}

#: The Lucide icon beside each group.
GROUP_ICONS = {
    "inventory": "Pill",
    "sales": "ShoppingCart",
    "purchases": "Package",
    "customers": "Users",
    "finance": "CircleDollarSign",
    "reports": "ChartColumnBig",
    "settings": "Settings",
    "prescriptions": "Stethoscope",
    "sync": "RefreshCw",
    "dashboard": "LayoutDashboard",
    "stock": "Boxes",
    "devices": "MonitorSmartphone",
    "audit_logs": "ScrollText",
    "notifications": "Bell",
    "help": "CircleHelp",
}

#: The path of the generated file, relative to the repository root.
TARGET = Path("frontend/src/components/staff/permission-data.ts")


def _quote(value: str) -> str:
    """A TypeScript string literal for a Python string."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def build() -> str:
    """The contents of the generated file."""
    icons = sorted(set(GROUP_ICONS.values()))
    lines: list[str] = [
        "import {",
        *[f"  {icon}," for icon in icons],
        '} from "lucide-react";',
        'import type { LucideIcon } from "lucide-react";',
        "",
        "export type Permission = {",
        "  id: string;",
        "  label: string;",
        "  description: string;",
        "  isSensitive: boolean;",
        "};",
        "",
        "export type PermissionGroup = {",
        "  id: string;",
        "  label: string;",
        "  icon: LucideIcon;",
        "  permissions: Permission[];",
        "};",
        "",
        "export type PermissionRole = {",
        "  id: string;",
        "  label: string;",
        "};",
        "",
        "export const permissionRoles: PermissionRole[] = [",
    ]

    for role_key in ROLE_SEEDS:
        lines.append(
            f"  {{ id: {_quote(role_key)}, label: {_quote(ROLE_LABELS[role_key])} }},"
        )

    lines += [
        "];",
        "",
        "export const permissionGroups: PermissionGroup[] = [",
    ]

    for group_key in PERMISSION_GROUP_KEYS:
        specs = [spec for spec in PERMISSION_SPECS if spec.group_key == group_key]
        lines += [
            "  {",
            f"    id: {_quote(group_key)},",
            f"    label: {_quote(GROUP_LABELS[group_key])},",
            f"    icon: {GROUP_ICONS[group_key]},",
            "    permissions: [",
        ]
        for spec in specs:
            sensitive = "true" if spec.is_sensitive else "false"
            lines.append(
                f"      {{ id: {_quote(spec.key)}, label: {_quote(spec.label)}, "
                f"description: {_quote(spec.description)}, "
                f"isSensitive: {sensitive} }},"
            )
        lines += ["    ],", "  },"]

    lines += [
        "];",
        "",
        "/**",
        " * The permissions each role holds by default.",
        " *",
        " * The backend is the source of truth: `backend/app/core/permissions.py`.",
        " * This file is generated from it by",
        " * `backend/app/core/generate_frontend_catalogue.py`, and",
        " * `backend/tests/test_permission_catalogue.py` fails if the two ever",
        " * drift apart.",
        " */",
        "export const rolePermissionDefaults: Record<string, string[]> = {",
    ]

    for role_key, keys in ROLE_SEEDS.items():
        lines.append(f"  {_quote(role_key)}: [")
        for key in sorted(keys):
            lines.append(f"    {_quote(key)},")
        lines.append("  ],")

    lines += ["};", ""]
    return "\n".join(lines)


def main() -> int:
    """Write the generated file."""
    repository_root = Path(__file__).resolve().parents[3]
    target = repository_root / TARGET

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build(), encoding="utf-8")
    print(f"Wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
