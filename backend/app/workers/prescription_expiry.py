"""The prescription expiry job.

```
python -m app.cli expire-prescriptions
```

A prescription is valid for a window. When the window closes, the record
is marked `expired` so that it **is visible** as expired — a prescription
that silently stopped being enforceable would look the same as one that
was never issued.

**The job never deletes a prescription.** A prescription is a clinical
record; deleting it would erase the evidence that it existed, and would
also erase the record of what was dispensed against it.

**The job is not the enforcement.** The dispense path checks the **date**,
not the status flag, so a shop whose nightly cron died still refuses to
dispense an expired prescription. The job and the enforcement share one
predicate — `prescription_service.is_expired` — so they cannot drift.

**The job runs from cron, not from the request path.** A single shop
computer with a nightly cron is the deployment-simple answer (DEC-3), and
it keeps a scheduler out of the API request path entirely.

**The audit row is System-attributed.** No member of staff did this, so
`actor_id` is null and `actor_role` is `'system'`.
"""

import asyncio

from app.database.session import AsyncSessionLocal
from app.services import prescription_service


async def expire_prescriptions() -> int:
    """Mark the prescriptions that have passed their validity.

    Returns the number of prescriptions marked. The transaction is
    committed here, because this command owns its own session — it is not
    called from a request.
    """
    async with AsyncSessionLocal() as session:
        expired = await prescription_service.expire_prescriptions(session)
        await session.commit()

    for prescription_id in expired:
        print(f"Expired prescription {prescription_id}")
    print(f"{len(expired)} prescription(s) expired.")
    return len(expired)


def main() -> int:
    """The entry point."""
    count = asyncio.run(expire_prescriptions())
    return 0 if count >= 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
