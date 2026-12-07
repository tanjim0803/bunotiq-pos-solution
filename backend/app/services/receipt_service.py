"""The receipt's payload — built from the server's own figures.

**This is the service that makes the receipt trustworthy.** Spec §5.9:
*"Renders from the server's returned values, never from local cart
state."* Everything here is read back from the database after the sale
was posted, so the receipt cannot disagree with the ledger:

- the line totals are the ones the sale was posted with,
- the discount is the one that was applied,
- the tax is the one that was charged,
- the grand total is the one the sale carries,
- the tenders are the ones that were recorded.

The shop's identity — the name, the address, the logo — comes from the
same rows the till and the dashboard read, so there is one answer to
"what is this shop called".

**The paper size and the toggles come from `business_settings`**, not
from the client. A client that asked for `a4` on an 80 mm roll would
get a document that does not fit its paper, and a client that turned the
tax breakdown off would be hiding the tax from the customer. Both are
the shop's decision, and the shop's decision is kept on the server.

**The receipt is read-only.** Nothing here writes. A receipt is a view
of a sale that already happened.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.business_settings import BusinessSettings
from app.models.pharmacy_profile import PharmacyProfile
from app.models.sales import Sale
from app.schemas.receipt import (
    ReceiptItem,
    ReceiptPayload,
    ReceiptPayment,
    ReceiptShop,
)
from app.services import sale_service
from app.services.pricing_service import money_str, percent_str, quantity_str, rate_str


#: The receipt's shop identity, read from the two single-row tables.
async def _load_shop(session: AsyncSession) -> ReceiptShop:
    """Who the receipt is from.

    The pharmacy profile carries the identity — the name, the address,
    the phone, the licence number, the logo and the signature. The
    business settings carry the shop's own name, which is the one the
    operator changes from the settings screen.

    **The profile is optional.** A fresh installation has the row
    seeded, but a receipt that fails to print because an optional row
    is missing would be worse than a receipt with a shorter header.
    """
    settings = (
        await session.execute(select(BusinessSettings).limit(1))
    ).scalar_one_or_none()
    profile = (
        await session.execute(select(PharmacyProfile).limit(1))
    ).scalar_one_or_none()

    name = settings.business_name if settings is not None else ""
    if profile is not None and profile.pharmacy_name:
        # The profile is the pharmacy's registered name; the business
        # settings' name is what the operator has chosen to print. The
        # operator's choice wins, because they changed it deliberately.
        name = name or profile.pharmacy_name

    address = None
    if profile is not None:
        parts = [
            profile.address_line1,
            profile.address_line2,
            profile.area,
            profile.city,
            profile.postal_code,
        ]
        address = ", ".join(part for part in parts if part) or None

    return ReceiptShop(
        name=name or "Pharmacy",
        address=address,
        phone=profile.phone if profile is not None else None,
        email=profile.email if profile is not None else None,
        license_number=profile.license_number if profile is not None else None,
        logo_url=profile.logo_url if profile is not None else None,
        signature_url=(profile.owner_signature_url if profile is not None else None),
    )


async def build_receipt(
    session: AsyncSession,
    sale: Sale,
    *,
    is_reprint: bool = False,
) -> ReceiptPayload:
    """The payload a receipt renders from.

    `is_reprint` marks the receipt as a reprint. The staff guide is
    explicit that a reprinted receipt has to be distinguishable from a
    first one, because the shop has to be able to tell the difference
    between a receipt a customer has and a receipt somebody printed
    twice.
    """
    settings = (await session.execute(select(BusinessSettings).limit(1))).scalar_one()

    items = await sale_service.list_sale_items(session, sale.id)
    payments = await sale_service.list_sale_payments(session, sale.id)

    customer_name: str | None = None
    customer_code: str | None = None
    if sale.customer_id is not None:
        from app.models.customers import Customer

        customer = (
            await session.execute(
                select(Customer).where(Customer.id == sale.customer_id)
            )
        ).scalar_one_or_none()
        if customer is not None:
            customer_name = customer.name
            customer_code = customer.customer_code

    location = await sale_service.get_location(session, sale.location_id)
    location_name = location.name if location is not None else ""

    receipt_items = [
        ReceiptItem(
            medicine_name=item.medicine_name_snapshot,
            generic_name=item.generic_name_snapshot,
            batch_number=item.batch_number_snapshot,
            expiry_date=item.expiry_date_snapshot.isoformat(),
            quantity=quantity_str(item.quantity),
            unit_name=item.unit_name_snapshot,
            unit_price=money_str(item.unit_price),
            discount_percent=percent_str(item.discount_percent),
            discount_amount=money_str(item.discount_amount),
            tax_rate=rate_str(item.tax_rate_snapshot),
            tax_amount=money_str(item.tax_amount),
            line_total=money_str(item.line_total),
            is_prescription_item=item.is_prescription_item,
        )
        for item in items
    ]

    receipt_payments = []
    for payment in payments:
        method = await sale_service.get_payment_method(
            session, payment.payment_method_id
        )
        receipt_payments.append(
            ReceiptPayment(
                method_name=method.name if method is not None else "",
                amount=money_str(payment.amount),
                applied_amount=money_str(payment.applied_amount),
                change_amount=money_str(payment.change_amount),
                reference_number=payment.reference_number,
            )
        )

    return ReceiptPayload(
        sale_id=str(sale.id),
        sale_number=sale.sale_number,
        status=sale.status,
        payment_status=sale.payment_status,
        source=sale.source,
        is_reprint=is_reprint,
        currency_code=sale.currency_code,
        currency_symbol=settings.currency_symbol,
        shop=await _load_shop(session),
        customer_name=customer_name,
        customer_code=customer_code,
        location_name=location_name,
        items=receipt_items,
        payments=receipt_payments,
        subtotal=money_str(sale.subtotal),
        line_discount_total=money_str(sale.line_discount_total),
        invoice_discount_amount=money_str(sale.invoice_discount_amount),
        tax_total=money_str(sale.tax_total),
        rounding_amount=money_str(sale.rounding_amount),
        grand_total=money_str(sale.grand_total),
        paid_amount=money_str(sale.paid_amount),
        change_amount=money_str(sale.change_amount),
        balance_due=money_str(sale.balance_due),
        posted_at=sale.posted_at.isoformat() if sale.posted_at else None,
        receipt_footer=settings.receipt_footer,
        receipt_terms=settings.receipt_terms,
        paper_size=settings.paper_size,
        show_logo=settings.receipt_show_logo,
        show_tax_breakdown=settings.receipt_show_tax_breakdown,
        show_discount_lines=settings.receipt_show_discount_lines,
        show_signature=settings.receipt_show_signature,
    )
