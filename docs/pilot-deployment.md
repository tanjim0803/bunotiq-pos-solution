# BunotiQ Pharmacy POS — Pilot Deployment Plan

**For:** the technician installing the pilot, and the owner of the pilot
pharmacy.

**Scope:** the first real pharmacy. Not the installation — that is
`docs/installation-guide.md` — but the **week** in which a real shop
starts taking real money on a system that has never done so before.

**Contents:** §1 what the pilot is · §2 the timeline · §3 before the
day · §4 the day itself · §5 the first week · §6 the sign-off · §7 what
to do when it goes wrong

---

## 1. What the pilot is

The pilot is **one pharmacy, one terminal, one week of real trading**.

Everything before this was built and tested against a synthetic
catalogue and a synthetic till. The pilot is where the system meets
customers who are in a hurry, a printer that jams, and a stock that
does not match the shelf.

> **The pilot is not a trial.** It is the real shop, taking real money,
> with a way back that has been rehearsed. The difference is only that
> somebody from the team is reachable for the first week.

### What the pilot is testing

| | What | Why it matters |
|---|---|---|
| **The sale** | Can a cashier ring up a sale in under a minute, and can it be voided | A slow till is a queue |
| **The dispensary** | Can a prescription be written, dispensed and billed without a paper note | Prescriptions are the reason the shop came |
| **The stock** | Does what the system says match what is on the shelf | Silent stock corruption is the worst failure this system has |
| **The money** | Does the day's takings add up against the drawer, and against the bank | Cash is what the shop is judged on |
| **The backup** | Does the nightly generation appear, and does the drill pass | The only thing that makes the rest survivable |
| **The printer** | Does a receipt come out, on the right paper, with the right number | A receipt is the customer's proof |
| **The network** | Does the till keep working when the network does not | The network will go down. It always does |

### What the pilot is **not**

- It is **not** a test of every feature. The reports, the customers and
  the finance screens are read-only in the pilot; nobody's job depends
  on them yet.
- It is **not** a multi-terminal test. DEC-2 is provisional at **one**
  terminal. A second terminal is a Phase 9 conversation, and adding one
  during the pilot changes the variable under test.
- It is **not** a performance test. One till does not need a benchmark.
- It is **not** a place to try new things. Nothing is changed in the
  configuration during the pilot week without the owner's agreement.

---

## 2. The timeline

| When | What | Who |
|---|---|---|
| **T−7 days** | The shop computer arrives, the install is done, and the checklist in the installation guide §9 is **green** | Technician |
| **T−3 days** | The catalogue is loaded — the shop's real medicines, at the shop's real prices | Technician + owner |
| **T−1 day** | A backup is taken, the drill is run, and the key is copied off the shop computer | Technician |
| **T−0 (Monday)** | The pilot starts. The shop trades on the system | Owner + staff |
| **T+1 (Tuesday)** | Day one is reviewed: what broke, what was slow, what was confusing | Technician |
| **T+5 (Friday)** | The week's numbers are checked against the paper records | Owner + technician |
| **T+7 (next Monday)** | The **sign-off** (§6), or the decision to run another week | Owner + technician |

> **The sign-off is not a formality, and it is not the technician's
> decision.** It is the owner's, and it is recorded.

---

## 3. Before the day

### 3.1 The installation is green

Every box in `docs/installation-guide.md` §9 is ticked. In particular:

- [ ] `alembic check` says the models and the migrations agree.
- [ ] `python -m app.cli backup` produced a generation.
- [ ] `python -m app.cli verify-backup` says it is intact.
- [ ] `python -m app.cli restore-drill` **passed**, end to end.
- [ ] A copy of `BACKUP_ENCRYPTION_KEY` is **off** the shop computer.
- [ ] The off-machine backup destination has the first generation in it.

> **The drill must pass before the shop opens.** A pilot that trades for
> a week on a system whose backup has never been restored is a week
> where a disk failure ends the business.

### 3.2 The business settings are set

Five settings are **provisional** — the system has a defensible default,
but the shop's own answer is better. They are set on the shop's screens,
not in the source.

| Setting | Where | The question for the owner |
|---|---|---|
| **The tax rate** | Settings → Tax | What is the rate, and which items are exempt? DEC-7's treatment is settled; the number is not |
| **The manager's discount ceiling** | Settings → Business | Above the customer group's cap, how far may a manager go? |
| **The invoice format** | Settings → Invoice | 58 mm, 80 mm, or A4? |
| **The business details** | Settings → Business | The shop's name, address and tax number — they appear on every receipt |
| **The bank account** | Settings → Payment | Which account do customers pay into, and which one is printed on the invoice? |

> **The tax rate is the one to get right.** It appears on every invoice
> and it is what the return is calculated from. If the shop does not
> know, leave it at zero and fix it in the first week — an empty
> `tax_rules` table resolves to no tax, which is a correct and tested
> configuration.

> **The bank account is the one to check twice.** It is printed on the
> invoice, so a typo sends a customer to the wrong account. The account
> number is a **string** on purpose — it may carry leading zeros, and a
> leading zero dropped by an integer round-trip is an account number that
> no longer exists. Read it back against the bank's own paperwork before
> the first day. The bank account table starts **empty** on purpose: no
> account number is guessed for you, and an empty table is a correct
> answer until the owner types the real one.

### 3.3 The shop's own details and preferences are set

The settings above are the shop's **commercial** choices. These are the
ones that put the shop's **own name and face** on the screen and on the
paper. None of them are guessed for you, and each one has an empty or
default state that is a correct answer — but the pilot is better with
them set.

| Setting | Where | What to do |
|---|---|---|
| **The pharmacy profile** | Settings → Pharmacy | The shop's legal name, trade name, address, phone and licence number. These are the details a regulator asks for and the ones the shop's own paperwork carries |
| **A tax rule** | Settings → Tax | Create **one** rule for the shop's rate and make it the default for `sales`. Until one exists, **the shop charges no tax at all** — the table is empty by design |
| **A bank account** | Settings → Payment | Add the account customers pay into and mark it the **default**. The default is the one the invoice prints |
| **The notification preferences** | Settings → Notifications | Decide, per person or system-wide, who is told about low stock, expiring batches, sales and pending work. The defaults are sensible; the shop's own rota may not be |
| **The appearance palette** | Settings → Appearance | **Only if the shop wants to change the colours.** The default is the application's own palette and it is the state every shop starts in |

> **The tax rule is the one with a deadline.** `tax_rules` is created
> **empty** and stays empty until the shop sets one — so until that
> happens every sale is charged **zero tax**. That is a correct and
> tested configuration, but it is not what a licensed pharmacy charges.
> Set it before the first day, not in the first week.

> **A tax rule is never deleted.** A rule that has been used on a sale is
> **deactivated** instead, because the receipt still points at it, and
> its `code` cannot be edited — a rule with the wrong code is retired
> and a new one is raised, so the history under that code stays readable.

> **The appearance palette is an override, not a replacement.** Each
> colour it sets overwrites one token of the compiled-in design system,
> so every screen moves at once. Leave it alone and the shop gets the
> application's own colours, which are the ones every screen was built
> and tested against.

### 3.4 The catalogue is loaded

The catalogue is the shop's own medicines, with:

- the shop's **selling price**,
- the **generic name** (so the till can search it),
- the **barcodes** the shop actually uses — scanned from the boxes, not
  typed from a list,
- the **unit** (a strip, a bottle, a box) and the pack size,
- **tax flags** matching the tax settings above.

> **Barcode errors are the single most common cause of a slow till.**
> Scan the real boxes. A barcode that is right for one product and
> wrong for another will sell the wrong thing, and that is the kind of
> mistake a customer notices.

### 3.5 The staff are set up

- [ ] The owner's password has been changed from the one typed at the
      prompt.
- [ ] Every staff member has an account, created on the **Staff**
      screen — not by sharing the owner's login.
- [ ] Every staff member has **changed** their own password at first
      sign-in.
- [ ] Each staff member's role is the one they actually need: a
      cashier does not need the clinical-notes permission, and should not
      have it.

> **One account per person, always.** The till records who rang up each
> sale. A shared login makes that record worthless.

### 3.6 The terminal is registered

The terminal is registered, approved, and **allowed offline** — see
`docs/installation-guide.md` §6. The device key is written down and
kept somewhere safe.

> **Offline selling is on for the pilot.** A pharmacy's network goes
> down, and a till that stops selling when the network does is a till
> the shop cannot use. The offline path is the reason the terminal is
> registered at all.

### 3.7 The rehearsal

On the shop's own hardware, with the shop's own printer:

- [ ] A sale is rung up and **printed**.
- [ ] The receipt shows the right shop name, the right total, and a
      **tax line** if tax is set.
- [ ] The invoice number appears in the invoice list.
- [ ] The sale is **voided**, and the void shows in the audit trail with
      the name on it.
- [ ] The network cable is pulled, a sale is made, and the receipt says
      **"Pending sync — provisional receipt"**. The network is restored
      and the pending count falls to zero.

### 3.8 The people are told

The staff guide is read, not handed over. Fifteen minutes with the
staff, on the shop's own till, covering:

- opening and closing the register (§2.1, §6.1),
- what a **provisional receipt** is (§2.6),
- raising and sending a **quotation** (§2.7),
- counting a shelf and **posting the count** (§4.4),
- **dispatching** and **receiving** a transfer (§4.5),
- what to do when the network is down (§5),
- and who to ask (§12).

> **Tell them what to do when it goes wrong, before it goes wrong.**
> The staff guide says *"sell the medicine and ask afterwards"* — the
> counter waits for a customer who will not wait.

---

## 4. The day itself

### 4.1 Before the shop opens

```bash
docker compose -f infra/compose.yaml ps
```

Four services, all `healthy`.

```bash
docker compose -f infra/compose.yaml exec api python -m app.cli verify-backup
```

The newest generation opens.

Then, in the browser: the site loads, the owner signs in, the dashboard
loads. **Two minutes.**

### 4.2 The first sale of the day

The owner rings up one sale, **before the shop opens**, and checks it
against the till's own total. Then it is voided, so no test sale is
left in the books.

> **A sale rung up to test the system is a real sale.** Void it through
> the sale's own page, so the void is recorded against it.

### 4.3 During the day

- The technician is **reachable**, and does not hover. The shop should
  not feel watched.
- Every complaint is written down with the time. A complaint at 11:00
  on Monday is worth ten at the end of the week.
- Nothing is changed in the configuration without the owner's
  agreement. A change on Tuesday makes Wednesday's data incomparable to
  Monday's.

### 4.4 At close

- [ ] The register is **closed**, and the counted cash matches the
      system's figure. If it does not, the difference is **reported, not
      adjusted**.
- [ ] The backup log has no error in it.
- [ ] There is a generation on the off-machine disk.

### 4.5 After the first week

- [ ] The restore drill has run and **passed**, and its output has been
      read.
- [ ] The audit trail verifies.

---

## 5. The first week

### 5.1 The daily rhythm

| When | What | Who |
|---|---|---|
| Opening | The four services are healthy; the backup verifies | Whoever opens |
| Midday | The pending count on **Settings → Sync** is zero | Whoever looks |
| Close | The register is closed and counted | The cashier on shift |
| Nightly | The backup log is read | Automated — the technician reads it on day one |

### 5.2 What to watch

**The stock.** The single most dangerous thing this system can do is
be wrong quietly. Compare the system's stock with the shelf for **ten
random items** on day two and again on day five. If they disagree, the
difference is **adjusted** — with a reason — not edited.

**The money.** Every day, for the first week, the drawer count must
match the system's figure. Every discrepancy, on every day, is
recorded. The point is to find the pattern while it is small.

**The sync.** A pending count that does not fall to zero within a few
minutes of the network returning is a problem to escalate, not to
ignore.

**The prescriptions.** Are staff writing them, dispensing them, and
attaching the scanned scripts? Is the clinical note visible to the
pharmacist and hidden from the cashier?

### 5.3 The questions to ask the staff

Asked on **day two** and again on **day five**, of the person at the
counter — not the manager:

1. What slowed you down today?
2. What did you have to look up somewhere else?
3. What did you get wrong?
4. What would you tell the next person using this?

> **Question 3 is the important one.** A mistake the staff member made
> and corrected is a training gap. A mistake they could not correct is a
> design fault, and it will happen again on Monday.

### 5.4 What is collected

- [ ] Every complaint, with its time.
- [ ] The day's cash difference (should be zero; record it if not).
- [ ] The sync pending count at close, each day.
- [ ] Any stock difference found.
- [ ] The staff answers, in their own words.

---

## 6. The sign-off

The sign-off happens on **T+7**, or after a second week. It is the
owner's decision, and it is recorded.

### 6.1 The checklist

- [ ] The shop traded a full week on the system, and opened on time
      every morning.
- [ ] Every day's cash reconciled, or every difference explained.
- [ ] The stock matched the shelf on every check, or every difference
      was adjusted with a reason.
- [ ] The backup ran every night, and the off-machine copy was there
      every morning.
- [ ] The restore drill **passed**, and its output was **read**.
- [ ] The audit trail verifies.
- [ ] Every staff member has their own account, and no shared passwords.
- [ ] The owner has a copy of `BACKUP_ENCRYPTION_KEY` off the shop
      computer, and it has been read and confirmed.
- [ ] The staff can answer "what do I do when the network is down?"
      without looking it up.
- [ ] The complaints from the week have been read, and each one has a
      decision attached.

### 6.2 The three outcomes

| Outcome | What it means | What happens |
|---|---|---|
| **Pass** | The shop runs on the system | The system goes live. The operations runbook (§7) takes over from the pilot plan |
| **Conditional pass** | The shop runs, with named gaps | The gaps become the next release. The shop still runs on the system |
| **Fail** | The system cannot be trusted with the shop's records | **The shop goes back to paper.** The data is migrated by hand if it can be. The pilot is a failure, and it is said so plainly |

> **A failure is a legitimate outcome.** The pilot exists so that a
> failure happens in a week with somebody watching, rather than in a
> month with nobody watching. A pilot that cannot fail is not a pilot.

### 6.3 What is recorded

The sign-off is written down and kept with the shop's records:

- the date,
- the outcome,
- the checklist as ticked,
- the complaints and their decisions,
- the owner's name.

---

## 7. When it goes wrong

### 7.1 During the pilot week

**The shop cannot trade.** Switch to paper. The system's offline mode
keeps the till working, but a POS that has never run before, on the
pilot's first week, with money on the counter — paper is the safer
answer on day one. Do not debug in front of a queue of customers.

**A sale looks wrong.** Do not edit it. Void it if it has not printed;
if it has, make it a **return**, which is a new transaction. The record
of what happened is worth more than a tidy number.

**The stock does not match.** Adjust it with a reason. Do not adjust it
to make a number look right.

**The audit trail does not verify.** **Do not rebuild it.** Rebuilding
it over an unexplained failure destroys the evidence of the failure.
Read the trail first, find out what changed, and then decide. See
`docs/operations-runbook.md` §6.4.

**The backup is failing.** Fix it **today**. The pilot week is the
worst possible time to discover that the backups have been failing.

### 7.2 The escalation path

| What | Who | How |
|---|---|---|
| The till will not open | Technician | On site or on the phone |
| A sale cannot be completed | Technician | **Paper first**, then diagnose |
| The money does not add up | Owner **and** technician | Both, before the next trading day |
| The audit trail does not verify | Technician | Do not rebuild it |
| The backup is failing | Technician | Today |
| A terminal is lost or stolen | Owner, then technician | Revoke it **immediately** — `docs/staff-guide.md` §8 |

> **The owner is the decision-maker.** The technician diagnoses and
> fixes; the owner decides whether the shop trades on the system
> tomorrow. That separation is deliberate, and it matters most when
> things are going badly.

---

## 8. What is where

| Path | What it is |
|---|---|
| `docs/installation-guide.md` | Installing from scratch |
| `docs/staff-guide.md` | For the shop's staff |
| `docs/operations-runbook.md` | Day-to-day operations, and what to do when something breaks |
| `docs/security-review.md` | The Phase 8 security review |
| `docs/decisions.md` | The decisions, and the ones still provisional |
| `docs/api-contracts.md` | The API the frontend is written against |
