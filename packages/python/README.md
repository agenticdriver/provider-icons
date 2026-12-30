# provider-icons

AI provider and product icons for Python: SVG artwork, search and brand colours.
Typed, works offline, no dependencies. [Browse the icons](https://agenticdriver.dev/icons).

```sh
pip install provider-icons
```

## Notebook

An icon is its own output in Jupyter:

```python
from provider_icons import get_icon, search_icons

get_icon("claude")                                        # follows the notebook's text colour
get_icon("claude").resolve(style="color")                 # the colour logo
get_icon("claude").resolve(style="color", artwork="text") # the wordmark

[icon.name for icon in search_icons("千问")]               # ['Qwen']
```

Several at once:

```python
from IPython.display import HTML

HTML(" ".join(get_icon(id).svg(style="color", size=32) for id in ("openai", "claude", "gemini")))
```

## Streamlit

```python
import streamlit as st
from provider_icons import get_icon

claude = get_icon("claude")

st.image(claude.svg(style="color", size=48))
with st.chat_message("assistant", avatar=str(claude.path(style="color"))):
    st.write(f"Hello from {claude.name}")
```

An SVG shown as an image cannot follow the page's text colour. For monochrome
artwork, pass `ink="black"` on light pages or `ink="white"` on dark ones.

## API

| Call | Returns |
| --- | --- |
| `get_icon(id, variant=None)` | `Icon`, by ID or alias; `variant` picks a related product |
| `search_icons(query="", category=None)` | list of `Icon`, exact names first |
| `list_icons()` | list of every `Icon` |
| `icon.svg(style, artwork, theme, ink, size, prefix)` | SVG text, safe to put inline |
| `icon.path(style, artwork, theme)` | `Path` of the original SVG file |
| `icon.resolve(style, artwork, theme)` | `ResolvedIcon`: the file and style found, with its own `path` and `svg()` |

| Option | Values |
| --- | --- |
| `style` | `monochrome` (default) or `color`, which falls back to monochrome |
| `artwork` | `icon` (default), `brand`, `text` or `text-cn`; `icon.artworks` lists what exists |
| `theme` | `light` or `dark` background, for brands with a colour logo for each |
| `ink` | `black` or `white`: the brand's own, for monochrome artwork |
| `size` | height in pixels |
| `prefix` | start of the SVG's IDs, when you need your own |

All options are keywords. An unknown icon, missing artwork or invalid option gives `None`.

An `Icon` also has `id`, `name`, `full_name`, `category`, `company`, `aliases`,
`search_terms`, `alternatives`, `primary_colour`, `colour_theme`, `primary_colours`
(`light` and `dark`), `monochrome_colours` (`black` and `white`) and `upstream_url`.

The rules match the
[JavaScript library](https://github.com/provider-icons/provider-icons/blob/main/docs/api.md),
without its `combine` and `avatar` layouts.

## License

[MIT](https://github.com/provider-icons/provider-icons/blob/main/LICENSE), with artwork
sources in [NOTICE](https://github.com/provider-icons/provider-icons/blob/main/NOTICE).
Names and logos belong to their owners; inclusion does not imply endorsement.
