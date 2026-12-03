---
name: i18n-bangla
description: BunotiQ bilingual UI — English (default) and Bangla. Message catalogue discipline, key parity, locale-aware BDT/number/date formatting, Bangla font and layout rules, code-not-prose API responses, offline message precaching. Use when adding any user-facing string, formatting currency/numbers/dates, translating a screen, or wiring the language switcher.
allowed-tools: Read, Grep, Glob, Edit, Write, Bash
when_to_use: Use when the user asks to add or change UI text, add a page or feature with user-facing strings, translate a screen, set up or fix the language switcher, format currency/numbers/dates, or add error messages. Examples: 'add a button to the invoices page', 'translate the POS screen to Bangla', 'show BDT with lakh grouping', 'language switcher does nothing', 'add a validation message', 'new settings page'.
argument-hint: "[optional: scope — a page path, a feature, or 'catalogue']"
context: inline
---

# i18n (English + Bangla) — BunotiQ Pharmacy POS

Two locales only: **`en` (default)** and **`bn` (Bangla)**. A pharmacy in
Bangladesh has staff and customers who need Bangla; the system also has
English medicine names, invoice codes, and regulatory wording that stay in
Latin script.

The hard part of bilingual software is not translating words — it is that
**the translation changes the layout**, and that **the API must never send
display strings**.

## Inputs

- `$scope` (optional): a page path (`sales/pos`), a feature
  (`checkout`, `reports`), or `catalogue` for a catalogue-wide change.
  Default: whatever the task touches.

## Goal

- Every user-facing string lives in the message catalogue — **zero** hardcoded
  UI text in components.
- `en.json` and `bn.json` always have **identical key sets**.
- All numbers, currency, and dates format correctly for the active locale,
  with **BDT** as the currency (not USD).
- Bangla renders legibly: correct font, correct line height, no clipped
  tables, no tofu glyphs.
- The API returns **stable codes**, and the frontend resolves them — so the
  backend never needs changing to add a language.

## Steps

### 1. Read the current i18n setup

- `frontend/src/i18n/` — `routing.ts`, `request.ts`, `messages/en.json`,
  `messages/bn.json`, `navigation.ts`.
- `frontend/src/middleware.ts` — locale detection and redirect.
- `frontend/src/app/layout.tsx` — the `<html lang>` attribute (currently
  hardcoded `lang="en"`).
- `frontend/src/lib/format.ts` — currently hardcodes `"en-US"` and `USD`.
- `frontend/src/components/i18n/language-switcher.tsx`.
- `frontend/src/app/(dashboard)/settings/page.tsx` — the Language dropdown
  currently lists 5 fake languages (English, Bengali, Spanish, French,
  Arabic) with no behaviour behind it.

If `src/i18n/` does not exist yet, you are building it — use the structure in
step 2.

**Success criteria**:
- [ ] You know whether `src/i18n/` exists and what it contains.
- [ ] You know how the current page gets its strings (hardcoded, presumably).

### 2. Catalogue structure

```text
src/i18n/
├── routing.ts        # locales = ['en', 'bn'], defaultLocale = 'en'
├── request.ts        # getRequestConfig for App Router
├── navigation.ts     # locale-aware Link / useRouter / usePathname
├── messages/
│   ├── en.json       # source of truth
│   └── bn.json       # Bangla — identical key set
```

- [ ] Nested keys, namespaced by module:
      `sales.pos.title`, `inventory.medicines.columns.name`,
      `common.actions.save`.
- [ ] `en.json` is the source of truth; `bn.json` mirrors its structure.
- [ ] `next-intl` is used (App Router-native; handles locale segments and the
      server/client message boundary).
- [ ] The app lives under a **`[locale]` segment** (`src/app/[locale]/...`) so
      URLs are explicit and cacheable (`/en/...`, `/bn/...`).
- [ ] `src/middleware.ts` detects the preferred locale (cookie first, then
      `Accept-Language`) and redirects `/` → `/en` or `/bn`.
- [ ] `<html lang>` is set dynamically from the active locale. Both locales
      are **LTR**, so `dir="ltr"` for both.

**Success criteria**:
- [ ] Visiting `/` lands on a valid locale prefix.
- [ ] `<html lang="bn">` on Bangla pages, `lang="en"` on English pages.

### 3. Language switcher and persistence

- [ ] A switcher sits in the **header/top bar** — not only buried in
      Settings. Staff should not have to hunt for it.
- [ ] It shows the native script: **"English"** and **"বাংলা"**.
- [ ] It persists to a **cookie** so it survives reload and works offline.
- [ ] It also persists to the **server** (`staff_members.language`) so the
      choice follows the user to another device. Cookie is the
      device-local/offline fallback.
- [ ] The existing Settings → General Language dropdown is wired to the
      **same** source of truth and reduced to exactly `en` + `bn`.
- [ ] Switching language does not lose in-progress work (e.g. a filled cart).

**Success criteria**:
- [ ] Switcher updates the UI without a full page reload.
- [ ] The choice survives reload, and a full reload with no network still
      renders Bangla.
- [ ] The Settings dropdown and the header switcher never disagree.

### 4. Extract strings — as you go, not as a sweep

The bulk of the work is moving hardcoded text into the catalogue. Do it
**per module as that module is touched**, not as a separate full-app pass —
a standalone sweep means two passes over 60 pages and the second one gets
skipped.

- [ ] Every table header, button, badge, status label, dialog title and body,
      empty state, error message, tooltip, placeholder, and toast moves into
      the catalogue.
- [ ] `useTranslations()` (or `getTranslations()` in server components) is
      used — never a raw `t` from a global.
- [ ] Strings that are **data**, not UI, stay as data: medicine names,
      customer names, addresses, prescription clinical notes, invoice
      numbers, batch codes.
- [ ] Multi-word labels composed by concatenation are avoided — use a single
      key with interpolation so word order can change per language.

**Success criteria**:
- [ ] No hardcoded user-facing string remains in the touched files.
- [ ] A grep for common literal patterns in the scope finds nothing.

### 5. Locale-aware formatting

Replace the hardcoded `"en-US"` / `USD` in `src/lib/format.ts`.

- [ ] **Currency** — `BDT`, using `Intl.NumberFormat` with the active locale.
      Confirm the exact output the pharmacy expects (e.g. `৳1,250.00` vs
      `Tk 1,250.00` vs `৳১,২৫০.০০`).
- [ ] **Number grouping** — Bangla uses South Asian grouping
      (lakh/crore: `1,25,000` not `125,000`). Verify what `Intl` produces for
      `bn-BD` and whether the pharmacy wants it on receipts.
- [ ] **Digits** — decide whether Bangla numerals (০১২৩) or Latin digits (0123)
      are used. They differ per user and per surface; confirm, then be
      consistent. `Intl` has a `numberingSystem` option for this.
- [ ] **Dates** — English `dd MMM yyyy`; Bangla uses Bengali month names
      (`Intl.DateTimeFormat('bn-BD')` supplies them — verify the output).
- [ ] **Currency, numbers, and dates are formatted from the server's
      values**, never recomputed on the client.
- [ ] Business dates use the pharmacy timezone (`Asia/Dhaka`), not the
      browser's timezone.

**Success criteria**:
- [ ] `formatCurrency`, `formatNumber`, and a date formatter all accept the
      active locale.
- [ ] The output matches the agreed convention (verify by eye, in both
      locales).

### 6. Bangla typography and layout — the part everyone forgets

Bangla glyphs are **taller** than Latin and carry ascenders/descenders that
need more vertical room.

- [ ] A **Bangla-capable font** is self-hosted (Noto Sans Bengali or Hind
      Siliguri) and wired into `globals.css` `@theme`. Do not rely on a CDN —
      the pharmacy's local install must work offline.
- [ ] Verify no **tofu glyphs** (□) appear on the pharmacy's actual
      Windows/Android devices.
- [ ] Line-height is increased for Bangla text; check `globals.css` for a
      language-conditional adjustment.
- [ ] Every **table column width** is audited — Bangla labels are wider and
      fixed-width columns will overflow.
- [ ] Buttons, badges, inputs, and dialogs get enough height for Bangla
      ascenders/descenders.
- [ ] Truncation is handled deliberately — a clipped Bangla word is
      unreadable; prefer wrapping or a tooltip.
- [ ] **Print layouts (A4 and thermal)** are re-verified in Bangla — text must
      fit the paper width.

**Success criteria**:
- [ ] No tofu glyphs.
- [ ] No clipped or overlapping Bangla text in the scope.
- [ ] Tables fit without horizontal overflow in Bangla.
- [ ] Receipts fit the paper width in Bangla.

### 7. API responses return codes, not prose

The backend must never send display strings — that is what makes a second
language possible without touching the API.

- [ ] Statuses are **stable machine codes** (`posted`, `partially_returned`),
      never labels.
- [ ] The frontend maps code → label key:
      `t(\`sales.status.${sale.status}\`)`.
- [ ] Error responses carry a **machine-readable error code** plus optional
      interpolation params — not an English message. The frontend translates.
- [ ] Pydantic validation errors are converted to codes before leaving the
      API.
- [ ] Where the backend must return text (notification bodies, system
      notices), it accepts the locale and returns a code or a localised
      string — and the choice is documented.
- [ ] Backend-generated documents (invoice PDF, printable HTML) accept a
      `locale` parameter.

**Success criteria**:
- [ ] No API response contains a user-facing display string.
- [ ] A new status added to the backend surfaces in the frontend catalogue
      with one key, not a backend change plus a frontend change.

### 8. Plurals and ICU messages

- [ ] Count-bearing strings use **ICU plural syntax**, not manual `if`:
      `{count, plural, one {# item} other {# items}}`.
- [ ] The Bangla plural rules differ from English — verify the `one`/`other`
      categories actually behave in `bn`.
- [ ] Bangla equivalents read naturally (e.g. `৩টি আইটেম`) — a literal
      word-for-word substitution from English is not acceptable.

**Success criteria**:
- [ ] No hand-rolled plural conditionals.
- [ ] Bangla plurals verified by eye.

### 9. Translation quality workflow

- [ ] A **pharmacy terminology glossary** exists and is agreed before bulk
      translation — e.g. `batch` → "ব্যাচ", `prescription` → "প্রেসক্রিপশন",
      `expiry` → "মেয়াদ", `dispensing` → "বিক্রয়".
- [ ] The glossary is used **identically** in the UI and on printed
      receipts — inconsistency between screen and receipt is a top source of
      pharmacy complaints.
- [ ] Machine translation is a **first pass only**. Every key is reviewed by
      a native Bangla speaker before the module ships.
- [ ] Medicine names stay in **English/Latin** even in Bangla mode — this
      matches Bangladeshi pharmacy practice and avoids inventing drug names
      that don't match the packaging.
- [ ] Review status is tracked per key so unreviewed strings are visible.
- [ ] **Never ship unreviewed machine translation** to a live pharmacy.

**Success criteria**:
- [ ] Glossary exists and is applied.
- [ ] Reviewed status tracked; unreviewed keys are identifiable.

### 10. Offline behaviour

- [ ] The **service worker precaches both** `en.json` and `bn.json` so an
      offline device renders in the user's language.
- [ ] The active locale is stored in IndexedDB `app_meta`.
- [ ] Switching language while offline updates the UI from the local bundle.
- [ ] A service-worker update does not serve a stale message bundle after a
      language switch.

**Success criteria**:
- [ ] Offline device renders Bangla correctly.
- [ ] Language switch works offline.

### 11. Automated checks

- [ ] A **key-parity check** fails the build if `en.json` and `bn.json` key
      sets differ.
- [ ] A **hardcoded-string lint** fails on user-facing literals outside the
      catalogue (scope it to `src/components` and `src/app`).
- [ ] A **missing-translation guard** renders a visible marker rather than a
      raw key in the UI, so gaps are caught in review.
- [ ] Both run in CI.

**Success criteria**:
- [ ] Deliberately removing a `bn` key fails CI.
- [ ] Adding a hardcoded string fails lint.

### 12. Verify

```bash
cd frontend && npm run lint && npm run build
```

- [ ] Key-parity check passes.
- [ ] No hardcoded strings in the scope.
- [ ] Both locales render the touched screen correctly (screenshot review).
- [ ] Bangla layout has no clipping or overflow.
- [ ] A full POS sale works in Bangla: scan → batch → cart → pay → Bangla
      receipt.

**Success criteria**:
- [ ] All of the above pass.
- [ ] Lint and build are clean.

## Rules

- **Never hardcode a user-facing string.** If it renders to a user, it is in
  the catalogue.
- **Never send display strings from the API.** Codes only.
- **Both catalogues, always.** A key added to `en.json` without `bn.json` is
  an incomplete change.
- **Medicine names, codes, and numbers stay in Latin script.**
- **The server's values are authoritative** for money and quantities.
- **Never ship unreviewed machine translation.**
- **BDT, not USD.** The current `format.ts` is wrong on this point.
- **Bangla layout is part of the feature, not polish.** Do not ship a text
  swap with clipped tables.
- Both locales are LTR — do not add RTL handling.
- If a module's Bangla lags, ship that module in **English** rather than
  shipping broken Bangla. Do not block the critical path on translation.
