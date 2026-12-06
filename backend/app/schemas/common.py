"""The response envelopes every endpoint uses.

Successful responses carry the resource under `data`, and list responses add a
`meta` object describing the page (api-contracts §1.2):

```json
{ "data": [ … ], "meta": { "page": 1, "page_size": 25, "total": 214,
                            "total_pages": 9, "has_next": true } }
```

There is no top-level `success`, `status` or `code` key — the envelope is
exactly `data`, plus `meta` where the contract specifies it.
"""

from typing import TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")

# Page size bounds. The maximum is 100; a larger value is
# `422 validation.page_size_too_large` (api-contracts §1.2).
DEFAULT_PAGE_SIZE = 25
MAX_PAGE_SIZE = 100


class PageMeta(BaseModel):
    """Describes one page of a list response."""

    page: int = Field(ge=1, description="1-based page number")
    page_size: int = Field(ge=1, description="Items per page")
    total: int = Field(ge=0, description="Total items across all pages")
    total_pages: int = Field(ge=0, description="Total number of pages")
    has_next: bool = Field(description="Whether a further page exists")


class ListResponse[T](BaseModel):
    """A paginated list response."""

    data: list[T]
    meta: PageMeta


class DataResponse[T](BaseModel):
    """A single-resource response."""

    data: T


def build_page_meta(page: int, page_size: int, total: int) -> PageMeta:
    """Build the `meta` block for a page of `total` items."""
    total_pages = (total + page_size - 1) // page_size if page_size else 0
    return PageMeta(
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
        has_next=page < total_pages,
    )
