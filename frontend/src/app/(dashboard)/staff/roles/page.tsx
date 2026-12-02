"use client";

import { useMemo, useState } from "react";
import { Plus } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import { RoleCard, type Role } from "@/components/staff/role-card";
import { AddRoleModal } from "@/components/staff/add-role-modal";

const roles: Role[] = [
  {
    name: "Administrator",
    members: 1,
    description: "Full system access with all permissions",
    tone: "rose",
    tags: [{ label: "All Access", tone: "brand" }],
  },
  {
    name: "Pharmacist",
    members: 3,
    description: "Manage prescriptions, inventory, and sales",
    tone: "green",
    tags: [
      { label: "Inventory" },
      { label: "Sales" },
      { label: "Prescriptions" },
      { label: "Customers" },
      { label: "Reports" },
    ],
  },
  {
    name: "Cashier",
    members: 2,
    description: "Process sales and handle payments",
    tone: "blue",
    tags: [{ label: "Sales" }, { label: "Customers" }, { label: "Pos" }],
  },
  {
    name: "Inventory Clerk",
    members: 1,
    description: "Manage stock, transfers, and adjustments",
    tone: "amber",
    tags: [
      { label: "Inventory" },
      { label: "Transfers" },
      { label: "Adjustments" },
      { label: "Barcodes" },
    ],
  },
  {
    name: "Manager",
    members: 1,
    description: "Supervise operations and view reports",
    tone: "green",
    tags: [
      { label: "Reports" },
      { label: "Staff" },
      { label: "Settings" },
      { label: "Inventory" },
      { label: "Sales" },
    ],
  },
];

export default function RolesPage() {
  const [query, setQuery] = useState("");
  const [addOpen, setAddOpen] = useState(false);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return roles;

    return roles.filter(
      (role) =>
        role.name.toLowerCase().includes(term) ||
        role.description.toLowerCase().includes(term) ||
        role.tags.some((tag) => tag.label.toLowerCase().includes(term))
    );
  }, [query]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Roles & Permissions"
        description={`Manage user roles and access levels (${roles.length} roles)`}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            Add Role
          </ActionButton>
        }
      />

      <Toolbar>
        <SearchField
          placeholder="Search roles..."
          value={query}
          onChange={setQuery}
        />
      </Toolbar>

      {filtered.length === 0 ? (
        <div className="dash-in rounded-xl border border-line bg-panel px-5 py-12 text-center text-[13px] text-faint">
          No roles match your search.
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((role) => (
            <RoleCard key={role.name} role={role} />
          ))}
        </div>
      )}

      <AddRoleModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
