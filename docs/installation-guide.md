# BunotiQ Pharmacy POS — Installation Guide

**For:** the person setting up the shop computer, and the technician
supporting them.

**Scope:** a fresh installation on a **single shop computer**, with the
staff's tablets and terminals on the same LAN.

**Read this first if you are in a hurry:** §1 is the shape of the
installation, §4 is the installation itself, §7 is what to do when
something is wrong. Everything else is reference.

---

## 1. What you are building

One computer on the shop's LAN, running four things in Docker:

```
                    the shop's LAN
                          │
              ┌───────────┴───────────┐
              │   proxy (Caddy)       │  ← the only thing on the LAN
              │   TLS terminates here │
              └───┬───────────────┬───┘
                  │               │
        /api/*    │               │   everything else
                  ▼               ▼
            api (FastAPI)    frontend (Next.js)
                  │
                  ▼
            db (PostgreSQL)   ← not published to the LAN, ever
```

Three rules hold the whole thing together, and every step below exists to
keep one of them:

> **1. PostgreSQL is never reachable from the LAN.** Only the API talks to
> it, and it is on its own private Docker network.
>
> **2. The API is reachable only through the proxy.** It is published on
> loopback — `127.0.0.1:8000` — so nothing on the LAN can bypass the
> proxy's TLS and its checks.
>
> **3. The owner account is created by a command, on the machine, by the
> person who owns it.** No password is ever written into the source
> control, a migration, or a seed file.

### What you need before you start

| | |
|---|---|
| A shop computer | 4 CPU cores, 8 GB RAM, 100 GB free disk. Linux, macOS, or Windows with WSL2. |
| Docker Engine | 24 or later, with the Compose plugin (`docker compose version`). |
| The terminals' addresses | Each tablet and till needs a fixed DHCP reservation, or a static IP. |
| A hostname | Something like `pos.bunotiq.local` that every terminal can resolve. §5. |
| An hour | Most of it is waiting for a build. |

> **Check Docker before anything else.**
> ```bash
> docker compose version
> ```
> If that fails, install [Docker Desktop](https://docs.docker.com/desktop/)
> (Windows and macOS) or [Docker Engine](https://docs.docker.com/engine/install/)
> (Linux). Nothing in this guide works without it.

---

## 2. Getting the code

```bash
git clone <the repository's URL> bunotiq-pos-solution
cd bunotiq-pos-solution
```

You should see `backend/`, `frontend/`, `infra/` and `docs/`.

---

## 3. The three configuration files

The system is configured by **three** files. Each holds a different class
of thing, and the split is deliberate.

| File | Holds | Committed? |
|---|---|---|
| `backend/docker/.env` | The database password, the session secret, the backup key | **Never** |
| `infra/.env` | The shop's hostname | **Never** |
| `infra/Caddyfile` | The proxy's routes | **Never** |

Each has a committed `.example` beside it. Copy each one, then edit it.

### 3.1 `backend/docker/.env`

```bash
cp backend/docker/.env.example backend/docker/.env
```

Four values need generating. **Generate them; do not type them from
memory and do not use the placeholder.**

```bash
# The database password.
openssl rand -base64 32

# The session secret.
openssl rand -hex 32

# The backup encryption key.
openssl rand -base64 32
```

Put each into the matching variable in `backend/docker/.env`:

| Variable | What it guards |
|---|---|
| `POSTGRES_PASSWORD` | The database. |
| `SECRET` | The **session store**. Not a signing key — the sessions are opaque server-side tokens. |
| `BACKUP_ENCRYPTION_KEY` | The backup archives. **Not the same as `SECRET`.** |

> **Why the backup key is a different key.** `SECRET` is rotated
> whenever the operator wants to rotate it. If the archives were sealed
> with it, a routine rotation would make every generation ever taken
> unreadable. They are separate keys with separate lifecycles.

> **Keep a copy of `BACKUP_ENCRYPTION_KEY` off the shop computer.** A
> backup you cannot decrypt is the same as no backup at all. Write it
> down, put it in the shop's safe, and give a copy to whoever is
> responsible for the shop's records.

Then set:

```dotenv
CORS_ORIGINS=https://pos.bunotiq.local
```

`CORS_ORIGINS` must be the origin the **browser** sees. Because the
frontend calls the API with a relative path and the proxy routes it, the
browser's origin is the proxy's — so this is the proxy's address, with
`https://`, and **not** a port. If you change the hostname in §5, change
this too.

### 3.2 `infra/.env`

```bash
cp infra/.env.example infra/.env
```

One value:

```dotenv
SITE_ADDRESS=pos.bunotiq.local
```

This is the hostname Caddy obtains a certificate for. §5.

### 3.3 `infra/Caddyfile`

```bash
cp infra/Caddyfile.example infra/Caddyfile
```

One change: the site address at the top must match `SITE_ADDRESS`.

```caddyfile
pos.bunotiq.local {
```

---

## 4. Installing

### 4.1 Build and start

```bash
docker compose \
  --env-file backend/docker/.env \
  --env-file infra/.env \
  -f infra/compose.yaml \
  up -d --build
```

The first build takes several minutes: it installs Python 3.14 and Node 22
and compiles nothing, but it downloads a lot.

Watch it come up:

```bash
docker compose -f infra/compose.yaml ps
```

Four services, all `healthy`:

```
NAME              IMAGE                        STATUS
bunotiq-api       bunotiq-api                  Up (healthy)
bunotiq-db        postgres:16-alpine           Up (healthy)
bunotiq-frontend  bunotiq-frontend             Up (healthy)
bunotiq-proxy     caddy:2-alpine               Up (healthy)
```

### 4.2 Run the migrations

The application **does not** migrate itself. Migrations are a deliberate
step, so that a deployment is something you perform rather than something
that happens to you.

```bash
docker compose -f infra/compose.yaml exec api alembic upgrade head
```

Then prove the schema and the models agree:

```bash
docker compose -f infra/compose.yaml exec api alembic check
```

`alembic check` compares the ORM metadata against the migration history
and fails if the two have drifted. It should print *"No new upgrade
operations detected."*

### 4.3 Create the owner account

This is the only way an administrator is ever created. There is no
default password, and there is no seeded staff member.

```bash
docker compose -f infra/compose.yaml exec api \
  python -m app.cli create-owner \
  --email owner@your-pharmacy.test \
  --full-name "The Owner"
```

It prompts for the password twice. The password is never echoed, never
logged, and never stored in the clear.

> **If you are scripting it**, set `BUNOTIQ_OWNER_PASSWORD` in the
> environment rather than passing `--password` on the command line — a
> command line is visible in the process list.
>
> ```bash
> docker compose -f infra/compose.yaml exec \
>   -e BUNOTIQ_OWNER_PASSWORD='...' api \
>   python -m app.cli create-owner --email owner@your-pharmacy.test
> ```

The command is **idempotent**: run it twice and it reports the existing
owner and exits `0`. A **second** owner is refused — one owner is the
whole point of the owner bypass, which holds every permission.

The owner must change the password at first sign-in.

### 4.4 Check it

```bash
curl https://pos.bunotiq.local/api/v1/health
# {"status":"ok"}

curl https://pos.bunotiq.local/api/v1/readiness
# {"status":"ok","dependencies":{"database":"ok"}}
```

Then open `https://pos.bunotiq.local` in a browser on the LAN and sign in
as the owner.

If the browser shows a certificate warning, go to §5.2 — the hostname
has to resolve **and** the certificate has to match it.

> **There is no "create account" page, and there is no reset email.**
> The owner is the only account created at install time, and it is
> created by the command in §4.3. Every other account is created by a
> manager on the **Staff** screen. If the owner has to be reset, see
> `docs/operations-runbook.md` §6.8 — there is no SMTP server in the
> shop, so the reset token is collected by hand.

### 4.5 Set up the scheduled backup

The backup is not automatic until you schedule it. The entries are in
`backend/docker/backup/crontab.example`.

On the shop computer:

```bash
crontab -e
```

Copy the three entries from `crontab.example`, change the paths to your
own, and uncomment them. The three jobs are:

| Job | When | What it does |
|---|---|---|
| `backup` | 02:17 nightly | Takes an encrypted generation and applies the retention policy. |
| `verify-backup` | 03:17 nightly | Opens the newest generation and checks it against its manifest. |
| `restore-drill` | 03:23 on the 12th | Restores the newest generation into a **scratch** database and verifies it. Never touches the live database. |

**The 12th of the month matters.** A backup that has never been restored
is not a verified backup. The drill is what proves it.

### 4.6 Put a copy of the backups off the shop computer

A backup on the same disk as the thing it backs up is not a backup
against the loss of that disk.

In `backend/docker/.env`:

```dotenv
BACKUP_OFFSITE_ROOT=/mnt/usb-backups/bunotiq
```

Mount the USB disk (or point it at a synced folder) and make sure the
directory exists and is writable by the container's user (uid 10001).

**Leave it empty and the backup job warns that every generation lives on
this machine only.** That warning is deliberate — it is a gap to close,
not a default to accept.

### 4.7 Print the shop's first receipt

The pilot's first test is a real sale, on a real terminal, with a real
printer. §7 of the staff guide covers the flow; the printer setup is in
`docs/staff-guide.md` §9.

**Set the paper before the first sale.** Sign in as the owner and open
**Settings → Invoice**:

1. **Paper size** — `80 mm` for the usual thermal roll, `58 mm` for the
   narrow one, `A4` or `Letter` for a full invoice on a sheet. The four
   are **separate layouts**, not one layout scaled down: the 58 mm roll
   has 50 mm of printable width, so the lines are stacked there and
   tabulated at 80 mm and above.
2. **What is printed** — the logo, the tax breakdown, the discount lines
   and the pharmacist's signature. A receipt that prints the shop's logo
   as a black box is worse than one with no logo, so turn the logo on
   only once it has been seen to print.
3. **Auto-print** — when on, the receipt prints by itself as soon as the
   sale is posted. Turn it on when the printer is reliable and the till
   is unattended at the counter; leave it off while the printer is being
   set up, so a mistake does not fill a roll of paper.

Then, on the terminal itself:

4. Open the browser's print dialogue once and confirm the terminal's
   printer is the shop's receipt printer, with **no margins** and
   **no headers or footers**. The layout already sets the page size and
   the margin — the browser's own settings must not add to them, or the
   right-hand column of the receipt is clipped off the roll.
5. Print a test receipt and check the **whole** line: the medicine's
   name, the amount, and the total at the bottom. If the total is cut
   off, the browser's margins are still on.

> **A receipt that does not print is a queue at the counter with no
> end.** Test the printer before the first customer of the day.

---

## 5. The hostname

Caddy obtains a certificate for `SITE_ADDRESS`. For that to work, every
terminal has to resolve the name to the shop computer, and the
certificate has to match the name.

### 5.1 Making the name resolve

**Option A — a DNS record on the shop's router.** The cleanest. Add an
`A` record for `pos.bunotiq.local` pointing at the shop computer's LAN
address, and give the shop computer a fixed address.

**Option B — the hosts file on each terminal.** For a shop with two or
three terminals and no control over the router, this is the pragmatic
choice. On each Windows machine:

```
notepad %SystemRoot%\System32\drivers\etc\hosts
```

Add a line:

```
192.168.1.50   pos.bunotiq.local
```

`192.168.1.50` is the shop computer's address. On Linux and macOS the
file is `/etc/hosts`.

> **Do not use `localhost`.** A certificate for `localhost` is issued to
> nobody and the browser will refuse it.

### 5.2 If the certificate is not right

Caddy asks Let's Encrypt for the certificate the first time it sees the
name. Two things can go wrong:

- **The name does not resolve from the internet.** Caddy cannot obtain a
  certificate for a name it cannot look up. Check with
  `nslookup pos.bunotiq.local` from another machine on the LAN.
- **Port 80 is blocked**, so Caddy cannot answer the HTTP-01 challenge.
  Caddy falls back to the TLS-ALPN challenge on port 443. If both are
  blocked, the certificate will not be issued.

Look at what the proxy is doing:

```bash
docker compose -f infra/compose.yaml logs proxy
```

To try again after fixing the name:

```bash
docker compose -f infra/compose.yaml restart proxy
```

**If the shop has no DNS at all and no way to issue a certificate**, the
proxy can serve plain HTTP on port 80. Replace the site block in
`infra/Caddyfile` with:

```caddyfile
:80 {
	handle /api/* {
		reverse_proxy api:8000
	}
	handle {
		reverse_proxy frontend:3000
	}
}
```

Read `docs/security-review.md` §2.5 L-4 before you do: over plain HTTP
the session cookie is exposed on the wire, and the health endpoints are
open to anyone on the LAN.

---

## 6. Registering the terminals

The staff's tablets and tills become **registered devices**. This is what
lets them trade while the network is down, and it is what makes a lost
terminal revocable.

For each terminal:

1. Sign in to the POS on that terminal.
2. From the Administrator's or a Manager's account, open
   **Settings → Devices**.
3. **Register device.** Give the terminal a name the staff will recognise
   — *"Till 01 — Front Counter"* — and pick its type.
4. The **device key** is shown once, in a dialog that will not let you
   close it until you have ticked *"I have written this key down"*.
   Copy it down. It is never shown again — the server keeps only a hash.
5. The device is created `pending`. It cannot trade until it is approved.
6. Find the device in the list and **Approve**.
7. **Allow offline** if the terminal should be able to trade without the
   network.

> **A device that is registered but not approved is inert.** It can be
> seen but it cannot sync and it cannot sell. This is the state a newly
> registered terminal should be in until somebody with authority says
> otherwise.

The device key is pasted into the terminal's local storage. If it is lost,
the terminal has to be registered again.

---

## 7. When something is wrong

Start here.

```bash
docker compose -f infra/compose.yaml ps
docker compose -f infra/compose.yaml logs --tail 100
```

### The site does not open

| Symptom | Likely cause | Fix |
|---|---|---|
| `Connection refused` on port 443 | The proxy is not running | `docker compose -f infra/compose.yaml up -d proxy` |
| The certificate warning | The name does not resolve, or does not match | §5.2 |
| `502 Bad Gateway` | The frontend or the API is not healthy | `docker compose -f infra/compose.yaml ps` — look for a service that is `unhealthy` |
| The page loads but the API calls fail | `CORS_ORIGINS` does not match the browser's origin | §3.1 |

### The API will not start

The usual cause is a missing or wrong setting. The settings are read
from the environment, and **a missing secret is a startup error, not a
silent fallback**.

```bash
docker compose -f infra/compose.yaml logs api | tail -50
```

### The database will not start

```bash
docker compose -f infra/compose.yaml logs db | tail -50
```

If it says the password is wrong: `POSTGRES_PASSWORD` only applies the
**first** time the volume is created. Changing it afterwards does not
change the existing role. To change it on an existing installation, run
`ALTER ROLE postgres WITH PASSWORD '...'` inside the container.

### Sign-in fails

- **"Too many attempts"** — the lockout. It clears after 15 minutes.
- **"Your account is not active"** — the staff member is disabled.
- **A `403` with `auth.csrf_failed`** — the browser is not sending the
  CSRF token. This is a clock problem: the cookie and the header have to
  match. Clear the site's cookies and sign in again.

### The till is offline

Check, in order:

1. `docker compose -f infra/compose.yaml ps` — is the API healthy?
2. Is the terminal's device **approved**? An unapproved device cannot
   sync.
3. Was the device **revoked**? A revoked device's sessions are killed and
   it is refused at the door. It has to be registered again.
4. Is the terminal's network up? `ping pos.bunotiq.local` from it.

> **A sale made while offline is not lost.** It sits in the terminal's
> outbox and is pushed when the network returns. The receipt shows a
> **provisional** number; the real invoice number is assigned by the
> server after the sync. §5 of the staff guide covers this.

### The database has run out of disk

```bash
docker system df
docker image prune -a      # safe: only unused images
```

The backup generations are bounded by **both** a count and an age, so
they cannot fill the disk on their own.

---

## 8. What is where

| Path | What it is |
|---|---|
| `backend/docker/compose.yaml` | The API and the database, on their own network. |
| `infra/compose.yaml` | The whole stack: proxy, frontend, and the two above. |
| `infra/Caddyfile` | The proxy's routes. The only place TLS is terminated. |
| `backend/docker/backup/` | `backup.sh`, `restore.sh`, and the cron entries. |
| `docs/operations-runbook.md` | Day-to-day operations: backups, upgrades, incidents. |
| `docs/staff-guide.md` | For the shop's staff — the till, the dispensary, the reports. |
| `docs/security-review.md` | The Phase 8 security review and its findings. |
| `docs/pilot-deployment.md` | The pilot plan: what is checked, in what order, by whom. |

---

## 9. Checklist

Use this on the day. Tick it.

**Before the shop opens**

- [ ] `docker compose version` works
- [ ] `backend/docker/.env` exists, and `SECRET`, `POSTGRES_PASSWORD` and `BACKUP_ENCRYPTION_KEY` are **generated**, not placeholders
- [ ] A copy of `BACKUP_ENCRYPTION_KEY` is **off the shop computer**
- [ ] `CORS_ORIGINS` names the proxy's origin exactly
- [ ] `infra/.env` names the shop's hostname
- [ ] `infra/Caddyfile` names the same hostname
- [ ] Every terminal resolves the hostname, and the browser shows a padlock
- [ ] `alembic upgrade head` ran, and `alembic check` says the models agree
- [ ] The owner account exists, and its password has been changed from the one typed at the prompt
- [ ] `GET /api/v1/health` returns `{"status":"ok"}`
- [ ] `GET /api/v1/readiness` reports the database `ok`
- [ ] The backup cron entries are installed and **not** commented out
- [ ] `BACKUP_OFFSITE_ROOT` points at a disk that is **not** the shop computer
- [ ] `python -m app.cli backup` ran once, by hand, and produced a generation
- [ ] `python -m app.cli verify-backup` says the generation is intact
- [ ] `python -m app.cli restore-drill` **passed**, end to end
- [ ] Every terminal is registered, approved, and has its device key recorded
- [ ] A real sale was rung up, printed, and the totals matched
- [ ] The receipt's invoice number matched the invoice list

**Every week, for the first month**

- [ ] `python -m app.cli verify-backup` passed
- [ ] A generation exists **off** the shop computer
- [ ] The off-machine copy is somewhere the shop computer cannot reach

**Every month**

- [ ] The restore drill passed and its output was read
- [ ] The staff member whose password was used on the terminal was changed if it was shared
