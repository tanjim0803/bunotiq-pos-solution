"use client";

import { useMemo, useState } from "react";
import {
  Droplet,
  FlaskConical,
  Package,
  Pill,
  PillBottle,
  Plus,
  Syringe,
  Tablets,
  Wind,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import { IconTile } from "@/components/inventory/icon-tile";
import { RowMenu } from "@/components/inventory/row-menu";
import { AddUnitModal } from "@/components/inventory/add-unit-modal";

type Unit = {
  name: string;
  abbreviation: string;
  description: string;
  medicines: number;
  icon: LucideIcon;
};

const units: Unit[] = [
  {
    name: "Tablets",
    abbreviation: "tab",
    description: "Solid dosage form",
    medicines: 120,
    icon: Tablets,
  },
  {
    name: "Capsules",
    abbreviation: "cap",
    description: "Solid oral dosage in capsules",
    medicines: 85,
    icon: Pill,
  },
  {
    name: "ml",
    abbreviation: "ml",
    description: "Milliliters for liquid medicines",
    medicines: 65,
    icon: Droplet,
  },
  {
    name: "Inhalers",
    abbreviation: "inh",
    description: "Inhalation devices",
    medicines: 18,
    icon: Wind,
  },
  {
    name: "Tubes",
    abbreviation: "tube",
    description: "Topical preparations",
    medicines: 22,
    icon: FlaskConical,
  },
  {
    name: "Sachets",
    abbreviation: "sachet",
    description: "Powder or granule sachets",
    medicines: 15,
    icon: Package,
  },
  {
    name: "Bottles",
    abbreviation: "btl",
    description: "Liquid formulations in bottles",
    medicines: 28,
    icon: PillBottle,
  },
  {
    name: "Injections",
    abbreviation: "inj",
    description: "Injectable preparations",
    medicines: 35,
    icon: Syringe,
  },
];

export default function UnitsPage() {
  const [query, setQuery] = useState("");
  const [addOpen, setAddOpen] = useState(false);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return units;

    return units.filter(
      (unit) =>
        unit.name.toLowerCase().includes(term) ||
        unit.abbreviation.toLowerCase().includes(term) ||
        unit.description.toLowerCase().includes(term)
    );
  }, [query]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Units"
        description={`Manage measurement units (${units.length} units)`}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            Add Unit
          </ActionButton>
        }
      />

      <Toolbar>
        <SearchField
          placeholder="Search units..."
          value={query}
          onChange={setQuery}
        />
      </Toolbar>

      {filtered.length === 0 ? (
        <div className="rounded-xl border border-line bg-panel px-5 py-14 text-center text-[13px] text-faint">
          No units match your search.
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {filtered.map((unit, index) => (
            <article
              key={unit.name}
              className="dash-in group rounded-xl border border-line bg-panel p-4 transition-colors duration-200 hover:border-line-strong hover:bg-panel-raised"
              style={{ animationDelay: `${40 + index * 25}ms` }}
            >
              <div className="flex items-start gap-3">
                <IconTile icon={unit.icon} tone="brand" size="md" />
                <div className="min-w-0 flex-1 pt-0.5">
                  <h2 className="truncate text-[15px] font-semibold tracking-tight text-strong">
                    {unit.name}
                  </h2>
                  <p className="mt-0.5 text-[11px] text-faint">
                    ({unit.abbreviation})
                  </p>
                </div>
                <RowMenu label={unit.name} />
              </div>

              <p className="mt-4 text-[12.5px] leading-relaxed text-muted-foreground">
                {unit.description}
              </p>
              <p className="mt-1.5 text-[11px] text-subtle">
                {unit.medicines} medicines using this unit
              </p>
            </article>
          ))}
        </div>
      )}

      <AddUnitModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
