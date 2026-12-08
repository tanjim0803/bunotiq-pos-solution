"""The appearance settings' wire shapes.

**The palette is a map of CSS custom property names to hex values** —
for example `{"--brand": "#2f6b4a"}`. It is a map rather than a field
per colour because the token list is the design system's, and a field
per colour would mean a contract change for every new colour the
design system grows.

**An empty map is a valid answer.** It means the shop uses the
application's own compiled-in palette, which is the state every shop
starts in.

**The hex values are checked at the edge.** A value that is not a hex
colour is refused rather than written, because a custom property set
to `chartreuse` renders nothing at all and the screen falls back to
whatever the browser decides — which is a broken screen that looks
like it worked.
"""

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

#: A hex colour: `#rgb` or `#rrggbb`. The CSS custom property is set
#: verbatim on the document, so anything else is not a colour.
_HEX_COLOUR = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

#: The custom property names a palette may set.
#:
#: **A closed set.** A palette that could set *any* custom property
#: could set `--radius` to a number, or `--sidebar-ring` to a
#: non-colour, and the screen would break in a way nothing reported.
#: These are the **colour** tokens the design system defines, and they
#: are the ones the compiled palette carries.
PALETTE_TOKENS: frozenset[str] = frozenset(
    {
        "--background",
        "--foreground",
        "--card",
        "--card-foreground",
        "--popover",
        "--popover-foreground",
        "--primary",
        "--primary-foreground",
        "--secondary",
        "--secondary-foreground",
        "--muted",
        "--muted-foreground",
        "--accent",
        "--accent-foreground",
        "--destructive",
        "--border",
        "--input",
        "--ring",
        "--sidebar",
        "--sidebar-foreground",
        "--sidebar-primary",
        "--sidebar-primary-foreground",
        "--sidebar-accent",
        "--sidebar-accent-foreground",
        "--sidebar-border",
        "--sidebar-ring",
        "--panel",
        "--panel-raised",
        "--line",
        "--line-soft",
        "--line-strong",
        "--surface-input",
        "--text-strong",
        "--text-body",
        "--text-subtle",
        "--text-faint",
        "--brand",
        "--brand-strong",
        "--brand-soft",
        "--brand-ink",
        "--signal",
        "--positive",
        "--negative",
        "--warning",
        "--danger",
        "--info",
    }
)


class AppearanceResponse(BaseModel):
    """The shop's appearance, as the server holds it."""

    palette: dict[str, str] = Field(
        default_factory=dict,
        description="The shop's colour overrides, keyed by CSS custom property.",
    )
    updated_at: str | None = Field(
        default=None, description="When the appearance was last changed."
    )


class AppearanceUpdate(BaseModel):
    """A change to the shop's appearance.

    **The whole palette is replaced, not merged.** A `PUT` carries the
    complete map the shop wants, so a token the operator has removed
    from the palette is removed from the override too. A merge would
    leave a colour behind that the operator believes they have taken
    off — and the screen would disagree with the list beside it.

    **An empty map is allowed**, and it means "use the application's own
    colours": that is how an operator takes an override off entirely.

    **An unknown token is refused, not ignored.** A token that is not
    one of the design system's colours is a typo, and a typo that is
    silently dropped is a `200` that did not do what it said.
    """

    model_config = ConfigDict(extra="forbid")

    palette: dict[str, str] = Field(
        default_factory=dict,
        description="The shop's colour overrides, keyed by CSS custom property.",
    )

    @field_validator("palette")
    @classmethod
    def _check_tokens(cls, value: dict[str, str]) -> dict[str, str]:
        unknown = sorted(set(value) - PALETTE_TOKENS)
        if unknown:
            raise ValueError("Unknown palette token(s): " + ", ".join(unknown) + ".")

        for token, colour in value.items():
            if not _HEX_COLOUR.match(colour):
                raise ValueError(
                    f"The colour for {token} is not a hex value, for example #2f6b4a."
                )

        return value
