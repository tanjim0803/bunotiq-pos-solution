"""The server-side business-number allocator.

Every business document number is minted here, never by the client
(data-dictionary §3.5). The offline client receives its number after sync.

The allocation takes a row lock (`SELECT ... FOR UPDATE`) so that two
terminals never mint the same number. The lock is what makes the sequence
safe under concurrency — without it, two concurrent reads of `next_value`
would hand out the same number to two different documents.

The number is minted **inside the transaction that creates the document**,
so a rolled-back document does not burn a number.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models.number_sequences import NumberSequence

#: The sequence key for the medicine SKU (`MED-{NNNN}`).
MEDICINE_SEQUENCE_KEY = "medicine"


async def _current_period(period_format: str) -> str:
    """The period segment for a sequence, given its period format.

    `'none'` has no period segment at all. `'year'` is `YYYY` and
    `'yearmonth'` is `YYYYMM`, both in UTC. The period is part of the
    number, so the sequence restarts when it changes.
    """
    if period_format == "none":
        return ""
    now = datetime.now(UTC)
    if period_format == "year":
        return now.strftime("%Y")
    if period_format == "yearmonth":
        return now.strftime("%Y%m")
    raise ApiError(
        "internal.error",
        f"Unknown number sequence period format {period_format!r}.",
    )


async def next_number(
    session: AsyncSession,
    sequence_key: str,
) -> str:
    """Mint the next number for a sequence.

    The sequence row is locked for the duration of the call, the value is
    allocated and the row is advanced. The caller must still commit the
    transaction.
    """
    result = await session.execute(
        select(NumberSequence)
        .where(NumberSequence.sequence_key == sequence_key)
        .with_for_update()
    )
    sequence = result.scalar_one_or_none()

    if sequence is None:
        raise ApiError(
            "internal.error",
            f"The number sequence {sequence_key!r} does not exist.",
            params={"sequence_key": sequence_key},
        )

    if not sequence.is_active:
        raise ApiError(
            "internal.error",
            f"The number sequence {sequence_key!r} is not active.",
            params={"sequence_key": sequence_key},
        )

    period = await _current_period(sequence.period_format)

    # A new period restarts the count.
    if period != sequence.period_key:
        sequence.period_key = period
        sequence.current_value = 0
        sequence.next_value = 1

    value = sequence.next_value
    sequence.current_value = value
    sequence.next_value = value + 1

    await session.flush()

    number = f"{sequence.prefix}{value:0{sequence.padding_width}d}"
    if sequence.period_format == "year" or sequence.period_format == "yearmonth":
        number = f"{sequence.prefix}{period}-{value:0{sequence.padding_width}d}"

    return number
