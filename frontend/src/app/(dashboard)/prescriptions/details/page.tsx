import Link from "next/link";
import {
  ArrowLeft,
  CalendarDays,
  CheckCircle2,
  Clock,
  Download,
  Pill,
  Printer,
  Stethoscope,
  UserRound,
} from "lucide-react";
import { ActionButton } from "@/components/inventory/action-button";
import {
  StatusBadge,
  type StatusTone,
} from "@/components/inventory/status-badge";
import {
  DetailCard,
  InfoField,
  SummaryRow,
} from "@/components/prescriptions/detail-card";
import { formatCurrency } from "@/lib/format";

type MedicineStatus = "Dispensed" | "Pending";

type Medicine = {
  name: string;
  dosage: string;
  frequency: string;
  qty: number;
  price: number;
  status: MedicineStatus;
};

const medicines: Medicine[] = [
  {
    name: "Amoxicillin 500mg",
    dosage: "500mg",
    frequency: "3 times daily",
    qty: 21,
    price: 272.79,
    status: "Dispensed",
  },
  {
    name: "Omeprazole 20mg",
    dosage: "20mg",
    frequency: "Once daily (morning)",
    qty: 14,
    price: 259.0,
    status: "Dispensed",
  },
  {
    name: "Paracetamol 500mg",
    dosage: "500mg",
    frequency: "As needed",
    qty: 10,
    price: 59.9,
    status: "Pending",
  },
];

const statusTones: Record<MedicineStatus, StatusTone> = {
  Dispensed: "positive",
  Pending: "warning",
};

const totalMedicines = medicines.length;
const dispensedCount = medicines.filter(
  (item) => item.status === "Dispensed"
).length;
const pendingCount = medicines.filter((item) => item.status === "Pending").length;
const totalAmount = medicines.reduce((sum, item) => sum + item.price, 0);

function MedicineStatusBadge({ status }: { status: MedicineStatus }) {
  const Icon = status === "Dispensed" ? CheckCircle2 : Clock;
  return (
    <StatusBadge tone={statusTones[status]}>
      <Icon className="size-3" strokeWidth={2.2} />
      {status}
    </StatusBadge>
  );
}

export default function PrescriptionDetailsPage() {
  return (
    <div className="space-y-5">
      <header className="dash-in flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <Link
            href="/prescriptions"
            aria-label="Back to all prescriptions"
            className="grid size-9 shrink-0 place-items-center rounded-lg border border-line bg-panel text-subtle transition-colors hover:bg-surface-hover hover:text-foreground"
          >
            <ArrowLeft className="size-4" strokeWidth={2} />
          </Link>
          <div className="min-w-0">
            <h1 className="text-[22px] leading-tight font-semibold tracking-tight text-foreground">
              Prescription RX-2024-001
            </h1>
            <p className="mt-0.5 text-[13px] text-muted-foreground">
              Prescription details and dispensed medicines
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <ActionButton variant="outline">
            <Download className="size-4" strokeWidth={1.9} />
            Download
          </ActionButton>
          <ActionButton variant="secondary">
            <Printer className="size-4" strokeWidth={1.9} />
            Print
          </ActionButton>
          <ActionButton variant="primary">
            <Pill className="size-4" strokeWidth={2} />
            Dispense
          </ActionButton>
        </div>
      </header>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.9fr)_minmax(0,1fr)]">
        <div className="space-y-4">
          <DetailCard icon={UserRound} title="Patient Information">
            <dl className="grid grid-cols-1 gap-x-6 gap-y-4 sm:grid-cols-2">
              <InfoField label="Name" value="John Smith" />
              <InfoField label="Patient ID" value="CUS-001" />
              <InfoField label="Phone" value="+1-555-1001" />
              <InfoField label="Age / Gender" value="45 / Male" />
            </dl>
          </DetailCard>

          <DetailCard icon={Stethoscope} title="Doctor Information">
            <dl className="grid grid-cols-1 gap-x-6 gap-y-4 sm:grid-cols-2">
              <InfoField label="Doctor" value="Dr. Sarah Chen" />
              <InfoField label="Specialty" value="General Physician" />
              <InfoField
                label="Hospital"
                value="City General Hospital"
                className="sm:col-span-2"
              />
            </dl>
          </DetailCard>

          <DetailCard
            icon={Pill}
            title="Prescribed Medicines"
            contentClassName="p-0"
          >
            <div className="scrollbar-thin overflow-x-auto">
              <table className="w-full min-w-[660px] border-collapse">
                <thead>
                  <tr className="border-b border-line bg-surface-soft">
                    <th
                      scope="col"
                      className="px-5 py-3 text-left text-[10.5px] font-medium tracking-[0.09em] whitespace-nowrap text-faint uppercase"
                    >
                      Medicine
                    </th>
                    <th
                      scope="col"
                      className="px-5 py-3 text-left text-[10.5px] font-medium tracking-[0.09em] whitespace-nowrap text-faint uppercase"
                    >
                      Dosage
                    </th>
                    <th
                      scope="col"
                      className="px-5 py-3 text-left text-[10.5px] font-medium tracking-[0.09em] whitespace-nowrap text-faint uppercase"
                    >
                      Frequency
                    </th>
                    <th
                      scope="col"
                      className="px-5 py-3 text-center text-[10.5px] font-medium tracking-[0.09em] whitespace-nowrap text-faint uppercase"
                    >
                      Qty
                    </th>
                    <th
                      scope="col"
                      className="px-5 py-3 text-right text-[10.5px] font-medium tracking-[0.09em] whitespace-nowrap text-faint uppercase"
                    >
                      Price
                    </th>
                    <th
                      scope="col"
                      className="px-5 py-3 text-center text-[10.5px] font-medium tracking-[0.09em] whitespace-nowrap text-faint uppercase"
                    >
                      Status
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {medicines.map((medicine) => (
                    <tr
                      key={medicine.name}
                      className="border-b border-line-soft transition-colors last:border-b-0 hover:bg-surface-hover"
                    >
                      <td className="px-5 py-3.5 text-[13px] font-semibold whitespace-nowrap text-strong">
                        {medicine.name}
                      </td>
                      <td className="px-5 py-3.5 text-[13px] whitespace-nowrap text-body">
                        {medicine.dosage}
                      </td>
                      <td className="px-5 py-3.5 text-[13px] whitespace-nowrap text-body">
                        {medicine.frequency}
                      </td>
                      <td className="px-5 py-3.5 text-center text-[13px] text-body tabular-nums">
                        {medicine.qty}
                      </td>
                      <td className="px-5 py-3.5 text-right text-[13px] whitespace-nowrap text-strong tabular-nums">
                        {formatCurrency(medicine.price)}
                      </td>
                      <td className="px-5 py-3.5 text-center">
                        <MedicineStatusBadge status={medicine.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </DetailCard>
        </div>

        <div className="space-y-4">
          <DetailCard icon={CalendarDays} title="Dates">
            <dl className="space-y-3.5">
              <InfoField label="Issue Date" value="Dec 15, 2024" />
              <InfoField label="Valid Until" value="Jan 14, 2025" />
              <InfoField
                label="Status"
                value={<StatusBadge tone="positive">Active</StatusBadge>}
              />
            </dl>
          </DetailCard>

          <DetailCard title="Clinical Notes">
            <p className="text-[13px] leading-relaxed text-body">
              Take medicines after food. Avoid dairy products with antibiotics.
              Follow up in 2 weeks.
            </p>
          </DetailCard>

          <DetailCard title="Summary">
            <dl className="space-y-3">
              <SummaryRow label="Total Medicines" value={totalMedicines} />
              <SummaryRow
                label="Dispensed"
                value={dispensedCount}
                valueTone="positive"
              />
              <SummaryRow
                label="Pending"
                value={pendingCount}
                valueTone="warning"
              />
              <SummaryRow
                label="Total Amount"
                value={formatCurrency(totalAmount)}
                emphasis
              />
            </dl>
          </DetailCard>
        </div>
      </div>
    </div>
  );
}
