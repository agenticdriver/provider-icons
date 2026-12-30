# Changelog

## Unreleased

- The package is now called `provider-icons`, and its repository is
  `provider-icons/provider-icons`. To update, install `provider-icons`, change the
  imports and CDN addresses from `@agenticdriver/provider-icons`, and remove the old
  package, which gets no new versions.
- Add packages for other languages and tools, with the same icons, IDs and version:
  `provider-icons` for Python and for Rust, and `@provider-icons/iconify`
  for Vue, Svelte, Tailwind CSS and other Iconify tools.
- Link every company's icons to one another as `alternatives`, including closed
  purchases such as GitHub (Microsoft), Cursor (SpaceXAI) and Replicate
  (Cloudflare). A new optional `company` field names the owner, and searching for
  a company finds all its icons, even one without an icon here, such as Kuaishou.
- Correct the colours of 67 icons from the brands' own files.
- Add 62 brands with their colours, and wordmarks for 56 of them, including AMD,
  Databricks, GitLab, Hetzner, Intel, Lumo, Milvus, Modal, Neon, Oracle, OVHcloud, PyTorch,
  Qdrant, Qualcomm, SAP, Scaleway and Vultr. Brands that never show their logo without
  its box or circle keep it.
- Charm Hyper and xKiro now show their own logos, in one colour and in colour, with
  wordmarks. CrossModel gains a colour icon and a wordmark, and Linkup and X API a
  wordmark.

## 1.3.0 — 2026-12-22

- Ideogram's symbol and wordmark now use Ideogram's rebranded artwork: the
  symmetrical symbol and the serif wordmark from its official brand kit
  (ideogram.ai/branding). File names, the `Ideogram` export and the native
  font codepoint are unchanged. The catalogue's source link now points to the
  brand kit.
- Add brand black and white for monochrome artwork. Pass `ink: 'black'` (light
  backgrounds) or `ink: 'white'` (dark backgrounds) to `providerIconSvg`, the DOM
  helpers or any React icon. Brands that publish their own pair use it, starting
  with Ideogram's `#232425` and `#FFF9F4`. Other marks use `#000000` and `#FFFFFF`;
  the four monochrome sources drawn with fixed fills (CogVideo, CogView, CrewAI
  brand and Lobot) keep them.
  Without `ink`, output is unchanged. The inks are exposed as `monochromeColours`
  in the manifest, catalogue entries, `providerIconTheme` and React components.
- Brands may publish both inks, only one or neither. 32 brands besides
  Ideogram get theirs from the owner's own one-ink logo files:
  - Black and white: Anthropic, Cursor, Inference, Lambda, OpenCode,
    OpenCode Go, Parallel, Perplexity, Pi, Stability AI, Tavily and Warp.
  - Black only: Antigravity, Black Forest Labs, Cohere, ComfyUI, Crusoe, Deyin, Firecrawl,
    Fireworks, Friendli, GitKraken, Glif, Grok, Manus, NovelAI, PrunaAI, SayGM,
    SearchApi and Windsurf.
  - White only: Venice and Zapier.
- Six more marks now use their owners' rebranded artwork, from each brand's
  own kit: Cline (symbol and wordmark), ClinePass (Cline's symbol), CodeRabbit,
  Deepgram, LiteLLM and Neuralwatt. File names, exports and font codepoints are
  unchanged. Their source links now point to the kits, and CodeRabbit, Deepgram
  and Neuralwatt use their published dark or light ink. Cline's kit uses two
  different near-blacks, so Cline and ClinePass keep pure black and white.
- Nine more rebranded marks come from their owners' own files: Apertis (wordmark only), Devin,
  Ghast, Greptile, HopBase (colour icon only), MyShell, n8n, NagaAI and
  OpenRouter. Where a brand publishes its wordmark only inside a lockup (n8n,
  OpenRouter, NagaAI, MyShell and Greptile), the wordmark is that lockup's own
  paths, unchanged. Devin, Ghast and MyShell publish no colour version, so
  their colour icons now match the monochrome mark. Ghast's wordmark and
  HopBase's monochrome icon and wordmark are unchanged, because those brands
  publish no new ones. All except Apertis and HopBase publish a dark or light ink,
  which `ink` now uses.
- Mastra and Hedra now use their rebranded symbols and wordmarks, from the
  brands' own files (Mastra's repository and site, Hedra's site and docs). Hedra
  uses its published dark ink.
- LangGraph and LangSmith now use their rebranded artwork from LangChain's own
  files. LangGraph publishes only a two-colour mark, so its monochrome icon is
  that tile with its corner shapes cut out. LangSmith now uses LangChain's petal
  mark with its own wordmark, as LangChain does.
- Add `agno` (Agno, formerly Phidata) and `spacexsi` (SpaceX Super Intelligence,
  formerly xAI), from the brands' own files. They are linked as alternatives of
  `phidata` and of `xai`/`grok`. Both earlier icons remain unchanged. SpaceXSI's
  brand page offers only SpaceX's symbol and wordmark, so `spacexsi` shows those.
  New exports: `Agno` and `SpaceXSI`.
- Brand colour metadata (`primaryColour`, `colourTheme`) now follows the
  artwork. Where a brand's own kit supplies the colour icon, they hold that
  icon's colour (Deepgram, Greptile, LiteLLM, n8n and NagaAI). Where a kit replaced a logo that has no colour version
  (Cline, Devin, Ghast, Ideogram and MyShell), they are empty instead of
  describing the retired logo.
- Add colour logos for light and dark backgrounds. Pass `theme: 'light'` or
  `theme: 'dark'` with the colour style, for the nine brands that publish both:
  AssemblyAI, Exa, Helmway, LiteLLM, Modelflare, OpenRouter, Qwen, TrustedRouter
  and Venice. Their
  `primaryColours` hold both main colours. Without `theme`, output is unchanged.
- Add `helmway` (linked to `apertis`), `cognition` (linked to `devin`) and
  `deepagents` (linked to `langchain`, `langgraph` and `langsmith`), from the
  brands' own files. New exports: `Helmway`, `Cognition` and `DeepAgents`. Helmway
  has no wordmark, because its kit draws it with a font.
- Add wordmarks and colour icons for Deepgram (fuchsia) and LiteLLM, and Greptile's
  green tile as its `brand` artwork (`Greptile.BrandColor`). OpenRouter's lime
  colour icon now comes from its own file.
- Add LangChain's chain tile, the logo of its open-source library, as its `brand`
  artwork (`LangChain.Brand`, `LangChain.BrandColor`). The main logo is unchanged.
- Correct the main colour and palette (`primaryColour`, `colourTheme`) of 86
  existing brands, and set both for the new `agno` and `deepagents`, from the
  brands' own logos, guidelines and kits. Many held only LobeHub's tile
  background: Kimi is now `#1783FF` instead of black, and Gemini `#3186FF` instead
  of white. 19 brands gain a main colour. 18 no longer have one, because no colour
  leads their logo or the old value was not the brand's: Atlas Cloud, Cheaper
  Inference, CogVideo, CogView, Copilot, CopilotKit, Figma, FlexAI, Langfuse,
  LobeHub, Magpie, Opper, PaLM, Perceptron, Pika, PixVerse, Railway and Sync.
  `primaryColour` is `undefined` for these. Artwork is unchanged.
- Bring outdated artwork up to date from the brands' own files. File names, exports
  and font codepoints are unchanged, and every replaced design is in the logo
  history, except Gemma's, which stays as its `brand` artwork, and
  ClawRouter's, which was never the brand's own logo.
  - Redrawn logos: AI21, ClawRouter, Crusoe, Exa, Featherless, Fireworks, Gemma, HeFu,
    Infinigence, LlamaIndex, Perplexity, Pydantic AI, Qoder, Qwen, Replit,
    SambaNova, StepFun, Tavily, Zhipu and ZoomMate. AiHubMix and Luma have new wordmarks.
  - New colours or tiles: AssemblyAI, Bedrock, Cloudflare, Luma, Make, NLP Cloud,
    Openference, OpenHands, Stability AI, Targon, TrustedRouter, Venice and Warp.
  - The same logo in the brand's exact colours: AiHubMix, Anyscale, Autolith, Cohere,
    ComfyUI, Command A, DBRX, Firecrawl, Hailuo, Hunyuan, Jotaid, Junie, LG, LLM API,
    Lovable, Modelflare, New API, NVIDIA, Obsidian, OpenClaw, PPIO, PrunaAI, Qiniu,
    Search1API and Snowflake. Pi's wordmark file held its symbol and now
    holds its wordmark.
  - Colour icons for ClawRouter, Coze, Friendli, Kilo Code, Muse (muse.ai) and Pi.
  - Perplexity, OpenHands, Luma, Crusoe, AI21, Tavily, Infinigence, StepFun, Warp and Zhipu
    now publish one-ink logos, so their colour icons match the monochrome mark.
  - Main colours follow the new artwork. AI21, Crusoe, HeFu, LlamaIndex, Lovable, Luma,
    New API, OpenHands, Pi, Qoder, SambaNova, Stability AI, StepFun, Tavily and Zhipu no
    longer have one.
  - The default colour logo of AssemblyAI, Modelflare, TrustedRouter and Venice is drawn
    for light backgrounds. Pass `theme: 'dark'` on dark ones.
- Add `freebuff` (formerly Codebuff), `raft` (formerly Slock) and `moark` (formerly
  Gitee AI), linked to the earlier icons, which are unchanged. New exports: `Freebuff`,
  `Raft` and `Moark`.
- Add `vvv` and `diem`, the two tokens of Venice, from its brand page. They are linked to
  `venice`. New exports: `VVV` and `DIEM`.
- Gemma's main logo is now Google's plain outlined star. The detailed star with its
  construction lines stays as the `brand` artwork (`Gemma.Brand`, `Gemma.BrandColor`),
  now from Google's own file.
- Add Higress's H tile as its `brand` artwork (`Higress.Brand`, `Higress.BrandColor`).
  Its main logo is unchanged.
- Add the app icons of Tabbit and Tripo as their `brand` artwork (`Tabbit.BrandColor`,
  `Tripo.BrandColor`). Their main logos are unchanged; their main colours now come from
  these official files.
- Add a logo history: `@agenticdriver/provider-icons/history.json` lists logos retired
  after a rebrand, with the date, reason, original source and hashes. The files are under
  `history/`. Lookups, search, components and the font never use them, and an app that
  does not import them does not bundle them.
- `scripts/vendor.py` has no fixed size limits. For a release URL it asks npm how large that
  version is and refuses anything else; a local file is checked by its SHA-256 alone and
  needs no network. A copy saved from an earlier release stops at 4 MB.

## 1.2.1 — 2026-12-09

- Add LobeBase from the LobeHub catalogue, and import six reviewed LobeHub
  contributions: SubQ (#493), Vora Compute (#491), Amux AI (#488),
  HopBase (#487), MartLLM (#483) and Morse (#486). The native font includes
  the new marks and preserves existing codepoints.
- TrustedRouter takes its artwork from LobeHub #484, adding a colour icon and
  a wordmark. Its monochrome mark keeps the same file name.
- Kimi's colour icon now uses LobeHub's artwork, which draws the K in
  `currentColor` instead of fixed white, so it stays visible on light backgrounds.
- Discovery sync keeps the reviewed snapshot of a contribution whose fork was
  deleted (OrcaRouter #397) instead of failing.

## 1.2.0 — 2026-11-25

- Add 16 provider and product marks: Lobot from the updated LobeHub catalogue,
  API Store from a reviewed LobeHub contribution, TrustedRouter and Qwen Cloud
  from CodexBar, and 12 further marks from LobeHub and the UsageStat inspiration
  repositories. The native font includes the new marks and preserves existing codepoints.
- Add a full-colour Vertex AI brand artwork from CodexBar as an alternative to
  the standard colour icon.
- Add aliases: Claude Platform → Claude, Google Developer → Google,
  SiliconFlow → SiliconCloud and Trae CN → Trae, so they share those marks' colour variants.
- Group related marks as alternatives: Google with Gemini, Gemini CLI, Vertex AI,
  Google Cloud, AI Studio, Gemma, Colab, NotebookLM and DeepMind; Muse with Meta
  and Meta AI; Qwen with Qwen Cloud.
- Reconcile oMLX with its merged LobeHub source.
- Refresh the Recraft logo and wordmark, and adopt reviewed updates for Jotaid,
  GPTZZZ, The Grid AI and AnyAPI.

## 1.1.0 — 2026-10-27

- Add 40 provider and product icons from reviewed UsageStat inspiration
  repositories, with pinned sources, retained MIT notices, theme-aware
  monochrome artwork and four original colour variants.
- Add AIMLAPI, DotHoosh, FlexAI, Grok Bot, Ling, Magpie, Muse and WorkBuddy
  from the updated LobeHub catalogue, plus reviewed Autolith, Modelflare,
  Easy AI and JeikCode contributions.
- Reconcile eight merged contributions with their mainline sources while
  retaining the existing public IDs, React exports and asset paths.
- Preserve dashed SVG strokes used by JeikCode's colour artwork.

## 1.0.0 — 2026-09-29

First stable release: 380 AI provider and product marks, comprising 1,041 original
SVG assets with monochrome, colour, wordmark and brand variants.

- Stable core, SVG, DOM and React APIs, with named React imports, accessible DOM
  helpers, localized search, categories, aliases and source-defined palettes.
- A documented [1.x compatibility policy](docs/stability.md) and automated checks
  protecting public IDs, aliases, exports, component members, asset paths and
  manifest fields during upstream updates.
- Deeply readonly catalogue entries and TypeScript declarations. Attempts to
  mutate nested artwork or alternatives can no longer alter subsequent rendering.
- Native archive validation remains active under `python -O` and
  `PYTHONOPTIMIZE=1`. Validation also rejects flattened path collisions, unsafe
  archive entries, oversized contents and target symlinks before writing files.
- CI for Node 22/24 and Python 3.10/3.12, plus packed consumers using React
  18.3.1 and 19. Releases use npm trusted publishing with provenance and identical
  checksum-verified GitHub archives.
- Stable installation examples and an npm version badge that updates automatically.

### Upgrading from alpha

Run `npm install @agenticdriver/provider-icons@latest` and commit the lockfile.
Existing icon IDs, imports and SVG paths are preserved. If your app modified
`providerIcons` or search-result metadata, copy those values first; nested
catalogue data is now frozen and its declarations are readonly. Fresh resolution
results remain mutable. CDN and native consumers should pin `1.0.0` and use the
matching `SHA256SUMS` from its GitHub release.

## 0.1.0-alpha.7

Established the verified npm/GitHub release pipeline and trusted publishing.
Earlier alpha development introduced the full LobeHub catalogue, reviewed upstream
contributions, React/DOM helpers, colour metadata and discovery APIs. See the
[alpha release](https://github.com/agenticdriver/provider-icons/releases/tag/v0.1.0-alpha.7).
