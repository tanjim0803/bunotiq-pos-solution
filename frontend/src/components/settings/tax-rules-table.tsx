"use client";

import { useState } from "react";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { SettingsSection } from "@/components/settings/settings-section";
import { ActionButton } from "@/components/inventory/action-button";
import { StatusBadge } from "@/components/inventory/status-badge";

type TaxRule = {
  id: number;
  name: string;
  rate: string;
  type: string;
  status: "Active" | "Inactive";
};

const initialRules: TaxRule[] = [
  { id: 1, name: "Standard Sales Tax", rate: "10%", type: "Sales", status: "Active" },
  {
    id: 2,
    name: "Reduced Tax (Essentials)",
    rate: "5%",
    type: "Sales",
    status: "Active",
  },
  { id: 3, name: "Tax Exempt", rate: "0%", type: "Exempt", status: "Active" },
  { id: 4, name: "Purchase Tax", rate: "10%", type: "Purchase", status: "Active" },
];

const headers = [
  { label: "Name", className: "text-left" },
  { label: "Rate", className: "text-left" },
  { label: "Type", className: "text-left" },
  { label: "Status", className: "text-left" },
  { label: "Actions", className: "text-right" },
];

export function TaxRulesTable() {
  const [rules, setRules] = useState(initialRules);

  function addRule() {
    setRules((current) => [
      ...current,
      {
        id: Date.now(),
        name: "New Tax Rule",
        rate: "0%",
        type: "Sales",
        status: "Inactive",
      },
    ]);
  }

  function removeRule(id: number) {
    setRules((current) => current.filter((rule) => rule.id !== id));
  }

  return (
    <SettingsSection
      title="Tax Rules"
      bodyClassName="px-0 pt-4 pb-0"
      action={
        <ActionButton variant="primary" size="sm" onClick={addRule}>
          <Plus className="size-4" strokeWidth={2.2} />
          Add Rule
        </ActionButton>
      }
    >
      <div className="scrollbar-thin overflow-x-auto">
        <table className="w-full min-w-[640px] border-collapse">
          <thead>
            <tr className="border-y border-line bg-surface-soft">
              {headers.map((header) => (
                <th
                  key={header.label}
                  scope="col"
                  className={`px-5 py-3 text-[10.5px] font-medium tracking-[0.09em] whitespace-nowrap text-faint uppercase sm:px-6 ${header.className}`}
                >
                  {header.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rules.map((rule) => (
              <tr
                key={rule.id}
                className="border-b border-line-soft transition-colors last:border-b-0 hover:bg-surface-hover"
              >
                <td className="px-5 py-3.5 text-[13px] font-medium whitespace-nowrap text-strong sm:px-6">
                  {rule.name}
                </td>
                <td className="px-5 py-3.5 text-[13px] whitespace-nowrap text-body sm:px-6">
                  {rule.rate}
                </td>
                <td className="px-5 py-3.5 text-[12.5px] whitespace-nowrap text-subtle sm:px-6">
                  {rule.type}
                </td>
                <td className="px-5 py-3.5 sm:px-6">
                  <StatusBadge
                    tone={rule.status === "Active" ? "positive" : "neutral"}
                  >
                    {rule.status}
                  </StatusBadge>
                </td>
                <td className="px-5 py-3.5 sm:px-6">
                  <div className="flex items-center justify-end gap-1">
                    <button
                      type="button"
                      aria-label={`Edit ${rule.name}`}
                      className="grid size-7 place-items-center rounded-md text-faint transition-colors hover:bg-surface-hover hover:text-foreground"
                    >
                      <Pencil className="size-[15px]" strokeWidth={1.9} />
                    </button>
                    <button
                      type="button"
                      onClick={() => removeRule(rule.id)}
                      aria-label={`Delete ${rule.name}`}
                      className="grid size-7 place-items-center rounded-md text-faint transition-colors hover:bg-negative/10 hover:text-negative"
                    >
                      <Trash2 className="size-[15px]" strokeWidth={1.9} />
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </SettingsSection>
  );
}
