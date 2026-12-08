"""The notification generator job.

```
python -m app.cli generate-notifications
```

The job turns the shop's state into the per-person inbox. It reads the
dashboard's own computation, so the inbox and the dashboard can never
disagree about what is low on stock or what is about to expire.

**The job runs from cron, not from the request path.** A notification
raised on every page load would be a notification raised many times a
day, and the inbox would be unreadable. The scheduler is kept out of
the API request path entirely (DEC-3), and the job sits on the same
cron entry as the prescription expiry job.

**Running it twice raises nothing the second time.** The dedupe key
stops the job repeating itself: the shop's state does not change
between two runs, so a batch that was expiring yesterday is still
expiring today. The second run finds the key already present and
writes nothing.

**A failure is a failure of the whole job, not of one alert.** The
transaction covers every notification the run wrote, so a run that
fails half-way leaves the inbox as it was rather than half-populated.
"""

import asyncio

from app.database.session import AsyncSessionLocal
from app.services import notification_service


async def generate_notifications() -> int:
    """Raise the notifications the shop's state calls for.

    Returns the number of notifications written. The transaction is
    committed here, because this command owns its own session — it is
    not called from a request.
    """
    async with AsyncSessionLocal() as session:
        generated = await notification_service.generate_notifications(session)
        written = await notification_service.publish_notifications(session, generated)
        await session.commit()

    print(f"{len(generated)} condition(s) found; {written} notification(s) written.")
    return written


def main() -> int:
    """The entry point."""
    count = asyncio.run(generate_notifications())
    return 0 if count >= 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
