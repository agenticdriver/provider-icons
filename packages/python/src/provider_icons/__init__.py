"""AI provider and product icons as SVG. Works offline; artwork is read only when asked for.

The lookup, fallback, search and SVG rules match the JavaScript library,
``@agenticdriver/provider-icons``.
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, TypeAlias

from ._version import __version__

__all__ = [
    "Artwork",
    "Category",
    "Icon",
    "Ink",
    "MonochromeColours",
    "ResolvedIcon",
    "Style",
    "Theme",
    "ThemeColours",
    "__version__",
    "get_icon",
    "list_icons",
    "search_icons",
]

Style: TypeAlias = Literal["monochrome", "color"]
Artwork: TypeAlias = Literal["icon", "brand", "text", "text-cn"]
Theme: TypeAlias = Literal["light", "dark"]
Ink: TypeAlias = Literal["black", "white"]
Category: TypeAlias = Literal["model", "provider", "application"]

_ROOT = Path(__file__).parent
_CATEGORIES = ("model", "provider", "application", "other")
_DEFAULT_INK = {"black": "#000000", "white": "#FFFFFF"}
_NOTEBOOK_SIZE = 32


@dataclass(frozen=True, slots=True)
class ThemeColours:
    """A brand's main colour on a light and on a dark background, as ``#RRGGBB``."""

    light: str
    dark: str


@dataclass(frozen=True, slots=True)
class MonochromeColours:
    """The single-colour black and white a brand publishes; ``None`` means pure black or white."""

    black: str | None = None
    white: str | None = None


@dataclass(frozen=True, slots=True)
class ResolvedIcon:
    """One SVG of an icon, after fallbacks. Shows itself in Jupyter."""

    id: str
    name: str
    file: str
    style: Style
    """The style found: a brand without colour artwork gives ``monochrome``."""
    artwork: Artwork
    requested_style: Style
    alternatives: tuple[str, ...]

    @property
    def path(self) -> Path:
        """The original SVG file inside the installed package."""
        return _ROOT / "assets" / self.file

    def svg(
        self, *, ink: Ink | None = None, size: float | None = None, prefix: str | None = None
    ) -> str | None:
        """SVG markup that is safe to put inline in a page.

        ``size`` is the height in pixels. ``ink`` paints monochrome artwork in the
        brand's own black or white instead of ``currentColor``. ``prefix`` starts
        every SVG ID; the default is the same for the same artwork and ink.
        Returns ``None`` for an invalid option.
        """
        if ink is not None and ink not in _DEFAULT_INK:
            return None
        if prefix is None:
            prefix = "-".join(filter(None, ("pi", self.file.removesuffix(".svg"), ink)))
        elif not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,100}", prefix):
            return None
        source = (_ROOT / "inline" / self.file).read_text("utf-8")
        source = source.replace("__AD_ICON__", f"{prefix}-")
        if ink and self.style == "monochrome":
            colours = _icons()[self.id].monochrome_colours
            colour = getattr(colours, ink, None) or _DEFAULT_INK[ink]
            source = source.replace("<svg", f'<svg color="{colour}"', 1)
        return source if size is None else _sized(source, size)

    def _repr_html_(self) -> str | None:
        # JupyterLab puts image/svg+xml in an <img>, where currentColor is always black.
        # Inline markup follows the notebook's text colour in light and dark themes.
        return self.svg(size=_NOTEBOOK_SIZE)

    def _repr_svg_(self) -> str | None:
        return self.svg(size=_NOTEBOOK_SIZE)


@dataclass(frozen=True, slots=True)
class Icon:
    """A brand or product in the catalogue. Shows its monochrome icon in Jupyter."""

    id: str
    name: str
    full_name: str | None
    category: Category | None
    company: str | None
    """The owner, where the catalogue has more than one icon from them."""
    aliases: tuple[str, ...]
    search_terms: tuple[str, ...]
    alternatives: tuple[str, ...]
    """IDs of this icon and the related ones that ``get_icon`` accepts as ``variant``."""
    artworks: tuple[Artwork, ...]
    primary_colour: str | None
    colour_theme: tuple[str, ...]
    primary_colours: ThemeColours | None
    """Set only for brands with one colour logo for each background."""
    monochrome_colours: MonochromeColours | None
    upstream_url: str | None

    def resolve(
        self, *, style: Style = "monochrome", artwork: Artwork = "icon", theme: Theme | None = None
    ) -> ResolvedIcon | None:
        """Pick one SVG, or ``None`` if the icon has no such artwork.

        ``style="color"`` falls back to monochrome within the same artwork.
        ``theme`` is the background, for brands with a colour logo for each.
        """
        if style not in ("monochrome", "color") or theme not in (None, "light", "dark"):
            return None
        entry = _catalog()["icons"][self.id]
        files = entry if artwork == "icon" else entry.get("artworks", {}).get(artwork)
        if not files:
            return None
        found: Style = "color" if style == "color" and files.get("color") else "monochrome"
        file = files[found]
        if found == "color":
            file = entry.get("colorThemes", {}).get(artwork, {}).get(theme, file)
        return ResolvedIcon(self.id, self.name, file, found, artwork, style, self.alternatives)

    def path(
        self, *, style: Style = "monochrome", artwork: Artwork = "icon", theme: Theme | None = None
    ) -> Path | None:
        """The original SVG file, chosen as in ``resolve``."""
        found = self.resolve(style=style, artwork=artwork, theme=theme)
        return found.path if found else None

    def svg(
        self,
        *,
        style: Style = "monochrome",
        artwork: Artwork = "icon",
        theme: Theme | None = None,
        ink: Ink | None = None,
        size: float | None = None,
        prefix: str | None = None,
    ) -> str | None:
        """SVG markup, chosen as in ``resolve`` and drawn as in ``ResolvedIcon.svg``."""
        found = self.resolve(style=style, artwork=artwork, theme=theme)
        return found.svg(ink=ink, size=size, prefix=prefix) if found else None

    def _repr_html_(self) -> str | None:
        return self.svg(size=_NOTEBOOK_SIZE)

    def _repr_svg_(self) -> str | None:
        return self.svg(size=_NOTEBOOK_SIZE)


def get_icon(icon: str, *, variant: str | None = None) -> Icon | None:
    """Find an icon by ID or alias, ignoring case; ``None`` if there is none.

    ``variant`` picks a related product's icon, such as ``claude-code`` for ``claude``.
    """
    if not isinstance(icon, str):
        return None
    aliases = _catalog()["aliases"]
    key = icon.lower()
    found = _icons().get(aliases.get(key, key))
    if found is None or variant is None:
        return found
    related = aliases.get(variant, variant)
    return _icons()[related] if related in found.alternatives else None


def list_icons() -> list[Icon]:
    """Every icon, in catalogue order."""
    return list(_icons().values())


def search_icons(
    query: str = "", *, category: Category | Literal["other"] | None = None
) -> list[Icon]:
    """Search names, aliases, localized names and companies; exact names come first.

    ``category="other"`` finds icons without one. An unknown category finds nothing.
    """
    if not isinstance(query, str) or category not in (None, *_CATEGORIES):
        return []
    wanted = _normalise(query)
    terms, compact = wanted.split(), wanted.replace(" ", "")
    found = [
        (wanted not in names, icon)
        for icon, names, text, joined in _search_index()
        if (category is None or (icon.category or "other") == category)
        and (all(term in text for term in terms) or (compact and compact in joined))
    ]
    found.sort(key=lambda match: match[0])  # Stable, so each group stays in name order.
    return [icon for _, icon in found]


@lru_cache(maxsize=None)
def _catalog() -> dict[str, Any]:
    data: dict[str, Any] = json.loads((_ROOT / "catalog.json").read_text("utf-8"))
    return data


@lru_cache(maxsize=None)
def _icons() -> dict[str, Icon]:
    catalog = _catalog()
    aliases: dict[str, list[str]] = {}
    for alias, target in catalog["aliases"].items():
        aliases.setdefault(target, []).append(alias)
    return {
        id: Icon(
            id=id,
            name=entry["name"],
            full_name=entry.get("fullName"),
            category=entry.get("category"),
            company=entry.get("company"),
            aliases=tuple(aliases.get(id, ())),
            search_terms=tuple(entry["searchTerms"]),
            alternatives=tuple(entry["alternatives"]),
            artworks=("icon", *entry.get("artworks", ())),
            primary_colour=entry.get("primaryColour"),
            colour_theme=tuple(entry["colourTheme"]),
            primary_colours=(
                ThemeColours(**entry["primaryColours"]) if "primaryColours" in entry else None
            ),
            monochrome_colours=(
                MonochromeColours(**entry["monochromeColours"])
                if "monochromeColours" in entry
                else None
            ),
            upstream_url=entry.get("upstreamUrl"),
        )
        for id, entry in catalog["icons"].items()
    }


@lru_cache(maxsize=None)
def _search_index() -> list[tuple[Icon, frozenset[str], str, str]]:
    index = []
    for id in _catalog()["nameOrder"]:
        icon = _icons()[id]
        names = [_normalise(name) for name in (id, icon.name, *icon.search_terms, *icon.aliases)]
        # A company's name finds all its products, but only its own icon counts as an exact match.
        text = " ".join([*names, _normalise(icon.company or "")])
        index.append((icon, frozenset(names), text, text.replace(" ", "")))
    return index


def _normalise(value: str) -> str:
    split = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", value)
    plain = "".join(
        char for char in unicodedata.normalize("NFKD", split) if unicodedata.category(char)[0] != "M"
    )
    words = "".join(char if unicodedata.category(char)[0] in "LN" else " " for char in plain.lower())
    return " ".join(words.split())


def _sized(source: str, size: float) -> str | None:
    if isinstance(size, bool) or not isinstance(size, (int, float)):
        return None
    root = source[: source.index(">") + 1]
    box = re.search(r'\bviewBox="([^"]+)"', root)
    if not box or not math.isfinite(size) or size <= 0:
        return None
    _, _, box_width, box_height = map(float, re.split(r"[\s,]+", box[1].strip()))
    scaled = size * box_width / box_height * 1000
    if not math.isfinite(scaled) or scaled < 0.5:
        return None
    width = math.floor(scaled + 0.5) / 1000
    bare = re.sub(r'\s(?:width|height)="[^"]*"', "", root)
    return f'{bare[:-1]} width="{_number(width)}" height="{_number(size)}">{source[len(root):]}'


def _number(value: float) -> str:
    return str(value).removesuffix(".0")
