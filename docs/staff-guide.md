# BunotiQ Pharmacy POS — Staff Guide

**For:** the shop's staff — the cashier, the pharmacist, the manager.

**Scope:** the work. Selling, dispensing, receiving stock, taking money,
and what to do when the network is down.

> You do not need any technical knowledge to use this system. If a screen
> says something you do not understand, this guide probably covers it.
> If it does not, ask your manager — do not guess with a customer's
> prescription on the counter.

**Contents:** §1 signing in · §2 the till · §3 prescriptions · §4 stock ·
§5 when the network is down · §6 money and the register · §7 reports ·
§8 the devices · §9 the printer · §10 when something is wrong

---

## 1. Signing in

Type your email address and your password. You will be asked to **change
your password** the first time.

> **Your password is yours.** Do not write it on the counter, do not share
> it with a colleague, and do not use the same password you use for your
> email. If a colleague needs to use the till while you are away, they
> should sign in as themselves — the till records who rang up each sale,
> and that record is what tells you what happened.

You are signed out after **30 minutes** of not doing anything. You are
signed out completely after **12 hours**, whether you have been busy or
not. When you step away from the counter, sign out.

### If you cannot sign in

| What you see | What it means | What to do |
|---|---|---|
| "That email address and password do not match an account." | The password is wrong, or the email is not the one on the account | Check the spelling. If it still fails, use **Forgot password** — do not keep trying. |
| "Too many attempts. Wait 15 minutes…" | Somebody tried your email with the wrong password five times | Wait 15 minutes and try again. If it keeps happening, tell your manager — somebody may be trying to get in as you. |
| "This account is not active." | Your account was disabled | Tell your manager. |
| "This account has two-factor authentication." | Your account needs the code from your authenticator app | Type the six-digit code when asked. |
| "The server could not be reached." | The network is down | The till keeps working offline. Sign in when the network is back. |
| Nothing happens, the page just reloads | The shop computer's time is wrong, or your cookies were cleared | Try a different browser. If it still fails, tell your manager — do not keep trying. |

> **There is no "create account" button, and there is no reset email.**
> Accounts are made by the shop — the owner by the person who installed
> the system, everyone else by your manager — and the reset token is
> collected by hand because there is no email server in the shop.
>
> **If you are locked out**, press **Forgot password**, type your email
> address, and ask your manager for a reset token. They can issue one
> from the shop computer; see `docs/operations-runbook.md` §6.7. The
> token is good for 30 minutes and can be used once.

---

## 2. The till

### 2.1 Starting a shift

1. Sign in.
2. Open **Sales → POS**.
3. If you are taking cash, open the **Register** screen and **Open
   register** for your till.

The register records every note and coin that comes in and goes out, so
that the cash in the drawer at the end of the day can be checked against
what the system says should be there. **Open the register before you
sell anything**, or the day's takings will not add up.

### 2.2 Selling

1. Search for the medicine by **name** or by **barcode**.
   - The search accepts part of the name — *"para"* finds *Paracetamol*.
2. Click the medicine to add it to the sale.
3. Set the quantity if it is not one.
4. Choose the **payment** — Cash, Card, Mobile Payment, or Bank Transfer.
5. **Complete the sale.**
6. **Print the receipt.**

> **The price on the screen is the price.** If it is wrong, do not change
> it yourself. Tell your manager, who can change the medicine's price —
> and the change is recorded.

### 2.3 Discounts

- A **Cashier** may apply a discount up to the limit your shop has set.
- Above that limit, a **Manager** has to approve it.

If a discount above your limit is refused, do not try again with a
smaller number and a bigger second discount. Ask the manager.

### 2.4 Voids and returns

- **Void** a sale that was rung up by mistake, before it is printed. A
  void is recorded in the audit trail with your name on it.
- **Return** a sale that was completed — for example, the customer brings
  the medicine back. A return is a **new** transaction, not an edit of the
  old one. The original sale stays on the record and the return is linked
  to it.

> **A refund goes back the way it came in.** A sale paid by card is
> refunded to the card; a sale paid in cash is refunded in cash or
> converted to the customer's credit, **unless** the manager approves
> paying cash on a card sale. The customer cannot be given cash for a
> card payment without that approval.

### 2.5 Customer credit

A customer may buy on credit up to a limit your shop has set. The till
tells you when the limit is reached. The limit belongs to the shop's
policy — your manager can raise it.

### 2.6 What the screen shows after a sale

| What you see | What it means |
|---|---|
| A receipt with an invoice number | The sale is **complete**. The number is final. |
| **"Pending sync — provisional receipt"** with a local reference like `LOC-AB12CD` | The sale was made while the network was down. It is **safe** — it will sync itself. Give the customer the provisional receipt and keep it; the invoice number arrives later. |

> **Never write the provisional reference on the receipt yourself.** The
> system writes it. If the customer comes back with the provisional
> receipt, that reference is what finds the sale.

### 2.7 Quotations

A **quotation** is a priced offer — what the medicine would cost, and
on what terms. It is not a sale. Nothing is reserved, nothing is taken
off the shelf, and no money changes hands when you raise one.

**Cashier**, **Pharmacist**, **Manager** or **Administrator**.

**To raise one:**

1. Open **Sales → Quotations**.
2. Click **New quotation**.
3. Choose the customer — or leave it as the walk-in customer if the
   quote is for somebody who will not come back.
4. Add each medicine, its unit and the quantity.
5. Set the **valid until** date, and add any terms or notes the customer
   should see.
6. **Save.**

> **You do not type the price.** The quotation is priced by the server
> from the same rules the till uses, so a quote and the sale that follows
> it cannot disagree about the price. You set the quantity and the
> discount; the system does the arithmetic.

**To send it:** open the quotation and choose **Send to customer**. The
status changes from **Draft** to **Sent**. Sending is what records that
the customer has been told.

**When the customer accepts:**

1. Open the quotation and choose **Mark as accepted**.
2. Choose **Convert to sale**.

The sale is created from the quotation in **one transaction** — the
stock moves, the money is recorded, and the quotation is marked
**Converted**. Either all of that happened or none of it did.

If the customer says no, choose **Mark as rejected**.

> **A quotation does not hold the stock.** Between the quote and the
> conversion, another customer may have bought the medicine. The
> quotation tells the customer what it would cost, not what is waiting
> for them. Check the stock before you promise a delivery date.

> **The menu only offers what the quotation can do next.** A draft can
> be sent, a sent quote can be accepted or rejected, and an accepted
> quote can be turned into a sale. A quote that has already been
> converted, rejected or has expired has nothing left to do.

---

## 3. Prescriptions

### 3.1 Reading a prescription

**Pharmacist** and **Administrator** only. A Cashier may see *that* a
prescription exists and *what* it dispenses, but not the clinical notes —
the diagnosis, the notes, the patient's age and gender. That is the
shop's policy about patient privacy, and it is enforced by the system
rather than by the screen.

If a customer asks about their diagnosis, or a customer is a minor and
you need to know their age for the sale, ask the pharmacist.

### 3.2 Creating a prescription

1. Open **Prescriptions → New**.
2. Find or create the customer.
3. Add each medicine with its dose and instructions.
4. **Save.**

A prescription is valid for **30 days** from the day it is written.

### 3.3 Dispensing

Dispensing is what turns a prescription into a sale.

1. Open the prescription.
2. Check the prescription against what the customer has been given.
3. **Dispense.** The stock is deducted, the sale is created, and the
   prescription is marked as dispensed — **in one transaction**. Either
   the stock moves and the sale exists, or neither happened.

> **You cannot edit a prescription after it has been dispensed.** If
> something is wrong, the prescription is **cancelled** and a new one is
> written. This is deliberate: a dispensed prescription is a record of
> what a patient was given, and records are not edited.

### 3.4 The prescription's validity

Prescriptions expire 30 days after they are written. The shop's computer
marks the expired ones overnight, so the list of prescriptions waiting
shows only the current ones.

### 3.5 Attachments

A scanned prescription or a doctor's note can be attached to a prescription.
The file is stored **outside** the shop's web folder and can only be
opened through the system, by somebody with the right to see it. **Every
time somebody opens an attachment, it is recorded** — who, when, and
which file.

---

## 4. Stock

### 4.1 Receiving a delivery

**Inventory Clerk**, **Manager** or **Administrator**.

1. Open **Purchases → Goods Received**.
2. Create a **Goods Receipt** against the purchase order, or against a
   new one if the supplier has sent something that was not ordered.
3. Enter each item and **how many** arrived.
4. **Post** the receipt.

> **The stock moves when the receipt is posted, not when it is typed.**
> A draft receipt changes nothing. If you are not sure the delivery is
> what was ordered, leave it as a draft and check.

### 4.2 Batches and expiry dates

Every medicine sits in a **batch** with an expiry date. The system picks
the batch to sell from automatically — **first to expire, first out** —
so the shelf is emptied in the right order without anyone thinking about
it.

- The **Expiry report** lists what is about to expire. Check it every
  week.
- An **expired** batch cannot be sold. The till refuses it.
- A **quarantined** batch cannot be sold either, and neither can a
  **recalled** one. If the supplier says a batch is recalled, tell your
> manager immediately — it has to be quarantined, not just left alone.

> **Overriding the batch choice** — selling a newer batch while an older
> one is still on the shelf — is allowed for a **Pharmacist** or a
> **Manager**, and it is recorded with your name on it.

### 4.3 Stock adjustments

When the shelf and the system disagree, **adjust** the stock rather than
editing it.

1. Open **Inventory → Stock Adjustments**.
2. Choose the item and the batch.
3. Enter the **new** quantity or the difference.
4. Give a **reason**.
5. **Save.**

The reason is not optional in practice and it is written into the audit
trail. "Broken" or "expired on the shelf" is a good reason. A blank
reason is not.

> **Never adjust stock to make the numbers match a sale you meant to
> ring up.** Ring up the sale. A stock adjustment is not a way to correct
> a mistake at the till — it is a way to record what actually happened to
> the goods.

### 4.4 Stock counts

A **count** is when somebody walks the shelves and writes down what is
actually there. It is not an adjustment: a count is the *evidence*, and
the correction follows from it.

**Inventory Clerk**, **Manager** or **Administrator**.

1. Open **Inventory → Counts**.
2. Click **New count** and choose the location.
3. Add each line — the medicine, the batch, and the quantity you counted.
4. **Post** the count.

> **A count moves nothing until it is posted.** Opening a count and
> typing the numbers changes no stock at all. Posting is what compares
> what you found with what the system believed, and writes the
> differences into the stock ledger.

Three things to know about the posting:

- **The system's quantity is taken at the moment you post**, not when you
  opened the count. If the shelf was sold from while you were counting,
  the variance is against the quantity as it was when you pressed Post.
- **A line you left empty was not counted.** It posts nothing at all —
  which is not the same as a line you counted as zero. If you did not
  count it, leave it blank; do not type a zero to mean "I did not look".
- **The variance is signed.** A count that came up short is not the same
  as one that came up rich, and the page shows which.

> **Post the count on the same day you did it.** A count posted a week
> later is compared against a shelf that has moved on, and the variance
> will be somebody else's.

### 4.5 Transfers between locations

Moving stock from one place to another is a **transfer**, not an
adjustment: the quantity leaves one place and arrives at the other, and
the total across the shop does not change. A transfer out and a transfer
in of the same item in the same quantity is **not** a mistake.

A transfer has **two acts**, and the screen shows both:

- **Dispatch** — the quantity leaves the source and is on its way.
- **Receive** — the quantity has arrived at the destination.

1. Open **Inventory → Transfers**.
2. Click **New transfer**. Choose the **from** and the **to** location,
   then add the items and the quantities.
3. **Save.** The transfer is a draft and has moved nothing yet.
4. When the stock is physically picked up, **Dispatch** it.
5. When it arrives, **Receive** it.

> **Dispatch and Receive are separate acts, and a transfer is not
> finished until both have happened.** A dispatched transfer that is
> never received is stock on a trolley — the system says so, and the
> stock is still out of the source.

> **The quantity leaves on dispatch and arrives on receive.** The two
> halves are the same number, and the system writes both. If the goods
> arrive damaged or short, that is a **new** adjustment at the
> destination — not a change to the transfer.

---

## 5. When the network is down

This is expected. The shop's terminals keep working without the network.

### 5.1 What still works

- Selling, from the till.
- Dispensing.
- Reading what is already on the terminal.

### 5.2 What does not

- Anything that needs a **fresh** piece of information: the medicine
  catalogue as it is on the server, a customer's current balance, a new
  price.
- Sending a sale to the server.

### 5.3 What happens to a sale made offline

The sale sits in the terminal's **outbox** and is sent when the network
comes back. You do not have to do anything — it syncs itself.

Until it syncs:

- The receipt shows **"Pending sync — provisional receipt"** with a
  local reference.
- The invoice number is **not** final. The server assigns it after the
  sync.
- The stock is deducted on the terminal, and the server is told about it
  when the sync happens.

> **If the same medicine is sold on two terminals while the network is
> down**, the system allows a small over-sale rather than refusing the
> second sale — a customer standing at the counter is not going to be
> told "no" because another till has the stock. The system records the
> over-sale and flags it, and it is reconciled when the network returns.

### 5.4 Checking the sync

**Settings → Sync** shows:

- whether the terminal is online,
- how many sales are still waiting to be sent,
- any **conflicts** — two terminals changed the same thing.

A conflict is **not** resolved automatically. Your manager reviews it.
A conflict on a sale usually means the same medicine was sold on two
terminals; the system has already kept the money and flagged the stock.

### 5.5 When the network comes back

Nothing is required. Watch the pending count on **Settings → Sync** fall
to zero. If it does not fall within a few minutes, tell your manager.

---

## 6. Money and the register

### 6.1 The register

Each till has a **register**. It is opened at the start of a shift and
closed at the end.

- **Open register** — at the start of the shift, with the cash you are
  starting from.
- Every cash payment and every cash payout is recorded against the open
  register.
- **Close register** — at the end of the shift. The system counts what
  should be in the drawer and compares it with what you counted.

> **If the two do not match, do not adjust the figure to make them
> match.** Report the difference to your manager. A shortfall is a
> shortage and a surplus is a float — both are recorded either way, and
> the record is what lets the shop know which it is.

### 6.2 Expenses and other income

Recorded as **entries**, not edited. An expense entered in error is
**reversed** with a new entry that says so. The original stays on the
record.

### 6.3 The tenders the shop accepts

**Manager** and **Administrator**.

**Settings → Payment** lists the ways the shop takes money — Cash, Card,
Mobile Payment, Bank Transfer — and the switch beside each one says whether
the till is offering it today.

- A tender that is **switched off** disappears from the till. It is not
  deleted, and it is not lost: the sales that were paid with it still
  point at it.
- A tender that has already been used on a sale is **never deleted**. The
  sale's payment line points at it, and that line has to keep meaning
  something.
- The shop cannot switch off its **last** tender. A shop with no way to
  take money cannot open.

> **Switching a tender off is not the same as removing it.** If a tender
> comes back, the sales that used it are still there, and the numbers in
> the reports do not move.

### 6.4 The bank's account

**Manager** and **Administrator**.

**Settings → Payment** also holds the shop's own bank details — the
account customers pay into, and the account printed on the invoice. One
account is marked as the default; that is the one the invoice prints.

- **Retiring** an account hides it but keeps the record. The account
  number appears on paper that has already been handed to a customer, so
  the row has to survive to answer "which account was on that invoice?".
- The routing number and the branch are **optional** — a shop paid into a
  mobile wallet has neither.

> **Read the account number back against the bank's own paperwork before
> the first customer of the day.** A typo here sends a customer to the
> wrong account, and a dropped leading zero is a number that does not
> exist.

### 6.5 Who may do what with money

| | Cashier | Pharmacist | Inventory Clerk | Manager | Administrator |
|---|---|---|---|---|---|
| Take a payment | ✔ | ✔ | | ✔ | ✔ |
| Give a discount within the limit | ✔ | ✔ | | ✔ | ✔ |
| Give a discount above the limit | | | | ✔ | ✔ |
| Refund to cash a card payment | | | | ✔ | ✔ |
| Void a sale | ✔ | ✔ | | ✔ | ✔ |
| Open and close the register | ✔ | ✔ | | ✔ | ✔ |
| Record an expense | | | | ✔ | ✔ |

Your shop may have set these differently. If a button is missing, ask
your manager rather than borrowing somebody else's account.

---

## 7. Reports

**Manager** and **Administrator**, unless your shop has given you more.

| Report | What it is for |
|---|---|
| **Sales** | What was sold, when, and by whom. |
| **Purchases** | What was bought, from whom, and what it cost. |
| **Inventory** | What is in stock, at what value. |
| **Expiry** | What is about to expire. **Check it every week.** |
| **Profit and loss** | What the shop made and what it cost. |
| **Tax** | The tax collected, for the return. |
| **Customers** | Who owes what, and who is buying what. |

> **Revenue and outstanding balance are two different numbers** and they
> are reported side by side. A customer who bought on credit has
> increased the business's revenue and has **not** been paid. A report
> that added the two together would be wrong, and this one does not.

---

## 8. The devices

**Settings → Devices**. The shop's terminals, and what each may do.

| What the device says | What it means |
|---|---|
| **Pending approval** | It has been registered but nobody with authority has approved it. It cannot sell. |
| **Active** | It is approved and working. |
| **Revoked** | It has been taken out of service. It cannot sync, and the staff sessions on it have been ended. |
| **Offline: Not allowed** | It works normally, but it cannot sell while the network is down. |
| **Offline: Allowed** | It can sell while the network is down. Sales are held locally and synced later. |

### If a terminal is lost or stolen

Tell your manager **immediately**. They will **Revoke** it.

Revoking does three things:

1. The terminal is refused at the door — it cannot sync.
2. Its offline permission is turned off.
3. **Every staff session signed in on it is ended.** This is the part
   that matters: without it, whoever holds the terminal could keep
   selling with a session that is still valid.

> **Revoking cannot be undone.** The terminal has to be registered again,
> so that the revocation stays on the record. That is deliberate — a
> revocation you can quietly undo is not a revocation.

### If a device key was seen by somebody else

Tell your manager. They will **Rotate key**, which issues a new key and
kills the old one. The terminal keeps its approval; only the credential
changes.

> **Rotating the key is not the same as revoking.** It is the right
> answer for a key that was exposed — a screenshot, a support call — and
> the wrong answer for a lost terminal, because whoever holds the
> terminal can still present the old key until it is re-keyed in person.

---

## 9. The printer

### 9.1 Printing a receipt

After completing a sale, click **Print receipt**. The receipt comes out of
the printer the shop has set up for that terminal.

- **58 mm** — the narrow thermal roll. The lines are **stacked** — the
  medicine and its amount on one row, the batch and the quantity on the
  next — because 50 mm of paper cannot carry a four-column table.
- **80 mm** — the wider thermal roll. This is the usual one, and the
  lines are a table.
- **A4 / Letter** — a plain sheet, for a pharmacy that wants a full
  invoice.

The shop's choice is in **Settings → Invoice**, along with whether the
logo, the tax breakdown, the discount lines and the pharmacist's
signature are printed, and whether a receipt **prints by itself** once a
sale is posted.

> **Check the printer before the first customer of the day.** A receipt
> that does not print is a queue at the counter with no end.

### 9.2 If the receipt does not print

1. Is there paper?
2. Is the printer switched on, and is it the right printer?
3. Does the browser say the print dialog was **cancelled**? Some browsers
   ask before printing, and the dialog can be dismissed by accident.
4. Tell your manager. A receipt can be reprinted from the sale's page.

> **A reprinted receipt is marked as a reprint.** That is not a
> formality — the shop has to be able to tell the difference between a
> receipt a customer has and a receipt somebody printed twice.

### 9.3 Printing a report

Reports are printed on A4 or Letter. A report printed on a 58 mm roll is
unreadable, and the system will not offer it.

---

## 10. When something is wrong

### The screen says "Your session has expired"

Sign in again. Your work up to the last save is safe.

### The screen says "You do not have permission"

You have signed in, but the screen needs a right you do not hold. Tell
your manager. **Do not borrow somebody else's account** to get past it —
the record of who did what is the point.

### The screen says "The request could not be completed"

Check the terminal's network. If the network is fine and it still fails,
tell your manager and note the time — the manager can look at the audit
trail.

### A sale seems to have vanished

Look at **Settings → Sync**. A sale that was made offline is **pending**
until it syncs, and it is listed there. It is not lost.

### Everything is slow

The shop computer runs the database as well as the application. If the
computer is also running something else — a video call, a large
download, a backup that was started by hand — the till will be slow.
Tell your manager rather than closing things at random.

### You think a mistake was made in the stock

Do not adjust it to make it right. Tell your manager. **The record of
what happened is worth more than a tidy number**, and a stock adjustment
is a recorded, attributed action.

---

## 11. The words the system uses

| The word | What it means |
|---|---|
| **Provisional receipt** | A sale made offline. It is real and safe; it has not reached the server yet. |
| **Sync** | Sending what the terminal held to the server. |
| **Outbox** | The list of things the terminal is holding to send. |
| **Conflict** | Two terminals changed the same thing. A person resolves it. |
| **Void** | Undo a sale that was rung up by mistake, before it printed. |
| **Return** | Give back a completed sale. It is a **new** transaction. |
| **Reversal** | Undo a posted expense or income entry. The original stays. |
| **Batch** | A quantity of one medicine with one expiry date. |
| **FEFO** | First to expire, first out. The system picks the batch for you. |
| **Stock count** | Counting the shelves and recording what is actually there. It moves nothing until it is posted. |
| **Variance** | The signed difference between what was counted and what the system believed. Short and over are not the same. |
| **Transfer** | Moving stock from one place to another. It leaves on dispatch and arrives on receive. |
| **Dispatch / Receive** | The two acts of a transfer. The first takes the stock out of the source; the second puts it into the destination. |
| **Quotation** | A priced offer. Not a sale — it reserves no stock and posts nothing to the ledger. |
| **Convert to sale** | Turning an accepted quotation into a real sale, in one transaction. |
| **Batch override** | Selling a different batch than the one the system picked. Pharmacist or Manager, and it is recorded. |
| **Quarantine** | A batch that must not be sold — recalled, or under investigation. |
| **Register** | The cash drawer for a shift, and the record of what went through it. |
| **Device key** | The secret a terminal presents. Shown once. |
| **Revoke** | Take a terminal out of service, permanently. |

---

## 12. Who to ask

| The question | The person |
|---|---|
| "May I give this discount?" | The manager |
| "May I refund this to cash?" | The manager |
| "May I change this price?" | The manager |
| "May I see the clinical note?" | The pharmacist |
| "May I open offline selling on this terminal?" | The manager |
| "This terminal is lost." | The manager, **immediately** |
| "The stock does not match." | The manager or the inventory clerk |
| "Do I post the count or leave it as a draft?" | The manager or the inventory clerk |
| "The transfer was dispatched but never received." | The manager or the inventory clerk |
| "May I give this discount on a quotation?" | The manager |
| "I cannot sign in." | The manager |
| "The network is down." | The manager — but the till still works, so keep selling |

> **When in doubt, sell the medicine and ask afterwards.** A customer
> waiting at the counter is a customer who may go elsewhere. Every
> adjustment the manager makes afterwards is recorded; a sale not made is
> not recorded at all.
