"""The master router every module router is included on.

`app/main.py` mounts this; per-module routers live in `app/api/routers/` and
are included here as they are written (spec §3).

Every route sits under the `/api/v1` prefix (api-contracts §1.1). The prefix
is applied here rather than on each module router so that it is stated once.
"""

from fastapi import APIRouter

from app.api.routers import (
    audit,
    auth,
    catalogue,
    customers,
    dashboard,
    devices,
    finance,
    health,
    notifications,
    prescriptions,
    purchasing,
    quotations,
    reports,
    roles,
    sales,
    settings,
    staff,
    stock,
    stock_documents,
    sync,
    tax_rules,
)

master_router = APIRouter(prefix="/api/v1")

master_router.include_router(health.router)
master_router.include_router(auth.router)
master_router.include_router(staff.router)
master_router.include_router(roles.router)
master_router.include_router(devices.router)
master_router.include_router(audit.router)
master_router.include_router(catalogue.router)
master_router.include_router(stock.router)
master_router.include_router(stock_documents.router)
master_router.include_router(sales.router)
master_router.include_router(quotations.router)
master_router.include_router(customers.router)
master_router.include_router(purchasing.router)
master_router.include_router(prescriptions.router)
master_router.include_router(finance.router)
master_router.include_router(reports.router)
master_router.include_router(sync.router)
master_router.include_router(settings.router)
master_router.include_router(tax_rules.router)
master_router.include_router(dashboard.router)
master_router.include_router(notifications.router)
