"use client";

import { useMemo, useState } from "react";
import {
  BookOpen,
  ChevronDown,
  CirclePlay,
  Mail,
  MessageSquare,
  Phone,
  Search,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { SectionCard } from "@/components/dashboard/section-card";
import { FilterChip } from "@/components/ui/filter-chip";
import { cn } from "@/lib/utils";

type FaqCategory = "getting-started" | "inventory" | "financial";

type Faq = {
  id: string;
  category: FaqCategory;
  question: string;
  answer: string;
};

const categories: { id: FaqCategory; label: string }[] = [
  { id: "getting-started", label: "Getting Started" },
  { id: "inventory", label: "Inventory Management" },
  { id: "financial", label: "Financial" },
];

const faqs: Faq[] = [
  {
    id: "add-medicine",
    category: "getting-started",
    question: "How do I add a new medicine to inventory?",
    answer:
      "Open Inventory > Medicines and select Add medicine. Enter the medicine name, generic name, category, brand, unit and reorder level, then save. You can add batch numbers and expiry dates from the Batches page.",
  },
  {
    id: "process-sale",
    category: "getting-started",
    question: "How do I process a sale at the POS?",
    answer:
      "Go to Sales > Point of Sale, search for a medicine and add it to the cart. Select a customer, apply any discount, choose the payment method and complete the sale. BunotiQ generates the invoice automatically.",
  },
  {
    id: "create-po",
    category: "getting-started",
    question: "How do I create a purchase order?",
    answer:
      "Navigate to Purchases > Purchase Orders and choose New purchase order. Pick a supplier, add the medicines and quantities you need, review the totals and save or send the order to the supplier.",
  },
  {
    id: "add-customer",
    category: "getting-started",
    question: "How do I add a new customer?",
    answer:
      "Open Customers and select Add customer. Add the customer's name, phone number, email and group, then save to make them available at checkout and in customer reports.",
  },
  {
    id: "stock-adjustment",
    category: "inventory",
    question: "How do I record a stock adjustment?",
    answer:
      "Go to Inventory > Stock Adjustments and select New adjustment. Choose the medicine and batch, enter the quantity change, select a reason and add a note before saving. The adjustment is recorded in the stock history.",
  },
  {
    id: "transfer-stock",
    category: "inventory",
    question: "How do I transfer stock between branches?",
    answer:
      "Open Inventory > Stock Transfers and create a new transfer. Select the source and destination branches, add the medicines and quantities, then confirm the transfer. Stock levels update when the transfer is completed.",
  },
  {
    id: "generate-barcode",
    category: "inventory",
    question: "How do I generate barcodes for medicines?",
    answer:
      "Go to Inventory > Barcode Management, select the medicines you want to label and choose the barcode format. Preview the labels, set the print quantity and send them to your label printer.",
  },
  {
    id: "low-stock-alerts",
    category: "inventory",
    question: "How do I set low-stock and expiry alerts?",
    answer:
      "Set a reorder level for each medicine under Inventory > Medicines. BunotiQ uses that threshold to raise low-stock alerts and also notifies you before batches reach their expiry date.",
  },
  {
    id: "record-expense",
    category: "financial",
    question: "How do I record an expense?",
    answer:
      "Navigate to Finance > Expenses and select Add expense. Choose a category, enter the amount, date and payment method, attach a receipt if needed and save the entry to your books.",
  },
  {
    id: "close-register",
    category: "financial",
    question: "How do I close the cash register?",
    answer:
      "Open Finance > Cash Register and select Close Register. Count the cash in the drawer, enter the counted amount and confirm. BunotiQ compares it with the expected total and records any variance.",
  },
  {
    id: "profit-loss",
    category: "financial",
    question: "How do I view profit and loss reports?",
    answer:
      "Go to Reports > Profit & Loss, choose the date range and compare sales, purchases, expenses and returns. Export the report as CSV or print it for your records.",
  },
  {
    id: "record-payment",
    category: "financial",
    question: "How do I record a customer payment?",
    answer:
      "Open Finance > Payments and select Record Payment. Choose the customer, enter the amount and payment method, allocate it to an outstanding invoice and save to update their balance.",
  },
];

const quickLinks: {
  title: string;
  description: string;
  icon: LucideIcon;
  href: string;
  tile: string;
}[] = [
  {
    title: "Documentation",
    description: "Detailed user guides",
    icon: BookOpen,
    href: "#faqs",
    tile: "bg-brand/12 text-brand-strong ring-brand/15",
  },
  {
    title: "Video Tutorials",
    description: "Step-by-step walkthroughs",
    icon: CirclePlay,
    href: "#faqs",
    tile: "bg-positive/12 text-positive ring-positive/15",
  },
  {
    title: "Live Chat",
    description: "Chat with support team",
    icon: MessageSquare,
    href: "#contact",
    tile: "bg-info/12 text-info ring-info/15",
  },
  {
    title: "Call Us",
    description: "+1-555-SUPPORT",
    icon: Phone,
    href: "tel:+15557867678",
    tile: "bg-warning/12 text-warning ring-warning/15",
  },
];

export default function SupportPage() {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<"all" | FaqCategory>("all");
  const [openId, setOpenId] = useState<string | null>(null);

  const groups = useMemo(() => {
    const term = query.trim().toLowerCase();

    return categories
      .map((group) => ({
        ...group,
        items: faqs.filter((faq) => {
          const matchesCategory =
            category === "all" || faq.category === category;
          const matchesQuery =
            term.length === 0 ||
            faq.question.toLowerCase().includes(term) ||
            faq.answer.toLowerCase().includes(term);

          return faq.category === group.id && matchesCategory && matchesQuery;
        }),
      }))
      .filter((group) => group.items.length > 0);
  }, [category, query]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Help and support"
        description="Answers for the counter, plus a direct line to the BunotiQ team."
        actions={
          <a
            href="mailto:support@bunotiq.com"
            className="inline-flex h-10 items-center justify-center gap-2 rounded-md border border-line bg-panel px-4 text-[13px] font-semibold whitespace-nowrap text-body transition-colors hover:border-line-strong hover:bg-surface-hover hover:text-foreground"
          >
            <Mail className="size-4" strokeWidth={1.9} />
            Email support
          </a>
        }
      />

      <SectionCard className="p-2.5">
        <label className="relative block">
          <span className="sr-only">Search help articles and FAQs</span>
          <Search
            className="pointer-events-none absolute top-1/2 left-4 size-4 -translate-y-1/2 text-faint"
            strokeWidth={1.9}
          />
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search help articles and FAQs..."
            className="h-11 w-full rounded-md border border-transparent bg-surface-input pr-4 pl-11 text-[13px] text-foreground transition-colors placeholder:text-faint focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none"
          />
        </label>
      </SectionCard>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {quickLinks.map((link) => {
          const Icon = link.icon;
          return (
            <a
              key={link.title}
              href={link.href}
              className="group flex flex-col items-start gap-3 rounded-lg border border-line bg-panel p-4 transition-colors outline-none hover:border-brand/40 hover:bg-panel-raised focus-visible:ring-2 focus-visible:ring-brand/40"
            >
              <span
                className={cn(
                  "grid size-11 place-items-center rounded-md ring-1 ring-inset transition-transform duration-200",
                  link.tile
                )}
              >
                <Icon className="size-[19px]" strokeWidth={1.9} />
              </span>
              <span>
                <span className="block text-[13.5px] font-semibold text-strong">
                  {link.title}
                </span>
                <span className="mt-0.5 block text-[11.5px] text-muted-foreground">
                  {link.description}
                </span>
              </span>
            </a>
          );
        })}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <FilterChip
          active={category === "all"}
          onClick={() => setCategory("all")}
        >
          All
        </FilterChip>
        {categories.map((item) => (
          <FilterChip
            key={item.id}
            active={category === item.id}
            onClick={() => setCategory(item.id)}
          >
            {item.label}
          </FilterChip>
        ))}
      </div>

      <div id="faqs" className="scroll-mt-24 space-y-4">
        {groups.length === 0 ? (
          <SectionCard className="flex flex-col items-center px-6 py-16 text-center">
            <span className="grid size-12 place-items-center rounded-lg bg-surface-hover text-faint ring-1 ring-line ring-inset">
              <Search className="size-6" strokeWidth={1.7} />
            </span>
            <p className="mt-4 text-[14px] font-medium text-strong">
              No matching articles
            </p>
            <p className="mt-1 max-w-xs text-[12.5px] text-muted-foreground">
              Try a different search term or browse another category.
            </p>
          </SectionCard>
        ) : (
          groups.map((group) => (
            <SectionCard key={group.id} className="overflow-hidden">
              <h2 className="border-b border-line px-5 py-4 text-[14px] font-semibold tracking-tight text-strong">
                {group.label}
              </h2>
              <div>
                {group.items.map((faq) => {
                  const open = openId === faq.id;
                  return (
                    <div key={faq.id} className="border-t border-line first:border-t-0">
                      <button
                        type="button"
                        onClick={() =>
                          setOpenId((current) =>
                            current === faq.id ? null : faq.id
                          )
                        }
                        aria-expanded={open}
                        className="flex w-full items-center gap-4 px-5 py-4 text-left transition-colors outline-none hover:bg-surface-hover focus-visible:bg-surface-hover"
                      >
                        <span className="flex-1 text-[13px] font-medium text-strong">
                          {faq.question}
                        </span>
                        <ChevronDown
                          className={cn(
                            "size-4 shrink-0 text-faint transition-transform duration-200",
                            open && "rotate-180 text-brand-strong"
                          )}
                          strokeWidth={2}
                        />
                      </button>
                      <div
                        className={cn(
                          "grid transition-colors duration-200 ease-out",
                          open
                            ? "grid-rows-[1fr] opacity-100"
                            : "grid-rows-[0fr] opacity-0"
                        )}
                      >
                        <div className="overflow-hidden">
                          <p className="px-5 pb-4 text-[12.5px] leading-relaxed text-muted-foreground">
                            {faq.answer}
                          </p>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </SectionCard>
          ))
        )}
      </div>

      <div id="contact" className="scroll-mt-24">
        <SectionCard className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center">
          <span className="grid size-11 shrink-0 place-items-center rounded-md bg-surface-hover text-subtle ring-1 ring-line ring-inset">
            <Mail className="size-5" strokeWidth={1.8} />
          </span>
          <div className="min-w-0 flex-1">
            <h2 className="text-[15px] font-semibold tracking-tight text-strong">
              Still need help?
            </h2>
            <p className="mt-1 text-[12.5px] text-muted-foreground">
              Our support team is available Monday–Friday, 9AM–6PM EST.
            </p>
          </div>
          <a
            href="mailto:support@bunotiq.com"
            className="inline-flex h-10 shrink-0 items-center justify-center gap-2 rounded-md bg-primary px-4 text-[13px] font-semibold text-primary-foreground transition-colors hover:bg-primary/90"
          >
            <MessageSquare className="size-4" strokeWidth={1.9} />
            Email support
          </a>
        </SectionCard>
      </div>
    </div>
  );
}
