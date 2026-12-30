# Contributing

`main` is the integration branch. Keep changes focused, include generated files
with their source changes, and retire completed branches after integration.
Release tags and published archives are immutable.

## Develop

Use Node.js 24 and Python 3.10 or newer for the development tools.

```sh
npm ci
npm run build
npm test
```

Tests verify catalogue coverage, original artwork, pinned source hashes, safe
SVG extraction, search, DOM/React APIs, TypeScript, hydration and tree shaking.
`npm run release:prepare` additionally installs the packed artifact without
React and with React 18/19, and vendors it under optimized Python. CI checks
Node 22/Python 3.10 and Node 24/Python 3.12. See [releasing](docs/releasing.md).

## Update artwork

The canonical inputs are `assets/`, `sources/`, `provenance.json` and the build
scripts. `manifest.*`, `svg-data.js`, `react/` and named React exports are
generated. Do not hand-edit those outputs or copied catalogues in consumers.

Refresh the complete LobeHub catalogue:

```sh
npm run sync:lobehub -- --latest
npm run sync:colours
npm run sync:discovery
npm run build
npm test
```

The importer resolves one immutable upstream commit, verifies Git blobs and
records SHA-256 provenance. Omit `--latest` to replay the recorded source, or
use `--ref` with a full commit SHA. Existing local artwork is preserved;
unexpected variants and changed local imports require review.

When a brand owner publishes its own asset kit, record it in
`sources/official.json`: the kit page, retrieval date, archive hash, the original
SVG contents and the guidelines. Mark a full-colour file with `"style": "color"`.
Two recorded operations cover files that cannot be used whole, each with a
`reason`. A `knockout` colour makes a two-colour mark monochrome by cutting
shapes of that colour out of the ink beneath them. A `crop` keeps only the listed shapes, unchanged, and sets the viewBox:
use it for a wordmark a brand publishes only inside a lockup, choosing the
shapes and fitting the viewBox to their exact bounds. When the lockup is one path,
`subpaths` lists which of its outlines to keep. When a colour file joins an existing
one-colour icon of the same shape, set the viewBox so the mark has the same size and
place in both. `flatten`, with a reason, paints a mark published only in several
colours or gradients in one ink; look at the result, as overlapping parts merge. `remove` drops named
effect elements from a colour file that is otherwise copied verbatim, such as a
drop shadow the SVG allowlist does not support; an empty list copies a file the
conversion cannot rebuild, such as one with a mask. Never redraw or retouch paths.
A renamed brand gets a new icon: mark it `"newIcon": true` with `renamedFrom` and
the evidence, and link the two IDs in `GROUPS` in `scripts/build.py`.
Where a brand publishes no colour version, list its monochrome file under the
`-color` name too, so colour requests show the current mark. The build derives
the brand colour metadata from the kit's colour file (its one fill, or none),
so a replaced logo never keeps its old colours.
Where a brand publishes one colour logo for light backgrounds and another for
dark ones, keep the default under `-color` and add the other as `-color-light` or
`-color-dark`. If those files paint several colours, name each one's main colour in
`mainColours`; the build checks that the file paints it. `<id>-brand` and `<id>-brand-color` add an alternate mark, such as
an app tile. `outlineFill` handles a file that shows flat one-colour pictures
through exact outlines: the outlines are kept and painted that colour. Add
`corrects`, with a reason, to a file that replaces another source's copy of the
same logo, so it needs no archive. `"strokes": true` allows a file drawn with lines. `keepTheme`, with a reason, keeps the existing
brand colours when the new colour icon has several.
`prepared`, with a sentence on how it was made, copies artwork that was cut from the
brand's logo, or drawn to match its picture because it publishes no vector file, and
was then approved in review. `content` is that approved artwork and `url` is the logo it
was made from. Prefer the brand's own vector file whenever there is one.
If the files replace a retired logo, archive it first (see below), then replay:

```sh
npm run sync:official
npm run build
npm run build:font
npm test
```

The replay never downloads. It keeps the kit's geometry and viewBox exactly and
changes only paint: a monochrome file's one ink becomes `currentColor`, a colour
file keeps its resolved fills, and unpainted shapes stay unpainted. Strokes,
gradients, masks, filters, text and images stop the import rather than being
approximated. A file the kit supplies leaves its previous owner (LobeHub, a
reviewed pull request, the inspiration snapshot or the original collection),
which keeps the icon's name and export; the replay refuses unless the retired
file is archived in `history/`. Later syncs of those sources leave it alone.

A brand's own black and/or white goes under that brand's `inks` in the same
file, with or without replacement artwork. Record one-ink logo files from the
brand owner's kit, press page or official repository, never a third-party logo
site or a UI palette. Each `black` or `white` file must paint exactly one colour
other than pure black or white, and must show the mark the catalogue ships; a
brand may publish both, one or neither. An absent ink stays pure. The build reads
the colours from the files, so never type them by hand.

### Archive a retired logo

Before artwork is replaced because a brand changed its logo, archive the
current files, then replace them:

```sh
python3 scripts/archive_artwork.py <id> --reason "Rebrand: ..."
npm run check:history
```

Pass `--ref <commit>` when the old artwork is only in an earlier commit. The
archive copies the icon's files byte for byte into `history/<id>/<date>/` and
records the date, the reason, and each file's provenance and SHA-256 hash in
`history/history.json`. `npm test` fails if an archived file changes, is missing
or is unlisted. Never archive artwork that was only corrected, not retired.

The package ships `history/`, but no lookup, component, search or font uses it.

### Show every logo change

Any change to a logo's artwork or colours, whether a rebrand, a correction, a
new icon or an ink, must be reviewed before and after, together with every
other file that icon ships and every icon linked to it. A new icon has an empty
"before".

```sh
npm run review
npm run review:record
```

`npm run review` compares the working tree with the last release tag and opens
a local page. Each change shows the brand's page, the file's URL, its hash, what
was edited, and whether the brand still serves that exact file. The page has two
modes:

- **This release** lists changes already in the working tree. Accept puts one in
  the release, ignore keeps it out but saves it as a potential change, and
  reject returns to the old artwork.
- **Potential changes** lists proposals that are not in the package yet, from
  `work/proposals/<id>.json`. Accept adds one, ignore keeps it, and reject drops it.

The page never edits artwork. Sending the review prints a text summary and saves
it in `work/review/`; apply its decisions with the normal importers. The page's
files stay in the ignored `work/` folder.

Once every remaining change is accepted, `npm run review:record` writes the
approved hashes to `sources/reviewed.json`, with the hash of the logo history. Commit that file. `release:prepare`,
locally and in CI, refuses artwork or colours that differ from it. An accepted
file that changes afterwards needs a new decision.

## Review an upstream pull request

```sh
npm run sync:lobehub-prs -- --add-pr 425
npm run sync:discovery
npm run build
npm test
```

Replace the example PR number with the contribution being reviewed. The import
records source, hashes and geometry mappings at its exact revision. It extracts
static SVG from TypeScript without executing upstream modules. Unknown expressions,
unsafe markup, overwrites and collisions stop the import. Inspect every variant
visually before including it. Run `npm run sync:lobehub-prs` for offline replay.

Keep [the PR import notes](docs/lobehub-pull-requests.md), attribution and explicit
omissions current. A contribution being imported here does not imply it was merged
upstream. Retain retired artwork and public IDs when updating sources.

The [1.x compatibility policy](docs/stability.md) applies to every source update.
`tests/fixtures/public-api-v1.json` records the public contract introduced in 1.0.
Tests permit additions but reject removed or remapped IDs, aliases, component
names, members, asset paths, entrypoints and exports. Never regenerate this file
to accept a breaking source change: preserve the existing contract in the importer.
When a minor release adds public API, append its new entries to the baseline
without deleting or changing existing ones. Keep the manifest schema and consumer
TypeScript tests current too; automated checks complement API review.

## Replay inspiration artwork

`sources/inspiration.json` owns reviewed artwork from the UsageStat inspiration
repositories. Each entry retains original SVG content and hashes; repository
records pin the upstream commit and license notice. Capture new artwork from a
clean, freshly updated reference checkout and review its geometry before adding
an entry. Do not infer official branding from a provider filename alone.
Its `artworks` section adds alternative artwork, such as a full-colour brand
version, to an existing mark without replacing that mark's own source.

```sh
npm run sync:inspiration
npm run build
npm test
```

Replay is offline and rejects changed source hashes, asset collisions and local
artwork edits. Single-colour ink follows `currentColor`; coloured originals are
preserved separately, with luminance converted to opacity for monochrome use.
Inspect both themes, especially cutouts, gradients and existing masks. Category
and brand palette metadata stay absent unless supported by reviewed sources.

## Metadata and documentation

Categories and alternate names come from pinned upstream documentation. Colour
metadata comes from literal source definitions. Where a brand publishes its logo only
as a lossless image, record only colours whose exact pixels are in it. Builds reject
stale source revisions or changed digests.

`sources/companies.json` records who owns or makes each brand, and links those
icons to one another. When adding an icon, add it to its company there. Give a
source for a purchase or any tie the brand's name does not show. Link a purchase
only once it has closed, not when it is announced, licensed or under review, and
unlink it if it is undone.

`sources/brand-colours.json` holds the main colours approved from brands' own
sources. It replaces LobeHub's colour, which is often only a tile background. A
main colour must be in the brand's own logo, guideline or kit; a website colour is
only a hint for choosing between those, and the build rejects one used alone. Use
`null` when no colour leads. A source of kind `artwork` means no official file was
found and the palette is read from the logo we ship; it can't set a main colour. White
in LobeHub's definitions is its tile background, so the build never uses it as a main
colour. An `exception` needs its reason in the file. The
[colour-source audit](https://github.com/provider-icons/provider-icons/tree/main/research/brand-colours)
behind it is research, and changes nothing until reviewed.

Keep the README focused on discovery and a quick start. Put API details in
[docs/api.md](docs/api.md), installation variants in
[docs/installation.md](docs/installation.md), and maintainer procedures in
[docs/releasing.md](docs/releasing.md). Use shieldcn badges that reflect real
availability and verify their light/dark rendering.

Consumers should read the installed manifest or API rather than maintain an
icon list. The AgenticDriver gallery refreshes its verified package at build time;
native consumers pin an archive digest. No icon fetch is needed during rendering.
