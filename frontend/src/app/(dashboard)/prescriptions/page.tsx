"use client";

import { useMemo, useState } from "react";
import { Download, FileText, Plus } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { RowMenu } from "@/components/inventory/row-menu";
import { SummaryCard } from "@/components/inventory/summary-card";
import { Pagination } from "@/components/inventory/pagination";
import { AddPrescriptionModal } from "@/components/prescriptions/add-prescription-modal";

type PrescriptionStatus = "Active" | "Expired";

type Prescription = {
  rx: string;
  patient: string;
  doctor: string;
  hospital: string;
  meds: number;
  issueDate: string;
  status: PrescriptionStatus;
  dispensed: boolean;
};

const prescriptions: Prescription[] = [
  {
    rx: "RX-2024-001",
    patient: "John Smith",
    doctor: "Dr. Sarah Chen",
    hospital: "City General Hospital",
    meds: 3,
    issueDate: "Dec 15, 2024",
    status: "Active",
    dispensed: true,
  },
  {
    rx: "RX-2024-002",
    patient: "Emily Davis",
    doctor: "Dr. Michael Park",
    hospital: "St. Mary Medical Center",
    meds: 2,
    issueDate: "Dec 14, 2024",
    status: "Active",
    dispensed: false,
  },
  {
    rx: "RX-2024-003",
    patient: "Robert Wilson",
    doctor: "Dr. James Lee",
    hospital: "City General Hospital",
    meds: 5,
    issueDate: "Dec 13, 2024",
    status: "Active",
    dispensed: true,
  },
  {
    rx: "RX-2024-004",
    patient: "Maria Garcia",
    doctor: "Dr. Sarah Chen",
    hospital: "HealthFirst Clinic",
    meds: 1,
    issueDate: "Dec 10, 2024",
    status: "Expired",
    dispensed: false,
  },
  {
    rx: "RX-2024-005",
    patient: "David Brown",
    doctor: "Dr. Emily Ross",
    hospital: "Metro Hospital",
    meds: 4,
    issueDate: "Dec 12, 2024",
    status: "Active",
    dispensed: true,
  },
  {
    rx: "RX-2024-006",
    patient: "Sarah Johnson",
    doctor: "Dr. Michael Park",
    hospital: "St. Mary Medical Center",
    meds: 2,
    issueDate: "Dec 11, 2024",
    status: "Active",
    dispensed: false,
  },
  {
    rx: "RX-2024-007",
    patient: "Michael Lee",
    doctor: "Dr. James Lee",
    hospital: "City General Hospital",
    meds: 3,
    issueDate: "Dec 8, 2024",
    status: "Expired",
    dispensed: true,
  },
  {
    rx: "RX-2024-008",
    patient: "Jennifer White",
    doctor: "Dr. Emily Ross",
    hospital: "HealthFirst Clinic",
    meds: 2,
    issueDate: "Dec 15, 2024",
    status: "Active",
    dispensed: false,
  },
];

const statusTones: Record<PrescriptionStatus, StatusTone> = {
  Active: "positive",
  Expired: "neutral",
};

const filterOptions = [
  { value: "all", label: "All Status" },
  { value: "Active", label: "Active" },
  { value: "Expired", label: "Expired" },
  { value: "Dispensed", label: "Dispensed" },
  { value: "Pending", label: "Pending" },
];

function RxIcon() {
  return (
    <span className="grid size-6 shrink-0 place-items-center rounded-md border border-line bg-panel-raised text-subtle">
      <FileText className="size-3.5" strokeWidth={1.9} />
    </span>
  );
}

const columns: TableColumn<Prescription>[] = [
  {
    header: "RX #",
    cell: (item) => (
      <div className="flex items-center gap-2.5">
        <RxIcon />
        <span className="text-[13px] font-semibold whitespace-nowrap text-strong">
          {item.rx}
        </span>
      </div>
    ),
  },
  {
    header: "Patient",
    cell: (item) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {item.patient}
      </span>
    ),
  },
  {
    header: "Doctor",
    cell: (item) => (
      <div className="min-w-0">
        <span className="block text-[13px] whitespace-nowrap text-strong">
          {item.doctor}
        </span>
        <span className="mt-0.5 block text-[11px] whitespace-nowrap text-faint">
          {item.hospital}
        </span>
      </div>
    ),
  },
  {
    header: "Meds",
    align: "center",
    cell: (item) => (
      <span className="text-[13px] text-body tabular-nums">{item.meds}</span>
    ),
  },
  {
    header: "Issue Date",
    cell: (item) => (
      <span className="text-[12.5px] whitespace-nowrap text-faint">
        {item.issueDate}
      </span>
    ),
  },
  {
    header: "Status",
    align: "center",
    cell: (item) => (
      <StatusBadge tone={statusTones[item.status]}>{item.status}</StatusBadge>
    ),
  },
  {
    header: "Dispensed",
    align: "center",
    cell: (item) => (
      <StatusBadge tone={item.dispensed ? "positive" : "warning"}>
        {item.dispensed ? "Yes" : "No"}
      </StatusBadge>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (item) => <RowMenu label={item.rx} />,
  },
];

const pageSize = 8;

export default function AllPrescriptionsPage() {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [addOpen, setAddOpen] = useState(false);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return prescriptions.filter((item) => {
      const matchesQuery =
        term.length === 0 ||
        item.rx.toLowerCase().includes(term) ||
        item.patient.toLowerCase().includes(term) ||
        item.doctor.toLowerCase().includes(term);

      const matchesStatus =
        status === "all" ||
        (status === "Dispensed"
          ? item.dispensed
          : status === "Pending"
            ? item.status === "Active" && !item.dispensed
            : item.status === status);

      return matchesQuery && matchesStatus;
    });
  }, [query, status]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, totalPages);
  const rows = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  );
  const from = filtered.length === 0 ? 0 : (currentPage - 1) * pageSize + 1;
  const to = Math.min(currentPage * pageSize, filtered.length);

  const activeCount = prescriptions.filter(
    (item) => item.status === "Active"
  ).length;
  const dispensedCount = prescriptions.filter((item) => item.dispensed).length;
  const pendingCount = prescriptions.filter(
    (item) => item.status === "Active" && !item.dispensed
  ).length;

  return (
    <div className="space-y-5">
      <PageHeader
        title="All Prescriptions"
        description={`Manage and track patient prescriptions (${prescriptions.length} prescriptions)`}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              Export
            </ActionButton>
            <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
              <Plus className="size-4" strokeWidth={2.2} />
              New Prescription
            </ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <SummaryCard label="Total" value={prescriptions.length} />
        <SummaryCard
          label="Active"
          value={activeCount}
          tone="positive"
          valueTone="positive"
        />
        <SummaryCard
          label="Dispensed"
          value={dispensedCount}
          tone="positive"
          valueTone="positive"
        />
        <SummaryCard
          label="Pending"
          value={pendingCount}
          tone="warning"
          valueTone="warning"
        />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search by RX #, patient, or doctor..."
          value={query}
          onChange={(value) => {
            setQuery(value);
            setPage(1);
          }}
        />
        <Select
          ariaLabel="Filter prescriptions by status"
          options={filterOptions}
          value={status}
          onChange={(value) => {
            setStatus(value);
            setPage(1);
          }}
          className="sm:w-[150px]"
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={rows}
        getRowKey={(item) => item.rx}
        minWidth="min-w-[1080px]"
        emptyMessage="No prescriptions match your search."
        footer={
          <Pagination
            summary={`Showing ${from} to ${to} of ${filtered.length}`}
            page={currentPage}
            totalPages={totalPages}
            onPageChange={setPage}
          />
        }
      />

      <AddPrescriptionModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
