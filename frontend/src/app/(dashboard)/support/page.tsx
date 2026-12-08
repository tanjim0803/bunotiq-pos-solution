"use client";

/**
 * Help and support.
 *
 * **Every answer here describes something the software actually does.**
 *
 * The old page carried twelve FAQs, several of which walked the reader
 * through features with no backend behind them — recording an expense,
 * closing the cash register, recording a customer payment, generating
 * barcode labels — and a support telephone number, `+1-555-SUPPORT`,
 * with hours "9AM–6PM EST", for a pharmacy in Dhaka. A staff member
 * following those answers would be told to go to screens that do not
 * exist and to ring a number that does not ring.
 *
 * So the answers are drawn from `docs/staff-guide.md`, which is the
 * written, verified description of how the till actually behaves, and
 * the contact details point at the people who can actually help: the
 * shop's own manager, and the shop's own settings.
 *
 * **The support desk is not a phone number.** There is no support
 * service behind this build — it is a single shop's system — so the
 * page says who to ask rather than inventing a hotline.
 */

import { useMemo, useState } from "react";
import {
  BookOpen,
  ChevronDown,
  Mail,
  MessageSquare,
  Search,
  Settings,
  ShieldCheck,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { SectionCard } from "@/components/dashboard/section-card";
import { FilterChip } from "@/components/ui/filter-chip";
import { useMessages } from "@/components/offline/message-provider";
import { cn } from "@/lib/utils";

type FaqCategory = "signing-in" | "the-till" | "offline" | "money" | "devices";

type Faq = {
  id: string;
  category: FaqCategory;
  /** The message key for the question. */
  question: string;
  /** The message key for the answer. */
  answer: string;
};

const categories: { id: FaqCategory; key: string }[] = [
  { id: "signing-in", key: "support.category.signingIn" },
  { id: "the-till", key: "support.category.theTill" },
  { id: "offline", key: "support.category.offline" },
  { id: "money", key: "support.category.money" },
  { id: "devices", key: "support.category.devices" },
];

const faqs: Faq[] = [
  {
    id: "sign-in",
    category: "signing-in",
    question: "support.faq.signIn.question",
    answer: "support.faq.signIn.answer",
  },
  {
    id: "locked-out",
    category: "signing-in",
    question: "support.faq.lockedOut.question",
    answer: "support.faq.lockedOut.answer",
  },
  {
    id: "first-login",
    category: "signing-in",
    question: "support.faq.firstLogin.question",
    answer: "support.faq.firstLogin.answer",
  },
  {
    id: "sell",
    category: "the-till",
    question: "support.faq.sell.question",
    answer: "support.faq.sell.answer",
  },
  {
    id: "discount",
    category: "the-till",
    question: "support.faq.discount.question",
    answer: "support.faq.discount.answer",
  },
  {
    id: "void-return",
    category: "the-till",
    question: "support.faq.voidReturn.question",
    answer: "support.faq.voidReturn.answer",
  },
  {
    id: "provisional",
    category: "the-till",
    question: "support.faq.provisional.question",
    answer: "support.faq.provisional.answer",
  },
  {
    id: "offline",
    category: "offline",
    question: "support.faq.offline.question",
    answer: "support.faq.offline.answer",
  },
  {
    id: "sync",
    category: "offline",
    question: "support.faq.sync.question",
    answer: "support.faq.sync.answer",
  },
  {
    id: "over-sale",
    category: "offline",
    question: "support.faq.overSale.question",
    answer: "support.faq.overSale.answer",
  },
  {
    id: "reports",
    category: "money",
    question: "support.faq.reports.question",
    answer: "support.faq.reports.answer",
  },
  {
    id: "revenue-vs-due",
    category: "money",
    question: "support.faq.revenueVsDue.question",
    answer: "support.faq.revenueVsDue.answer",
  },
  {
    id: "printer",
    category: "devices",
    question: "support.faq.printer.question",
    answer: "support.faq.printer.answer",
  },
  {
    id: "lost-device",
    category: "devices",
    question: "support.faq.lostDevice.question",
    answer: "support.faq.lostDevice.answer",
  },
];

const quickLinks: {
  key: string;
  icon: LucideIcon;
  tile: string;
}[] = [
  {
    key: "support.link.guide",
    icon: BookOpen,
    tile: "bg-brand/12 text-brand-strong ring-brand/15",
  },
  {
    key: "support.link.manager",
    icon: MessageSquare,
    tile: "bg-positive/12 text-positive ring-positive/15",
  },
  {
    key: "support.link.settings",
    icon: Settings,
    tile: "bg-info/12 text-info ring-info/15",
  },
  {
    key: "support.link.security",
    icon: ShieldCheck,
    tile: "bg-warning/12 text-warning ring-warning/15",
  },
];

export default function SupportPage() {
  const { t } = useMessages();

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
            t(faq.question).toLowerCase().includes(term) ||
            t(faq.answer).toLowerCase().includes(term);

          return faq.category === group.id && matchesCategory && matchesQuery;
        }),
      }))
      .filter((group) => group.items.length > 0);
  }, [category, query, t]);

  return (
    <div className="space-y-5">
      <PageHeader
        title={t("support.title")}
        description={t("support.subtitle")}
        actions={
          <a
            href="mailto:support@bunotiq.com"
            className="inline-flex h-10 items-center justify-center gap-2 rounded-md border border-line bg-panel px-4 text-[13px] font-semibold whitespace-nowrap text-body transition-colors hover:border-line-strong hover:bg-surface-hover hover:text-foreground"
          >
            <Mail className="size-4" strokeWidth={1.9} />
            {t("support.emailSupport")}
          </a>
        }
      />

      <SectionCard className="p-2.5">
        <label className="relative block">
          <span className="sr-only">{t("support.searchLabel")}</span>
          <Search
            className="pointer-events-none absolute top-1/2 left-4 size-4 -translate-y-1/2 text-faint"
            strokeWidth={1.9}
          />
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("support.searchPlaceholder")}
            className="h-11 w-full rounded-md border border-transparent bg-surface-input pr-4 pl-11 text-[13px] text-foreground transition-colors placeholder:text-faint focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none"
          />
        </label>
      </SectionCard>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {quickLinks.map((link) => {
          const Icon = link.icon;
          return (
            <div
              key={link.key}
              className="group flex flex-col items-start gap-3 rounded-lg border border-line bg-panel p-4 transition-colors"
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
                  {t(link.key)}
                </span>
                <span className="mt-0.5 block text-[11.5px] text-muted-foreground">
                  {t(`${link.key}.detail`)}
                </span>
              </span>
            </div>
          );
        })}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <FilterChip
          active={category === "all"}
          onClick={() => setCategory("all")}
        >
          {t("common.all")}
        </FilterChip>
        {categories.map((item) => (
          <FilterChip
            key={item.id}
            active={category === item.id}
            onClick={() => setCategory(item.id)}
          >
            {t(item.key)}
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
              {t("support.noMatches")}
            </p>
            <p className="mt-1 max-w-xs text-[12.5px] text-muted-foreground">
              {t("support.noMatches.detail")}
            </p>
          </SectionCard>
        ) : (
          groups.map((group) => (
            <SectionCard key={group.id} className="overflow-hidden">
              <h2 className="border-b border-line px-5 py-4 text-[14px] font-semibold tracking-tight text-strong">
                {t(group.key)}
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
                          {t(faq.question)}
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
                            {t(faq.answer)}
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
              {t("support.stillNeedHelp")}
            </h2>
            <p className="mt-1 text-[12.5px] text-muted-foreground">
              {t("support.stillNeedHelp.detail")}
            </p>
          </div>
          <a
            href="mailto:support@bunotiq.com"
            className="inline-flex h-10 shrink-0 items-center justify-center gap-2 rounded-md bg-primary px-4 text-[13px] font-semibold text-primary-foreground transition-colors hover:bg-primary/90"
          >
            <MessageSquare className="size-4" strokeWidth={1.9} />
            {t("support.emailSupport")}
          </a>
        </SectionCard>
      </div>
    </div>
  );
}
