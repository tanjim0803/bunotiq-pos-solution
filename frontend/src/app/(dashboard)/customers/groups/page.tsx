"use client";

import { useMemo, useState } from "react";
import { Plus, UserRound, UsersRound } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import { CustomerStat } from "@/components/customers/customer-stat";
import {
  CustomerGroupCard,
  type CustomerGroup,
} from "@/components/customers/customer-group-card";
import { AddGroupModal } from "@/components/customers/add-group-modal";

const groups: CustomerGroup[] = [
  {
    name: "Regular",
    members: 156,
    description: "Standard customers with no special discounts",
    discount: 0,
    totalSpent: 45200,
    icon: UsersRound,
    tone: "brand",
  },
  {
    name: "Premium",
    members: 42,
    description: "High-value customers with exclusive benefits",
    discount: 10,
    totalSpent: 128500,
    icon: UsersRound,
    tone: "brand",
  },
  {
    name: "Senior Citizen",
    members: 67,
    description: "Customers aged 60 and above with special discounts",
    discount: 15,
    totalSpent: 34800,
    icon: UserRound,
    tone: "blue",
  },
  {
    name: "Corporate",
    members: 23,
    description: "Business accounts and corporate wellness programs",
    discount: 12,
    totalSpent: 89400,
    icon: UserRound,
    tone: "green",
  },
  {
    name: "Wholesale",
    members: 15,
    description: "Bulk purchase customers with volume pricing",
    discount: 20,
    totalSpent: 234600,
    icon: UsersRound,
    tone: "amber",
  },
  {
    name: "Insurance",
    members: 89,
    description: "Customers with insurance coverage partnerships",
    discount: 5,
    totalSpent: 67300,
    icon: UserRound,
    tone: "rose",
  },
];

const totalMembers = groups.reduce((sum, group) => sum + group.members, 0);
const averageDiscount = Math.round(
  groups.reduce((sum, group) => sum + group.discount, 0) / groups.length
);

export default function CustomerGroupsPage() {
  const [query, setQuery] = useState("");
  const [addOpen, setAddOpen] = useState(false);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return groups;

    return groups.filter(
      (group) =>
        group.name.toLowerCase().includes(term) ||
        group.description.toLowerCase().includes(term)
    );
  }, [query]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Customer Groups"
        description={`Organize customers into groups with special benefits (${groups.length} groups)`}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            Add Group
          </ActionButton>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <CustomerStat label="Total Groups" value={groups.length} />
        <CustomerStat label="Total Members" value={totalMembers} />
        <CustomerStat label="Avg. Discount" value={`${averageDiscount}%`} />
      </div>

      <Toolbar>
        <SearchField
          placeholder="Search groups..."
          value={query}
          onChange={setQuery}
        />
      </Toolbar>

      {filtered.length === 0 ? (
        <div className="rounded-xl border border-line bg-panel px-5 py-14 text-center text-[13px] text-faint">
          No groups match your search.
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((group) => (
            <CustomerGroupCard key={group.name} group={group} />
          ))}
        </div>
      )}

      <AddGroupModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
