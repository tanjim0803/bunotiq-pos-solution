"use client";

import { useMemo, useState } from "react";
import { Download, Plus, Shield, UserCheck, UserX } from "lucide-react";
import { PageHeader } from "@/components/inventory/page-header";
import { ActionButton } from "@/components/inventory/action-button";
import { Toolbar, SearchField, Select } from "@/components/inventory/toolbar";
import {
  DataTable,
  type TableColumn,
} from "@/components/inventory/data-table";
import { StatusBadge, type StatusTone } from "@/components/inventory/status-badge";
import { RowMenu } from "@/components/inventory/row-menu";
import { StaffStat } from "@/components/staff/staff-stat";
import {
  StaffAvatar,
  type StaffAvatarTone,
} from "@/components/staff/staff-avatar";
import { AddMemberModal } from "@/components/staff/add-member-modal";

type StaffRole = "Pharmacist" | "Cashier" | "Manager" | "Inventory Clerk";

type StaffStatus = "active" | "inactive";

type StaffMember = {
  name: string;
  email: string;
  role: StaffRole;
  department: string;
  status: StaffStatus;
  joined: string;
  avatarTone: StaffAvatarTone;
};

const staff: StaffMember[] = [
  {
    name: "Sarah Wilson",
    email: "sarah@pharmaly.com",
    role: "Pharmacist",
    department: "Pharmacy",
    status: "active",
    joined: "Mar 15, 2022",
    avatarTone: "green",
  },
  {
    name: "Mike Johnson",
    email: "mike@pharmaly.com",
    role: "Cashier",
    department: "Sales",
    status: "active",
    joined: "Jan 10, 2023",
    avatarTone: "blue",
  },
  {
    name: "Emily Chen",
    email: "emily@pharmaly.com",
    role: "Pharmacist",
    department: "Pharmacy",
    status: "active",
    joined: "Jun 20, 2023",
    avatarTone: "cyan",
  },
  {
    name: "James Taylor",
    email: "james@pharmaly.com",
    role: "Manager",
    department: "Management",
    status: "active",
    joined: "Sep 1, 2021",
    avatarTone: "amber",
  },
  {
    name: "Amanda Clark",
    email: "amanda@pharmaly.com",
    role: "Cashier",
    department: "Sales",
    status: "active",
    joined: "Feb 14, 2024",
    avatarTone: "green",
  },
  {
    name: "David Kim",
    email: "david@pharmaly.com",
    role: "Inventory Clerk",
    department: "Inventory",
    status: "inactive",
    joined: "Aug 5, 2023",
    avatarTone: "violet",
  },
  {
    name: "Lisa Brown",
    email: "lisa@pharmaly.com",
    role: "Pharmacist",
    department: "Pharmacy",
    status: "active",
    joined: "Jan 8, 2024",
    avatarTone: "green",
  },
];

const roleTones: Record<StaffRole, StatusTone> = {
  Pharmacist: "positive",
  Cashier: "info",
  Manager: "brand",
  "Inventory Clerk": "warning",
};

const roleOptions = [
  { value: "all", label: "All Roles" },
  { value: "Pharmacist", label: "Pharmacist" },
  { value: "Cashier", label: "Cashier" },
  { value: "Manager", label: "Manager" },
  { value: "Inventory Clerk", label: "Inventory Clerk" },
];

const columns: TableColumn<StaffMember>[] = [
  {
    header: "Member",
    cell: (member) => (
      <div className="flex items-center gap-3">
        <StaffAvatar name={member.name} tone={member.avatarTone} />
        <span className="min-w-0">
          <span className="block text-[13px] leading-snug font-medium whitespace-nowrap text-strong">
            {member.name}
          </span>
          <span className="mt-0.5 block text-[11.5px] whitespace-nowrap text-faint">
            {member.email}
          </span>
        </span>
      </div>
    ),
  },
  {
    header: "Role",
    cell: (member) => (
      <StatusBadge tone={roleTones[member.role]}>{member.role}</StatusBadge>
    ),
  },
  {
    header: "Department",
    cell: (member) => (
      <span className="text-[13px] whitespace-nowrap text-body">
        {member.department}
      </span>
    ),
  },
  {
    header: "Status",
    cell: (member) => (
      <StatusBadge
        tone={member.status === "active" ? "positive" : "neutral"}
      >
        {member.status === "active" ? "Active" : "Inactive"}
      </StatusBadge>
    ),
  },
  {
    header: "Joined",
    cell: (member) => (
      <span className="text-[12.5px] whitespace-nowrap text-body">
        {member.joined}
      </span>
    ),
  },
  {
    header: "Actions",
    align: "right",
    cell: (member) => <RowMenu label={member.name} />,
  },
];

const roleCount = new Set(staff.map((member) => member.role)).size;
const activeCount = staff.filter((member) => member.status === "active").length;
const inactiveCount = staff.length - activeCount;

export default function StaffMembersPage() {
  const [query, setQuery] = useState("");
  const [role, setRole] = useState("all");
  const [addOpen, setAddOpen] = useState(false);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();

    return staff.filter((member) => {
      const matchesQuery =
        term.length === 0 ||
        member.name.toLowerCase().includes(term) ||
        member.email.toLowerCase().includes(term) ||
        member.role.toLowerCase().includes(term) ||
        member.department.toLowerCase().includes(term);

      const matchesRole = role === "all" || member.role === role;

      return matchesQuery && matchesRole;
    });
  }, [query, role]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Staff Members"
        description={`Manage your pharmacy staff (${staff.length} members)`}
        actions={
          <>
            <ActionButton variant="outline">
              <Download className="size-4" strokeWidth={1.9} />
              Export
            </ActionButton>
            <ActionButton variant="primary" onClick={() => setAddOpen(true)}>
              <Plus className="size-4" strokeWidth={2.2} />
              Add Member
            </ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <StaffStat label="Active" value={activeCount} icon={UserCheck} tone="positive" />
        <StaffStat label="Inactive" value={inactiveCount} icon={UserX} tone="negative" />
        <StaffStat label="Roles" value={roleCount} icon={Shield} tone="brand" />
      </div>

      <Toolbar className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchField
          className="flex-1"
          placeholder="Search staff members..."
          value={query}
          onChange={setQuery}
        />
        <Select
          ariaLabel="Filter staff by role"
          options={roleOptions}
          value={role}
          onChange={setRole}
          className="sm:w-[168px]"
        />
      </Toolbar>

      <DataTable
        columns={columns}
        rows={filtered}
        getRowKey={(member) => member.email}
        minWidth="min-w-[900px]"
        emptyMessage="No staff members match your search."
      />

      <AddMemberModal open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  );
}
