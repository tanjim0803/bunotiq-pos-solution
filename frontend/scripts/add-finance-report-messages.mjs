/**
 * The Phase 7 message namespaces — `finance.*` and `reports.*`.
 *
 * Both bundles are written from **one** table, so their key sets cannot
 * drift: a key that exists in `en.json` and not in `bn.json` shows a raw
 * key to the staff member, and the catalogue check would (correctly)
 * fail the build.
 *
 * Run it with `node scripts/add-finance-report-messages.mjs`. It is
 * **idempotent** — running it twice writes the same result.
 */

import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const i18nDirectory = join(here, "..", "src", "lib", "i18n");

/**
 * The namespaces, as `[key, english, bangla]` triples.
 *
 * The two languages are side by side on purpose: a translation that
 * needs a different key set is a translation that was never going to
 * work, and the mismatch is much easier to spot here than in two
 * separate JSON files.
 */
const MESSAGES = [
  // --- finance: cash register ------------------------------------------------
  ["finance.cashRegister.title", "Cash Register", "নগদ রেজিস্টার"],
  [
    "finance.cashRegister.subtitle",
    "Opening floats, cash movement and the day's close.",
    "প্রারম्भিক ফ্লোট, নগদের চলাচল এবং দিনের সমাপ্তি।",
  ],
  [
    "finance.cashRegister.openingBalance",
    "Opening Balance",
    "প্রারম्भিক ব্যালেন্স",
  ],
  ["finance.cashRegister.currentBalance", "Current Balance", "বর্তমান ব্যালেন্স"],
  ["finance.cashRegister.openedBy", "Opened By", "খোলা করেছেন"],
  ["finance.cashRegister.closedBy", "Closed By", "বন্ধ করেছেন"],
  ["finance.cashRegister.open", "Open", "খোলা"],
  ["finance.cashRegister.closed", "Closed", "বন্ধ"],
  ["finance.cashRegister.reviewed", "Reviewed", "পর্যালোচিত"],
  ["finance.cashRegister.closeRegister", "Close Register", "রেজিস্টার বন্ধ করুন"],
  ["finance.cashRegister.openRegister", "Open Register", "রেজিস্টার খুলুন"],
  [
    "finance.cashRegister.expectedCash",
    "Expected Cash",
    "প্রত্যাশিত নগদ",
  ],
  [
    "finance.cashRegister.countedCash",
    "Counted Cash",
    "গোনা নগদ",
  ],
  ["finance.cashRegister.variance", "Variance", "গরমিল"],
  [
    "finance.cashRegister.varianceShort",
    "Short",
    "কম",
  ],
  [
    "finance.cashRegister.varianceSurplus",
    "Surplus",
    "বেশি",
  ],
  ["finance.cashRegister.varianceNote", "Variance Note", "গরমিলের নোট"],
  [
    "finance.cashRegister.review",
    "Mark as Reviewed",
    "পর্যালোচিত হিসেবে চিহ্নিত করুন",
  ],
  [
    "finance.cashRegister.closeTitle",
    "Close the register",
    "রেজিস্টার বন্ধ করুন",
  ],
  [
    "finance.cashRegister.closeHelp",
    "Enter the cash you counted. The server works out what the drawer should hold and reports the variance.",
    "আপনি যে নগদ গুনেছেন তা লিখুন। সার্ভার নিজে হিসাব করে দেয় ড্রয়ারে কত থাকার কথা ছিল এবং গরমিল জানায়।",
  ],
  [
    "finance.cashRegister.openTitle",
    "Open the register",
    "রেজিস্টার খুলুন",
  ],
  [
    "finance.cashRegister.openingFloat",
    "Opening Float",
    "প্রারম्भিক ফ্লোট",
  ],
  [
    "finance.cashRegister.selectRegister",
    "Select a register",
    "একটি রেজিস্টার নির্বাচন করুন",
  ],
  [
    "finance.cashRegister.empty",
    "No cash movements match your search.",
    "আপনার খোঁজার সাথে মিলে এমন কোনো নগদ চলাচল নেই।",
  ],
  [
    "finance.cashRegister.noSession",
    "No register session is open.",
    "কোনো রেজিস্টার সেশন খোলা নেই।",
  ],

  // --- finance: cash movements ----------------------------------------------
  ["finance.movements.title", "Cash Movements", "নগদ চলাচল"],
  ["finance.movements.type", "Type", "ধরন"],
  ["finance.movements.direction", "Direction", "দিক"],
  ["finance.movements.balanceAfter", "Balance", "ব্যালেন্স"],
  ["finance.movements.in", "In", "ভর্তি"],
  ["finance.movements.out", "Out", "বের"],
  ["finance.movements.type.sale", "Sale", "বিক্রয়"],
  ["finance.movements.type.sale_refund", "Sale Refund", "বিক্রয় ফেরত"],
  ["finance.movements.type.expense", "Expense", "ব্যয়"],
  ["finance.movements.type.withdrawal", "Withdrawal", "উত্তোলন"],
  ["finance.movements.type.deposit", "Deposit", "জমা"],
  ["finance.movements.type.opening_float", "Opening Float", "প্রারম्भিক ফ্লোট"],
  ["finance.movements.type.closing_adjustment", "Closing Adjustment", "সমাপ্তি সমন্বয়"],

  // --- finance: expenses -----------------------------------------------------
  ["finance.expenses.title", "Expenses", "ব্যয়"],
  [
    "finance.expenses.subtitle",
    "Track and manage business expenses",
    "ব্যবসার ব্যয়গুলো ট্র্যাক ও পরিচালনা করুন",
  ],
  ["finance.expenses.empty", "No expenses match your search.", "আপনার খোঁজার সাথে মিলে এমন কোনো ব্যয় নেই।"],
  [
    "finance.expenses.searchPlaceholder",
    "Search expenses...",
    "ব্যয় খুঁজুন...",
  ],
  ["finance.expenses.add", "Add expense", "ব্যয় যোগ করুন"],
  ["finance.expenses.total", "Total Expenses", "মোট ব্যয়"],
  ["finance.expenses.thisMonth", "This Month", "এই মাস"],
  ["finance.expenses.categories", "Categories", "ক্যাটাগরি"],
  ["finance.expenses.number", "Expense #", "ব্যয় নং"],
  ["finance.expenses.category", "Category", "ক্যাটাগরি"],
  ["finance.expenses.description", "Description", "বিবরণ"],
  ["finance.expenses.amount", "Amount", "পরিমাণ"],
  ["finance.expenses.vendor", "Vendor", "বিক্রেতা"],
  ["finance.expenses.receiptNumber", "Receipt Number", "রসিদ নম্বর"],
  ["finance.expenses.cancelled", "Cancelled", "বাতিল"],
  ["finance.expenses.cancel", "Cancel expense", "ব্যয় বাতিল করুন"],
  ["finance.expenses.cancelReason", "Reason for cancellation", "বাতিলের কারণ"],
  [
    "finance.expenses.amountLocked",
    "The amount of a posted expense cannot be changed. Cancel it and record a new one.",
    "পোস্ট করা ব্যয়ের পরিমাণ পরিবর্তন করা যায় না। এটি বাতিল করে নতুন একটি লিখুন।",
  ],
  ["finance.expenses.category.rent", "Rent", "ভাড়া"],
  ["finance.expenses.category.utilities", "Utilities", "ইউটিলিটি"],
  ["finance.expenses.category.salary", "Salary", "বেতন"],
  ["finance.expenses.category.transport", "Transport", "পরিবহন"],
  ["finance.expenses.category.maintenance", "Maintenance", "রক্ষণাবেক্ষণ"],
  ["finance.expenses.category.supplies", "Supplies", "সরবরাহ"],
  ["finance.expenses.category.other", "Other", "অন্যান্য"],

  // --- finance: income -------------------------------------------------------
  ["finance.income.title", "Income", "আয়"],
  [
    "finance.income.subtitle",
    "Track all revenue and income sources",
    "সব আয় ও আয়ের উৎস ট্র্যাক করুন",
  ],
  ["finance.income.empty", "No income records match your search.", "আপনার খোঁজার সাথে মিলে এমন কোনো আয়ের রেকর্ড নেই।"],
  [
    "finance.income.searchPlaceholder",
    "Search income...",
    "আয় খুঁজুন...",
  ],
  ["finance.income.total", "Total Income", "মোট আয়"],
  ["finance.income.number", "Income #", "আয় নং"],
  ["finance.income.source", "Source", "উৎস"],
  ["finance.income.source.sales", "Sales", "বিক্রয়"],
  ["finance.income.source.services", "Services", "পরিষেবা"],
  ["finance.income.source.refunds", "Refunds", "ফেরত"],
  ["finance.income.source.other", "Other", "অন্যান্য"],

  // --- finance: payments -----------------------------------------------------
  ["finance.payments.title", "Payments", "পরিশোধ"],
  [
    "finance.payments.subtitle",
    "Receipts recorded against customer balances.",
    "গ্রাহক ব্যালেন্সের বিপরীতে ধার নেওয়া রসিদ।",
  ],
  ["finance.payments.empty", "No payments match your search.", "আপনার খোঁজার সাথে মিলে এমন কোনো পরিশোধ নেই।"],
  [
    "finance.payments.searchPlaceholder",
    "Search payments...",
    "পরিশোধ খুঁজুন...",
  ],
  ["finance.payments.record", "Record Payment", "পরিশোধ নথিভুক্ত করুন"],
  ["finance.payments.total", "Total Payments", "মোট পরিশোধ"],
  ["finance.payments.number", "Payment #", "পরিশোধ নং"],
  ["finance.payments.customer", "Customer", "গ্রাহক"],
  ["finance.payments.invoice", "Invoice", "ইনভয়েস"],
  ["finance.payments.amount", "Amount", "পরিমাণ"],
  ["finance.payments.status.completed", "Completed", "সম্পন্ন"],
  ["finance.payments.status.pending", "Pending", "অপেক্ষমাণ"],
  ["finance.payments.status.partial", "Partial", "আংশিক"],

  // --- finance: the ledger ----------------------------------------------------
  ["finance.transactions.title", "Financial Transactions", "আর্থিক লেনদেন"],
  [
    "finance.transactions.subtitle",
    "Complete view of all financial transactions",
    "সব আর্থিক লেনদেনের সম্পূর্ণ দৃশ্য",
  ],
  ["finance.transactions.empty", "No transactions match your search.", "আপনার খোঁজার সাথে মিলে এমন কোনো লেনদেন নেই।"],
  [
    "finance.transactions.searchPlaceholder",
    "Search transactions...",
    "লেনদেন খুঁজুন...",
  ],
  ["finance.transactions.totalIncome", "Total Income", "মোট আয়"],
  ["finance.transactions.totalExpenses", "Total Expenses", "মোট ব্যয়"],
  ["finance.transactions.netBalance", "Net Balance", "নিট ব্যালেন্স"],
  ["finance.transactions.allTypes", "All Types", "সব ধরন"],
  ["finance.transactions.income", "Income", "আয়"],
  ["finance.transactions.expense", "Expense", "ব্যয়"],
  ["finance.transactions.source.sale", "Sale", "বিক্রয়"],
  ["finance.transactions.source.expense", "Expense", "ব্যয়"],
  ["finance.transactions.source.income", "Income", "আয়"],
  ["finance.transactions.source.purchase", "Purchase", "ক্রয়"],
  ["finance.transactions.source.customer", "Customer", "গ্রাহক"],
  ["finance.transactions.source.manual", "Manual", "ম্যানুয়াল"],

  // --- reports: shared --------------------------------------------------------
  ["reports.filters.from", "From", "শুরু"],
  ["reports.filters.to", "To", "শেষ"],
  ["reports.filters.apply", "Apply", "প্রয়োগ করুন"],
  ["reports.export", "Export report", "রিপোর্ট এক্সপোর্ট করুন"],
  ["reports.generatedAt", "Generated at", "তৈরি হয়েছে"],
  ["reports.window", "Window", "সময়সীমা"],
  ["reports.noData", "This report has no figures for the selected window.", "নির্বাচিত সময়সীমার জন্য এই রিপোর্টে কোনো তথ্য নেই।"],

  // --- reports: sales --------------------------------------------------------
  ["reports.sales.title", "Sales Reports", "বিক্রয় রিপোর্ট"],
  [
    "reports.sales.subtitle",
    "Analyze your pharmacy sales performance",
    "আপনার ফার্মেসির বিক্রয় কর্মক্ষমতা বিশ্লেষণ করুন",
  ],
  ["reports.sales.grossSales", "Gross Sales", "মোট বিক্রয়"],
  ["reports.sales.returnsTotal", "Returns", "ফেরত"],
  ["reports.sales.netSales", "Net Sales", "নিট বিক্রয়"],
  ["reports.sales.totalOrders", "Total Orders", "মোট অর্ডার"],
  ["reports.sales.averageOrder", "Avg. Order", "গড় অর্ডার"],
  ["reports.sales.saleCount", "Sales", "বিক্রয়"],
  ["reports.sales.byCashier", "Sales by Cashier", "ক্যাশিয়ারভিত্তিক বিক্রয়"],
  ["reports.sales.topMedicines", "Top Selling Medicines", "সর্বাধিক বিক্রীত ঔষধ"],
  ["reports.sales.daily", "Daily Sales", "দৈনিক বিক্রয়"],
  ["reports.sales.trend", "Monthly Sales Trend", "মাসিক বিক্রয়ের ধারা"],
  ["reports.sales.cashier", "Cashier", "ক্যাশিয়ার"],
  ["reports.sales.units", "Units", "ইউনিট"],
  ["reports.sales.revenue", "Revenue", "আয়"],

  // --- reports: purchases -----------------------------------------------------
  ["reports.purchases.title", "Purchase Reports", "ক্রয় রিপোর্ট"],
  [
    "reports.purchases.subtitle",
    "Analyze your purchase patterns and supplier performance",
    "আপনার ক্রয়ের ধরন ও সরবরাহকারীর কর্মক্ষমতা বিশ্লেষণ করুন",
  ],
  ["reports.purchases.orderedTotal", "Ordered", "অর্ডারকৃত"],
  ["reports.purchases.receivedTotal", "Received", "প্রাপ্ত"],
  ["reports.purchases.paidTotal", "Paid", "পরিশোধিত"],
  ["reports.purchases.outstandingTotal", "Outstanding", "বকেয়া"],
  ["reports.purchases.purchaseCount", "Purchases", "ক্রয়"],
  ["reports.purchases.receivedQuantity", "Received Quantity", "প্রাপ্ত পরিমাণ"],
  ["reports.purchases.topSuppliers", "Top Suppliers", "শীর্ষ সরবরাহকারী"],
  ["reports.purchases.byCategory", "Purchases by Category", "ক্যাটাগরিভিত্তিক ক্রয়"],
  ["reports.purchases.trend", "Monthly Purchase Trend", "মাসিক ক্রয়ের ধারা"],
  ["reports.purchases.orders", "Orders", "অর্ডার"],
  ["reports.purchases.supplier", "Supplier", "সরবরাহকারী"],
  ["reports.purchases.amount", "Amount", "পরিমাণ"],

  // --- reports: inventory -----------------------------------------------------
  ["reports.inventory.title", "Inventory Reports", "স্টক রিপোর্ট"],
  [
    "reports.inventory.subtitle",
    "Monitor stock levels and inventory value",
    "স্টকের পরিমাণ ও স্টক মূল্য নজরে রাখুন",
  ],
  ["reports.inventory.quantityOnHand", "On Hand", "হাতে"],
  ["reports.inventory.quantityReserved", "Reserved", "সংরক্ষিত"],
  ["reports.inventory.quantityAvailable", "Available", "উপলব্ধ"],
  ["reports.inventory.totalValue", "Inventory Value", "স্টক মূল্য"],
  ["reports.inventory.batchCount", "Batches", "ব্যাচ"],
  ["reports.inventory.medicineCount", "Medicines", "ঔষধ"],
  ["reports.inventory.lowStock", "Low Stock", "কম স্টক"],
  ["reports.inventory.outOfStock", "Out of Stock", "স্টক নেই"],
  ["reports.inventory.lowStockList", "Low Stock Alert", "কম স্টকের সতর্কতা"],
  ["reports.inventory.byCategory", "Stock by Category", "ক্যাটাগরিভিত্তিক স্টক"],
  ["reports.inventory.unitCost", "Unit Cost", "একক ব্যয়"],
  ["reports.inventory.value", "Value", "মূল্য"],

  // --- reports: expiry --------------------------------------------------------
  ["reports.expiry.title", "Expiry Reports", "মেয়াদোত্তীর্ণ রিপোর্ট"],
  [
    "reports.expiry.subtitle",
    "Monitor medicine expiry dates and minimize losses",
    "ঔষধের মেয়াদোত্তীর্ণ তারিখ নজরে রাখুন এবং ক্ষতি কমান",
  ],
  ["reports.expiry.valueAtRisk", "Total at Risk", "ঝুঁকিতে মোট"],
  ["reports.expiry.expiringSoon", "Expiring Soon", "শীঘ্রই মেয়াদোত্তীর্ণ"],
  ["reports.expiry.expired", "Expired", "মেয়াদোত্তীর্ণ"],
  ["reports.expiry.expiringSoonDays", "Expiring within {days} days", "{days} দিনের মধ্যে মেয়াদোত্তীর্ণ"],
  ["reports.expiry.detail", "Expiring Medicines Detail", "মেয়াদোত্তীর্ণ ঔষধের বিবরণ"],
  ["reports.expiry.batch", "Batch", "ব্যাচ"],
  ["reports.expiry.expiryDate", "Expiry Date", "মেয়াদোত্তীর্ণ তারিখ"],
  ["reports.expiry.daysRemaining", "Days Remaining", "বাকি দিন"],
  ["reports.expiry.grouped", "Grouped by Expiry Date", "মেয়াদোত্তীর্ণ তারিখ অনুযায়ী"],

  // --- reports: profit & loss -------------------------------------------------
  ["reports.profitLoss.title", "Profit & Loss", "লাভ ও ক্ষতি"],
  [
    "reports.profitLoss.subtitle",
    "Comprehensive profit and loss statement",
    "বিস্তারিত লাভ ও ক্ষতির বিবরণী",
  ],
  ["reports.profitLoss.revenue", "Revenue", "আয়"],
  ["reports.profitLoss.cogs", "COGS", "বিক্রিত ব্যয়"],
  ["reports.profitLoss.grossProfit", "Gross Profit", "মোট লাভ"],
  ["reports.profitLoss.expensesTotal", "Expenses", "ব্যয়"],
  ["reports.profitLoss.incomeTotal", "Other Income", "অন্যান্য আয়"],
  ["reports.profitLoss.netProfit", "Net Profit", "নিট লাভ"],
  ["reports.profitLoss.grossMargin", "Gross Margin", "মোট মার্জিন"],
  ["reports.profitLoss.discountsTotal", "Discounts", "ছাড়"],
  ["reports.profitLoss.monthlyTrend", "Monthly Trend", "মাসিক ধারা"],
  ["reports.profitLoss.month", "Month", "মাস"],

  // --- reports: tax -----------------------------------------------------------
  ["reports.tax.title", "Tax Reports", "কর রিপোর্ট"],
  [
    "reports.tax.subtitle",
    "Track sales tax collected and purchase tax paid",
    "আদায়কৃত বিক্রয় কর ও পরিশোধিত ক্রয় করের হিসাব রাখুন",
  ],
  ["reports.tax.salesTaxCollected", "Sales Tax Collected", "আদায়কৃত বিক্রয় কর"],
  ["reports.tax.purchaseTaxPaid", "Purchase Tax Paid", "পরিশোধিত ক্রয় কর"],
  ["reports.tax.netLiability", "Net Tax Liability", "নিট কর দেনা"],
  ["reports.tax.taxableSales", "Taxable Sales", "করযোগ্য বিক্রয়"],
  ["reports.tax.taxableReturns", "Taxable Returns", "করযোগ্য ফেরত"],
  ["reports.tax.taxablePurchases", "Taxable Purchases", "করযোগ্য ক্রয়"],
  ["reports.tax.byRate", "Tax by Rate", "হার অনুযায়ী কর"],
  ["reports.tax.rate", "Rate", "হার"],
  ["reports.tax.taxableAmount", "Taxable Amount", "করযোগ্য পরিমাণ"],
  ["reports.tax.taxAmount", "Tax Amount", "করের পরিমাণ"],
  ["reports.tax.saleCount", "Sales", "বিক্রয়"],
  ["reports.tax.purchaseCount", "Purchases", "ক্রয়"],

  // --- reports: customers -----------------------------------------------------
  ["reports.customers.title", "Customer Reports", "গ্রাহক রিপোর্ট"],
  [
    "reports.customers.subtitle",
    "Analyze customer demographics and purchasing behavior",
    "গ্রাহকের গঠন ও ক্রয়ের আচরণ বিশ্লেষণ করুন",
  ],
  ["reports.customers.customerCount", "Total Customers", "মোট গ্রাহক"],
  ["reports.customers.newThisPeriod", "New this period", "এই সময়ে নতুন"],
  ["reports.customers.totalRevenue", "Total Revenue", "মোট আয়"],
  ["reports.customers.averageOrder", "Avg. Spend", "গড় ব্যয়"],
  ["reports.customers.totalOutstanding", "Outstanding", "বকেয়া"],
  ["reports.customers.topCustomers", "Top Customers", "শীর্ষ গ্রাহক"],
  ["reports.customers.byGroup", "Revenue by Group", "গ্রুপ অনুযায়ী আয়"],
  ["reports.customers.newCustomers", "New customers per month", "মাসিক নতুন গ্রাহক"],
  ["reports.customers.orderCount", "Orders", "অর্ডার"],
  ["reports.customers.group", "Group", "গ্রুপ"],
  ["reports.customers.customer", "Customer", "গ্রাহক"],
];

/** The English bundle. */
const enPath = join(i18nDirectory, "en.json");
/** The Bangla bundle. */
const bnPath = join(i18nDirectory, "bn.json");

const en = JSON.parse(readFileSync(enPath, "utf8"));
const bn = JSON.parse(readFileSync(bnPath, "utf8"));

for (const [key, english, bangla] of MESSAGES) {
  en[key] = english;
  bn[key] = bangla;
}

/**
 * Write a bundle.
 *
 * The existing bundles are **not** key-sorted — they are grouped by
 * namespace, in the order the features were built. Sorting them here
 * would rewrite every line of both files and bury the actual change in
 * noise, so the new keys are appended instead and the original order
 * is left alone.
 */
function write(path, bundle) {
  writeFileSync(path, `${JSON.stringify(bundle, null, 2)}\n`, "utf8");
}

write(enPath, en);
write(bnPath, bn);

console.log(
  `Wrote ${MESSAGES.length} messages into each bundle ` +
    `(${Object.keys(en).length} keys in en, ${Object.keys(bn).length} in bn).`,
);
