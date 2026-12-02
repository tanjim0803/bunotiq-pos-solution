"use client";

import { useMemo, useState } from "react";
import {
  Activity,
  Brain,
  Droplet,
  Flower2,
  Heart,
  HeartPulse,
  Pill,
  Plus,
  Sparkles,
  Sun,
  Wind,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import { IconTile, type IconTone } from "@/components/inventory/icon-tile";
import { RowMenu } from "@/components/inventory/row-menu";
import { AddCategoryModal } from "@/components/inventory/add-category-modal";

type Category = {
  name: string;
  count: number;
  description: string;
  icon: LucideIcon;
  tone: IconTone;
};

const categories: Category[] = [
  {
    name: "Antibiotics",
    count: 45,
    description: "Medicines used to treat bacterial infections",
    icon: Pill,
    tone: "rose",
  },
  {
    name: "Analgesics",
    count: 38,
    description: "Pain relief and anti-inflammatory medicines",
    icon: HeartPulse,
    tone: "rose",
  },
  {
    name: "Cardiovascular",
    count: 32,
    description: "Heart and blood pressure medications",
    icon: Heart,
    tone: "pink",
  },
  {
    name: "Diabetes",
    count: 28,
    description: "Blood sugar management medications",
    icon: Droplet,
    tone: "orange",
  },
  {
    name: "Respiratory",
    count: 24,
    description: "Asthma and respiratory condition treatments",
    icon: Wind,
    tone: "cyan",
  },
  {
    name: "Antihistamines",
    count: 22,
    description: "Allergy and anti-histamine medicines",
    icon: Flower2,
    tone: "violet",
  },
  {
    name: "Gastrointestinal",
    count: 30,
    description: "Digestive system and stomach medications",
    icon: Activity,
    tone: "green",
  },
  {
    name: "Vitamins",
    count: 35,
    description: "Vitamins and dietary supplements",
    icon: Sun,
    tone: "amber",
  },
  {
    name: "Dermatology",
    count: 18,
    description: "Skin care and dermatological treatments",
    icon: Sparkles,
    tone: "pink",
  },
  {
    name: "Neurology",
    count: 15,
    description: "Brain and nervous system medications",
    icon: Brain,
    tone: "amber",
  },
];

export default function CategoriesPage() {
  const [query, setQuery] = useState("");
  const [addOpen, setAddOpen] = useState(false);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return categories;

    return categories.filter(
      (category) =>
        category.name.toLowerCase().includes(term) ||
        category.description.toLowerCase().includes(term)
    );
  }, [query]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Categories"
        description={`Organize medicines into categories (${categories.length} categories)`}
        actions={
          <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
            <Plus className="size-4" strokeWidth={2.2} />
            Add Category
          </ActionButton>
        }
      />

      <Toolbar>
        <SearchField
          placeholder="Search categories..."
          value={query}
          onChange={setQuery}
        />
      </Toolbar>

      {filtered.length === 0 ? (
        <div className="rounded-xl border border-line bg-panel px-5 py-14 text-center text-[13px] text-faint">
          No categories match your search.
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {filtered.map((category, index) => (
            <article
              key={category.name}
              className="dash-in group rounded-xl border border-line bg-panel p-4 transition-colors duration-200 hover:border-line-strong hover:bg-panel-raised"
              style={{ animationDelay: `${40 + index * 25}ms` }}
            >
              <div className="flex items-start gap-3">
                <IconTile icon={category.icon} tone={category.tone} size="lg" />
                <div className="min-w-0 flex-1 pt-0.5">
                  <h2 className="truncate text-[15px] font-semibold tracking-tight text-strong">
                    {category.name}
                  </h2>
                  <p className="mt-0.5 text-[11.5px] font-medium text-brand-strong">
                    {category.count} medicines
                  </p>
                </div>
                <RowMenu label={category.name} />
              </div>

              <p className="mt-4 text-[12.5px] leading-relaxed text-muted-foreground">
                {category.description}
              </p>
            </article>
          ))}
        </div>
      )}

      <AddCategoryModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
