"use client";

import { useMemo, useState } from "react";
import { Download } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { Pagination } from "@/components/inventory/pagination";
import { ViewButton } from "@/components/sales/view-button";

type HistoryAction = "Created" | "Dispensed" | "Partial" | "Expired";

type HistoryEntry = {
  id: string;
  action: HistoryAction;
  prescription: string;
  patient: string;
  details: string;
  by: string;
  date: string;
  time: string;
};

const history: HistoryEntry[] = [
  {
    id: "hist-008",
    action: "Created",
    prescription: "RX-2024-008",
    patient: "Jennifer White",
    details: "New prescription received from Dr. Emily Ross",
    by: "System",
    date: "Dec 15, 2024",
    time: "10:30 AM",
  },
  {
    id: "hist-001",
    action: "Dispensed",
    prescription: "RX-2024-001",
    patient: "John Smith",
    details: "All medicines dispensed - Amoxicillin 500mg, Omeprazole 20mg",
    by: "Sarah Wilson",
    date: "Dec 15, 2024",
    time: "11:15 AM",
  },
  {
    id: "hist-002",
    action: "Created",
    prescription: "RX-2024-002",
    patient: "Emily Davis",
    details: "New prescription received from Dr. Michael Park",
    by: "System",
    date: "Dec 14, 2024",
    time: "09:45 AM",
  },
  {
    id: "hist-006",
    action: "Partial",
    prescription: "RX-2024-006",
    patient: "Sarah Johnson",
    details: "Partially dispensed - 1 of 2 medicines available",
    by: "Mike Johnson",
    date: "Dec 13, 2024",
    time: "02:30 PM",
  },
  {
    id: "hist-005",
    action: "Dispensed",
    prescription: "RX-2024-005",
    patient: "David Brown",
    details: "All medicines dispensed - 4 items processed",
    by: "Sarah Wilson",
    date: "Dec 12, 2024",
    time: "03:45 PM",
  },
  {
    id: "hist-004",
    action: "Expired",
    prescription: "RX-2024-004",
    patient: "Maria Garcia",
    details: "Prescription expired - validity period ended",
    by: "System",
    date: "Dec 11, 2024",
    time: "12:00 AM",
  },
  {
    id: "hist-007",
    action: "Dispensed",
    prescription: "RX-2024-007",
    patient: "Michael Lee",
    details: "All medicines dispensed - 3 items processed",
    by: "Mike Johnson",
    date: "Dec 10, 2024",
    time: "04:20 PM",
  },
  {
    id: "hist-003",
    action: "Created",
    prescription: "RX-2024-003",
    patient: "Robert Wilson",
    details: "New prescription received from Dr. James Lee",
    by: "System",
    date: "Dec 10, 2024",
    time: "08:00 AM",
  },
  {
    id: "hist-010",
    action: "Dispensed",
    prescription: "RX-2024-006",
    patient: "Sarah Johnson",
    details: "All medicines dispensed - 2 items processed",
    by: "Sarah Wilson",
    date: "Dec 9, 2024",
    time: "11:05 AM",
  },
  {
    id: "hist-009",
    action: "Created",
    prescription: "RX-2024-001",
    patient: "John Smith",
    details: "New prescription received from Dr. Sarah Chen",
    by: "System",
    date: "Dec 8, 2024",
    time: "07:45 AM",
  },
];

const actionTones: Record<HistoryAction, StatusTone> = {
  Created: "info",
  Dispensed: "positive",
  Partial: "warning",
  Expired: "neutral",
};

const actionOptions = [
  { value: "all", label: "All Actions" },
  { value: "Created", label: "Created" },
  { value: "Dispensed", label: "Dispensed" },
  { value: "Partial", label: "Partial" },
  { value: "Expired", label: "Expired" },
];

const columns: TableColumn<HistoryEntry>[] = [
  {
    header: "Action",
    cell: (entry) => (
      <StatusBadge tone={actionTones[entry.action]}>{entry.action}</StatusBadge>
    ),
  },
  {
    header: "Prescription",
    cell: (entry) => (
      <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
        {entry.prescription}
      </span>
    ),
  },
  {
    header: "Patient",
    cell: (entry) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {entry.patient}
      </span>
    ),
  },
  {
    header: "Details",
    cell: (entry) => (
      <span
        title={entry.details}
        className="block max-w-[280px] truncate text-[13px] text-body"
      >
        {entry.details}
      </span>
    ),
  },
  {
    header: "By",
    cell: (entry) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {entry.by}
      </span>
    ),
  },
  {
    header: "Date",
    cell: (entry) => (
      <div className="whitespace-nowrap">
        <span className="block text-[12.5px] font-medium text-strong">
          {entry.date}
        </span>
        <span className="mt-0.5 block text-[11px] text-faint">
          {entry.time}
        </span>
      </div>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (entry) => (
      <ViewButton label={`${entry.prescription} history`} className="ml-auto" />
    ),
  },
];

const pageSize = 8;

export default function PrescriptionHistoryPage() {
  const [query, setQuery] = useState("");
  const [action, setAction] = useState("all");
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return history.filter((entry) => {
      const matchesQuery =
        term.length === 0 ||
        entry.prescription.toLowerCase().includes(term) ||
        entry.patient.toLowerCase().includes(term) ||
        entry.details.toLowerCase().includes(term) ||
        entry.by.toLowerCase().includes(term);

      const matchesAction = action === "all" || entry.action === action;

      return matchesQuery && matchesAction;
    });
  }, [query, action]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, totalPages);
  const rows = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  );
  const from = filtered.length === 0 ? 0 : (currentPage - 1) * pageSize + 1;
  const to = Math.min(currentPage * pageSize, filtered.length);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Prescription History"
        description={`Track all prescription activities and changes (${history.length} entries)`}
        actions={
          <ActionButton variant="outline">
            <Download className="size-4" strokeWidth={1.9} />
            Export History
          </ActionButton>
        }
      />

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search history..."
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
        />
        <Select
          ariaLabel="Filter history by action"
          options={actionOptions}
          value={action}
          onChange={(value) => {
            setAction(value);
            setPage(1);
          }}
          className="sm:w-[150px]"
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={rows}
        getRowKey={(entry) => entry.id}
        minWidth="min-w-[1080px]"
        emptyMessage="No history entries match your search."
        footer={
          <Pagination
            summary={`Showing ${from} to ${to} of ${filtered.length}`}
            page={currentPage}
            totalPages={totalPages}
            onPageChange={setPage}
          />
        }
      />
    </div>
  );
}
