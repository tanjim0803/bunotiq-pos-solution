# BunotiQ Pharmacy POS — Operations Runbook

**For:** the person who looks after the shop computer. The owner, the
manager, or the technician.

**Scope:** the things that happen **after** the installation. Backups,
upgrades, incidents, and the routine checks.

> **The rule this runbook exists to keep.** A pharmacy's records — the
> patients' prescriptions, the sales, the stock — are the shop's most
> valuable and least replaceable thing. Everything below is in service of
> one sentence: *the shop can always open tomorrow, and it can always go
> back to where it was.*

**Contents:** §1 the daily shape · §2 backups · §3 the restore drill ·
§4 upgrades · §5 rollback · §6 incidents · §7 routine checks · §8 what
is where

---

## 1. The daily shape

| | When | What |
|---|---|---|
| Backup | 02:17 nightly | An encrypted generation, and the old ones pruned. |
| Verify | 03:17 nightly | The newest generation still opens with the key. |
| Restore drill | 03:23 on the 12th | The newest generation restores into a scratch database and passes its checks. |
| Read the drill's output | The 13th | **A drill whose output nobody read is not a drill.** |

Everything else in this runbook is a thing that happens **because** one
of these four did not work.

### The first thing to know

```bash
cd /path/to/bunotiq-pos-solution

docker compose \
  --env-file backend/docker/.env \
  --env-file infra/.env \
  -f infra/compose.yaml ps
```

Four services, all `healthy`. If one is not, §6.

---

## 2. Backups

### 2.1 What one backup is

A **generation** is a single sealed archive containing:

- the PostgreSQL dump, in custom format,
- the manifest — the schema version, the row counts, and the checksums,
- the attachment bytes.

It is **encrypted** with `BACKUP_ENCRYPTION_KEY` before it touches the
disk. The plaintext archive exists only in memory. There is no window in
which an unencrypted copy of the pharmacy's records is on the disk.

> **Why the key is not `SECRET`.** `SECRET` guards the session store and
> is rotated whenever the operator chooses. If the archives were sealed
> with it, a routine rotation would make every generation ever taken
> unreadable. They are separate keys with separate lifecycles, and the
> backup key is the one that must outlive the shop.

### 2.2 Taking one by hand

```bash
docker compose -f infra/compose.yaml exec api python -m app.cli backup
```

It prints what it did:

```
Dumping the database…
Sealing the generation…
Backup written: /app/backups/bunotiq-20261207-021700.tar.enc
  2,411,904 bytes of database, 14 attachment file(s), schema 0011
  pruned bunotiq-20261130-021700.tar.enc
  copied off-site to /mnt/usb-backups/bunotiq/bunotiq-20261207-021700.tar.enc
```

**Read the output.** Three lines matter:

- `WARNING: no off-site destination is configured` — every generation
  lives on this machine only. That is not a backup against the loss of
  this machine. Fix `BACKUP_OFFSITE_ROOT`.
- `pruned …` — normal. The retention policy is working.
- `already exists. Refusing to overwrite a generation.` — the run was
  **refused**, and no backup was taken. This happens when two runs land
  in the same second. It is safe: the existing generation is intact.

### 2.3 The retention policy

A generation is removed when it is beyond the **newest 7** *or* older
than **30 days**. Whichever limit is passed first wins.

Both are in `backend/docker/.env`:

```dotenv
BACKUP_RETENTION_COUNT=7
BACKUP_RETENTION_DAYS=30
```

Seven nightly generations is a week of history — enough to survive "the
disk died". Thirty days is enough to notice a slow problem before it
becomes an emergency.

> **Unbounded backups fill the disk, and a full disk takes the till
> down.** Do not raise the count without watching the free space.

### 2.4 The off-machine copy

A backup on the same disk as the thing it backs up is not a backup.

```dotenv
BACKUP_OFFSITE_ROOT=/mnt/usb-backups/bunotiq
```

Point it at a mounted USB disk, a network share, or a synced folder.

**Check the copy, do not just make it.** A copy that failed silently for
three weeks is worse than no copy, because it looks like a plan.

```bash
ls -lh /mnt/usb-backups/bunotiq/
```

The newest file should be from last night.

### 2.5 Verifying

```bash
docker compose -f infra/compose.yaml exec api python -m app.cli verify-backup
```

This opens the newest generation and checks it against its own manifest.
It proves the key still works and that the newest generation is intact.
It is **not** a restore — see §3.

---

## 3. The restore drill

### 3.1 Why it exists

> "A backup that has never been restored is not a verified backup."

The drill is the only thing that proves the generations can actually be
restored. It restores the newest generation into a **scratch database**
and checks the result — the row counts against the manifest, the schema
version, the audit trail's hash chain, and the rows a login depends on.

**It never touches the live database.** That is the point: the drill has
to be safe enough to run on a schedule.

### 3.2 Running it

```bash
docker compose -f infra/compose.yaml exec api python -m app.cli restore-drill
```

```
[PASS] generations_exist: 7 generation(s) present.
[PASS] scratch_database: the scratch database was created.
[PASS] schema_version: the restored schema is 0011.
[PASS] row_counts: every checked table matches the manifest.
[PASS] audit_chain: the audit trail's hash chain verifies.
[PASS] login_rows: the rows a login depends on are present.
Restore drill passed against bunotiq-20261207-021700.tar.enc.
```

**Every check is named.** A failure says *which* check failed, not just
that something did:

```
[FAIL] row_counts: 'sale_items' holds 41 rows; the manifest says 42.
```

### 3.3 When it fails

| What failed | What it means | What to do |
|---|---|---|
| `generations_exist` | There is no backup | Take one by hand (§2.2). If that fails, the database is unreachable — §6.2 |
| `scratch_database` | The drill could not create its scratch database | Check the `db` service's health, and the free disk space |
| `schema_version` | The generation was taken on a different schema version than the current one | Usually fine after an upgrade — the drill restores into the current schema. Read the message |
| `row_counts` | The restored data does not match the manifest | **Treat this as a serious incident.** Do not delete anything. §6.4 |
| `audit_chain` | The audit trail does not verify in the restored copy | The generation may be damaged. Take a fresh backup and investigate |
| `login_rows` | The staff rows did not restore | The generation is too old, or damaged |

> **Keep the scratch database** when you are investigating:
> ```bash
> docker compose -f infra/compose.yaml exec api \
>   python -m app.cli restore-drill --keep-scratch
> ```
> It is left in place for you to look at, and the drill drops it on the
> next run.

### 3.4 The schedule

The drill runs on the **12th** of the month, not nightly: it restores a
whole database, and doing that every night costs more than it is worth.
The **nightly** check is `verify-backup`, which is cheap.

> **Read the drill's output on the 13th.** A drill whose output nobody
> read is a drill that failed and nobody knows.

---

## 4. Upgrades

### 4.1 The shape of an upgrade

An upgrade is **four steps, in this order**, and the order is the whole
point:

1. **Take a backup.** Before anything else. Always.
2. **Stop the terminals** from taking new sales.
3. **Apply the migration.** A controlled step, not something that
   happens when the container restarts.
4. **Bring the new version up**, then check it.

> **A breaking upgrade is never applied while a terminal has
> unsynchronised sales.** The terminals keep their own outbox; the
> upgrade waits until they are empty.

### 4.2 The one command

The script does all four steps, in that order, and **stops at the first
failure**:

```bash
cd /path/to/bunotiq-pos-solution
./infra/deploy.sh
```

It takes the backup, builds the images, runs the migrations, restarts
the API, and waits for the readiness probe to answer before it says the
upgrade completed.

Two options:

```bash
./infra/deploy.sh --check-only    # report the versions, change nothing
./infra/deploy.sh --no-backup     # only when a recent generation exists
```

> **`--no-backup` is a decision, not a convenience.** A backup that
> fails stops the upgrade before anything is changed. Passing
> `--no-backup` says you already have one — make sure you do.

The steps below are what the script does, written out, for when the
script cannot run — a machine without Docker, or a change that needs
doing by hand.

### 4.3 Before you start

```bash
# 1. Is everything synced?
docker compose -f infra/compose.yaml logs api | grep -i "pending" | tail -5
```

Ask each terminal, on **Settings → Sync**, whether the pending count is
zero. If any terminal has pending sales, wait.

```bash
# 2. Take a backup, and check that it worked.
docker compose -f infra/compose.yaml exec api python -m app.cli backup
docker compose -f infra/compose.yaml exec api python -m app.cli verify-backup
```

**Do not proceed without a verified backup.** §5 is the rollback, and it
needs something to roll back to.

```bash
# 3. Find out what is changing.
cd backend
git log --oneline <the-version-you-are-on>..HEAD
```

Read the migration files in that range:

```bash
ls backend/alembic/versions/ | tail -5
```

```bash
# 4. Check the versions agree, before anything is changed.
docker compose -f infra/compose.yaml exec api python -m app.cli check-schema
```

This prints the application version and the schema version side by
side. It exits non-zero when they do not match, and it says **which way
round** they are wrong:

- *The database is behind* → run the migrations.
- *The database is ahead* → the last upgrade did not finish. **Roll the
  application back** (§5), do not migrate forward into a schema this
  build has never seen.

### 4.4 The upgrade, by hand

```bash
# Pull the new code.
cd /path/to/bunotiq-pos-solution
git pull

# Rebuild the images.
docker compose \
  --env-file backend/docker/.env \
  --env-file infra/.env \
  -f infra/compose.yaml build

# Stop the API so nothing writes while the schema moves.
docker compose -f infra/compose.yaml stop api

# Apply the migration.
docker compose -f infra/compose.yaml run --rm api alembic upgrade head

# Prove the models and the migrations agree.
docker compose -f infra/compose.yaml run --rm api alembic check

# Bring everything up.
docker compose -f infra/compose.yaml up -d
```

### 4.5 Checking the upgrade

```bash
docker compose -f infra/compose.yaml ps
```

All four services `healthy`.

```bash
curl https://pos.bunotiq.local/api/v1/health
curl https://pos.bunotiq.local/api/v1/readiness
```

`/health` says the process is up. `/readiness` says it is **serving** —
it returns `503` when the database is unreachable, and also when the
schema does not match the running code.

The version, for the operator, is a signed-in endpoint rather than a
public one:

```bash
docker compose -f infra/compose.yaml exec api python -m app.cli check-schema
```

Then, in the browser:

- [ ] The site loads.
- [ ] You can sign in.
- [ ] The dashboard loads.
- [ ] A sale can be rung up — **and then voided**, so you are not
      leaving test sales in the shop's books.
- [ ] A report loads.
- [ ] The terminals' **Settings → Sync** shows zero pending.

> **A sale you ring up to test the upgrade is a real sale.** Void it
> through the sale's own page, so that the void is recorded against it.

### 4.6 The migration round-trip

The CI runs the migration both ways. You can do the same against a
scratch database before the real upgrade:

```bash
cd backend
./.venv/Scripts/python.exe -m scripts.check_migration_roundtrip
```

On Linux:

```bash
cd backend
python -m scripts.check_migration_roundtrip
```

It upgrades from base, downgrades back to base, and upgrades again, in a
scratch database. It never touches the live one.

---

## 5. Rollback

### 5.1 When

Roll back when the upgrade **broke something the shop needs** and the
fix is not faster than the rollback.

- The site will not load.
- The sign-in is broken.
- A sale cannot be completed.
- The terminals cannot sync.

**Do not roll back for a cosmetic problem.** A misaligned button is not
an emergency; a till that will not take money is.

### 5.2 How

**First, ask whether a rollback is even possible.** It depends on
whether the schema has moved past what the old code can read:

```bash
docker compose -f infra/compose.yaml exec api python -m app.cli check-schema
```

- *The schema matches this build* → the database has not moved. A
  rollback is a plain code swap.
- *The database is ahead of the application* → **a rollback is not
  possible.** The old code cannot read the new schema. The way back is
  to **restore the backup** — §5.4 — which loses everything sold since
  that backup was taken.
- *The database is behind* → the migration never ran. Fix the
  migration and upgrade again (§4); there is nothing to roll back to.

The command refuses a rollback it cannot do safely, and says which of
these three situations you are in:

```bash
docker compose -f infra/compose.yaml exec api \
  python -m app.cli rollback \
    --to-version <the-previous-version> \
    --confirm "roll back the application"
```

> **The confirmation phrase is required.** It is not a formality: this
> replaces the application the shop is using, on the live till.

### 5.3 The rollback, by hand

When a rollback is possible, the database is the thing that cannot be
simply swapped.

```bash
# 1. Stop the API.
docker compose -f infra/compose.yaml stop api

# 2. Go back to the previous code.
cd /path/to/bunotiq-pos-solution
git checkout <the-previous-tag-or-commit>

# 3. Downgrade the schema, to the revision the previous code expects.
docker compose -f infra/compose.yaml run --rm api alembic downgrade <revision>

# 4. Rebuild and start.
docker compose \
  --env-file backend/docker/.env \
  --env-file infra/.env \
  -f infra/compose.yaml up -d --build

# 5. Check that the versions agree again.
docker compose -f infra/compose.yaml exec api python -m app.cli check-schema
```

> **Downgrading a migration is not always possible.** A migration that
> drops a column cannot put it back. When that is the case, the
> rollback is **restoring the backup** — §5.4 — and it is a bigger
> operation. This is why the backup comes first.

> **A rollback that downgrades the schema may not be backward-safe.**
> If the downgrade drops a column that the shop has data in, the data
> in it goes. Take a fresh backup *before* the downgrade, not the one
> from before the upgrade — the shop may have sold since.

### 5.4 Restoring the live database

This is a **deliberate, separate act**. It replaces the shop's records
with a copy from an earlier point, and **everything sold since that
backup is gone**.

Only do it when the database itself is damaged, and only with the
owner's agreement.

```bash
# 1. Stop everything. The database must not be written to.
docker compose -f infra/compose.yaml stop api
docker compose -f infra/compose.yaml stop frontend
docker compose -f infra/compose.yaml stop proxy

# 2. Find the generation to restore.
docker compose -f infra/compose.yaml run --rm api ls -lh /app/backups

# 3. Restore it over the live database.
docker compose -f infra/compose.yaml run --rm api \
  python -m app.cli restore \
    --generation /app/backups/<the-file>.bunotiqbak \
    --confirm "restore the live database"
```

The `--confirm` phrase is **required**. It is not a formality: the
command replaces the pharmacy's records, and it says so out loud — it
prints how many sales and prescriptions are in the shop's books now and
how many are in the generation, so the difference is visible before it
happens.

The command also does two things for you:

- It **verifies the generation before it writes anything.** A generation
  that will not open, or whose contents were altered after it was
  sealed, is refused — the live database is not touched.
- It **takes a safety generation first**, into `backups/pre-restore/`.
  The state being replaced is itself recoverable, so restoring the wrong
  generation is not the end of the road. The path of that safety
  generation is printed at the end of the run.

Then bring the stack up and check it as in §4.5.

> **Before you restore, write down what was sold after the backup.**
> Those sales are about to disappear from the system, and the shop needs
> to know.
>
> **To undo a restore**, restore the safety generation from
> `backups/pre-restore/` in the same way. It is not pruned by the
> retention policy, so it is still there.

### 5.5 After a rollback

- [ ] The site loads and a sign-in works.
- [ ] The terminals are synced, and no terminal is holding pending sales
      from before the rollback.
- [ ] The stock is right — the rollback restored the stock as it was at
      the backup, not as it is now.
- [ ] The audit trail still verifies.

---

## 6. Incidents

### 6.1 The site is down

```bash
docker compose -f infra/compose.yaml ps
docker compose -f infra/compose.yaml logs --tail 100
```

| The symptom | The cause | The fix |
|---|---|---|
| One service is `unhealthy` | That service | `docker compose -f infra/compose.yaml logs <service>` |
| `proxy` is restarting | The Caddyfile has an error | `docker compose -f infra/compose.yaml logs proxy` — then `docker compose -f infra/compose.yaml restart proxy` |
| The certificate is wrong | The hostname changed, or DNS moved | `docs/installation-guide.md` §5.2 |
| Every service is restarting | The `.env` is missing a secret | `docker compose -f infra/compose.yaml logs api` |

### 6.2 The database is down

```bash
docker compose -f infra/compose.yaml logs db --tail 50
```

| The message | What it means |
|---|---|
| `password authentication failed` | `POSTGRES_PASSWORD` does not match the existing role. It only applies on the **first** run — changing it afterwards changes nothing. |
| `could not bind` / `address already in use` | Another PostgreSQL is running on the machine |
| `no space left on device` | The disk is full. §6.5 |
| `database system is starting up` | Not an error. Wait ten seconds. |

**The till keeps working.** The terminals trade offline. See §6.6.

### 6.3 A terminal cannot sync

1. Is the API healthy? `docker compose -f infra/compose.yaml ps`
2. Is the terminal's device **approved**? An unapproved device is
   refused.
3. Was it **revoked**? A revoked device has to be registered again.
4. Is the terminal's network up? `ping pos.bunotiq.local` from it.
5. Is the terminal's clock right? A wrong clock breaks the CSRF token
   check, and the symptom reads like a permissions problem.

### 6.4 The audit trail does not verify

```bash
docker compose -f infra/compose.yaml exec api \
  curl -s https://pos.bunotiq.local/api/v1/audit-logs/verify
```

Or, from a browser, **Audit Logs → Verify**.

> **A failed verification is a serious matter.** The hash chain is what
> proves the trail was not edited. A failure means either that the chain
> was **rebuilt** (which is recorded as `audit.chain_rebuilt`, and is
> legitimate) or that something changed the rows directly.
>
> **Do not rebuild the chain to make the message go away.** Rebuilding
> it is a legitimate operation, and it is recorded — but rebuilding it
> over an unexplained failure **destroys the evidence of the failure**.
> Read the audit trail first, find out what changed, and then decide.

If the chain was rebuilt legitimately, the trail carries a row saying so,
naming the operator and the reason.

### 6.5 The disk is full

```bash
docker system df
docker image prune -a          # safe: only unused images
docker builder prune          # safe: only the build cache
```

Check the backups first:

```bash
docker compose -f infra/compose.yaml exec api ls -lh /app/backups
```

The retention policy bounds the generations, so they cannot be the
problem unless the policy has been changed.

### 6.6 The network is down and the shop needs to trade

**This is what the offline mode is for, and it works.**

- The terminals keep selling.
- Each sale gets a **provisional receipt** with a local reference.
- The sales are pushed when the network comes back.

Nothing has to be done by hand. Watch **Settings → Sync** on a terminal
until the pending count reaches zero.

> **Do not tell a terminal to clear its local data** because the network
> is down. That throws away sales that have not reached the server.

### 6.7 Somebody has been locked out

The lockout is 15 minutes and it is keyed on the identifier, so a
colleague who forgets their password five times locks **their own**
account — not the owner's.

```bash
# Mint a reset token for a staff member.
docker compose -f infra/compose.yaml exec api \
  python -m app.cli issue-reset-token <email-or-username>
```

The token is printed **once** and expires in 30 minutes.

**There is no email in this system.** The shop computer is on the
shop's own LAN and there is no SMTP server to talk to, so the token is
collected by hand. Give it to the staff member; they press **Forgot
password** on the sign-in screen, type their email address, and paste
the token in.

> **Never reset the owner's password with this while the shop is
> closed.** The owner account is the shop's way back in when everything
> else is locked, and its password is deliberately not something a
> routine reset should touch.

### 6.8 The owner account is locked out and nobody can sign in

The lockout **never** applies to the owner account on a local install —
that is deliberate. If the owner is locked out, something else is wrong:

```bash
docker compose -f infra/compose.yaml exec api \
  python -m app.cli create-owner --email owner@your-pharmacy.test
```

The command is idempotent: it reports the existing owner and exits `0`.

---

## 7. Routine checks

### Every day

- [ ] The four services are `healthy`.
- [ ] The backup log has no error in it.
- [ ] There is a generation on the **off-machine** disk.

### Every week

- [ ] The **Expiry** report has been read.
- [ ] The **off-machine** copy is somewhere the shop computer cannot
      reach.
- [ ] The terminals' pending counts are zero.

### Every month

- [ ] The restore drill **passed**, and its output was **read**.
- [ ] `verify-backup` passed.
- [ ] The audit trail verifies.
- [ ] The staff accounts are still correct — a member who has left has
      been disabled, and their password is not still on a sticky note.
- [ ] The devices list is right: a terminal that has been retired is
      revoked, not left "active" forever.

### Every quarter

- [ ] `BACKUP_ENCRYPTION_KEY` is still recorded **off** the shop
      computer, and the copy is readable.
- [ ] The `SECRET` is still backed up in the shop's safe.
- [ ] A **restore into a clean installation** has been done at least
      once — not a drill, but the whole thing on a different machine.
      This is the only way to know that the backup key alone is enough.

---

## 8. What is where

| Path | What it is |
|---|---|
| `backend/docker/.env` | The database password, the session secret, the backup key |
| `infra/.env` | The shop's hostname |
| `infra/Caddyfile` | The proxy's routes |
| `backend/docker/backup/` | `backup.sh`, `restore.sh`, the cron entries |
| `backend/docker/backups/` | The generations (in a Docker volume) |
| `backend/alembic/versions/` | The migrations |
| `backend/app/cli.py` | The administrative commands |
| `docs/installation-guide.md` | Installing from scratch |
| `docs/staff-guide.md` | For the shop's staff |
| `docs/security-review.md` | The Phase 8 security review |
| `docs/pilot-deployment.md` | The pilot plan |

### The commands, in one place

```bash
# Create the owner (idempotent).
python -m app.cli create-owner --email <email>

# Fill a development database with a demo pharmacy — staff, catalogue,
# stock, customers, purchases, sales, prescriptions and finance.
# Development only: it refuses to run when APP_ENV=production.
python -m app.cli seed-demo

# Mint a password-reset token.
python -m app.cli issue-reset-token <identifier>

# Take a backup.
python -m app.cli backup

# Check the newest generation against its manifest.
python -m app.cli verify-backup

# Restore the newest generation into a scratch database and check it.
python -m app.cli restore-drill

# Restore a generation over the LIVE database. Destructive, and it
# asks for a confirmation phrase.
python -m app.cli restore --generation <file> --confirm "restore the live database"

# Mark the expired prescriptions.
python -m app.cli expire-prescriptions
```

Each of these is run inside the container:

```bash
docker compose -f infra/compose.yaml exec api python -m app.cli backup
```
