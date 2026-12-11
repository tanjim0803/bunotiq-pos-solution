"""The development demo dataset.

**This package is not part of the product.** It exists so that a
developer, a reviewer or a pilot demo has a pharmacy that looks like a
pharmacy: a catalogue, a shelf, a counter, customers, purchases, sales,
prescriptions and a ledger.

Nothing here runs on its own. `python -m app.cli seed-demo` is the only
entry point, it refuses to run in production, and the reference
vocabulary the migrations seed (categories, brands, units, roles,
tenders) is reused rather than duplicated.

See `app.demo.dataset` for the data and `app.demo.seed` for the writer.
"""

from app.demo.seed import SeedSummary, seed_demo

__all__ = ["SeedSummary", "seed_demo"]
