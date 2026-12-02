"use client";

import { useMemo, useState } from "react";
import { Plus } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import {
  SupplierCard,
  type Supplier,
} from "@/components/purchases/supplier-card";
import { AddSupplierModal } from "@/components/purchases/add-supplier-modal";

const suppliers: Supplier[] = [
  {
    name: "PharmaCorp Distribution",
    contact: "Ahmad Hassan",
    phone: "+1-555-0101",
    email: "ahmad@pharmacorp.com",
    city: "New York",
    balance: 2500,
  },
  {
    name: "GlobalMed Supply",
    contact: "Lisa Chen",
    phone: "+1-555-0102",
    email: "lisa@globalmed.com",
    city: "Los Angeles",
    balance: 1200.5,
  },
  {
    name: "HealthFirst Pharmacy",
    contact: "Mark Johnson",
    phone: "+1-555-0103",
    email: "mark@healthfirst.com",
    city: "Chicago",
    balance: 0,
  },
  {
    name: "MediCare Distributors",
    contact: "Sarah Williams",
    phone: "+1-555-0104",
    email: "sarah@medicare.com",
    city: "Houston",
    balance: 3400,
  },
  {
    name: "BioGenix Labs",
    contact: "David Kim",
    phone: "+1-555-0105",
    email: "david@biogenix.com",
    city: "San Francisco",
    balance: 800,
  },
  {
    name: "NutriPharm Supplies",
    contact: "Emma Brown",
    phone: "+1-555-0106",
    email: "emma@nutripharm.com",
    city: "Miami",
    balance: 150,
  },
];

export default function SuppliersPage() {
  const [query, setQuery] = useState("");
  const [addOpen, setAddOpen] = useState(false);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return suppliers;

    return suppliers.filter(
      (supplier) =>
        supplier.name.toLowerCase().includes(term) ||
        supplier.contact.toLowerCase().includes(term) ||
        supplier.email.toLowerCase().includes(term) ||
        supplier.city.toLowerCase().includes(term)
    );
  }, [query]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Suppliers"
        description={`Manage supplier directory (${suppliers.length} suppliers)`}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            Add Supplier
          </ActionButton>
        }
      />

      <Toolbar>
        <SearchField
          placeholder="Search suppliers..."
          value={query}
          onChange={setQuery}
        />
      </Toolbar>

      {filtered.length === 0 ? (
        <div className="dash-in rounded-xl border border-line bg-panel px-5 py-12 text-center text-[13px] text-faint">
          No suppliers match your search.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((supplier) => (
            <SupplierCard key={supplier.name} supplier={supplier} />
          ))}
        </div>
      )}

      <AddSupplierModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
