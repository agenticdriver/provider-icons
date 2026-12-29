#!/usr/bin/env python3
"""Generate neutral JSON, portable JS and reviewed inline SVG from one asset set."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import xml.etree.ElementTree as ET
from discovery import discovery_metadata

ROOT = Path(__file__).resolve().parent.parent
ET.register_namespace('', 'http://www.w3.org/2000/svg')
TAGS = set('svg path title stop linearGradient defs g feBlend filter feFlood feGaussianBlur polygon radialGradient circle rect feColorMatrix clipPath feOffset feComposite ellipse mask line'.split())
ATTRS = set('d fill width height viewBox stop-color fill-rule offset id clip-rule x2 x1 y2 y1 gradientUnits result fill-opacity cx cy x y r in2 transform stroke stop-opacity in stroke-width stroke-dasharray stroke-opacity filter color-interpolation-filters filterUnits flood-opacity stdDeviation gradientTransform points rx stroke-linecap values fx fy vector-effect stroke-linejoin clip-path k2 k3 operator ry maskUnits mask opacity shape-rendering clipPathUnits type dy mode'.split())
ALIASES = {'chatgpt':'openai', 'openai-api':'openai', 'claude-code':'claudecode', 'gemini-cli':'gemini', 'opencodego':'opencode-go', 'kimi-k2':'kimi', 'jetbrains':'jetbrains-ai-assistant', 'xai-responses':'xai', '5dive':'fivedive',
           'claudeplatform':'claude', 'googledeveloper':'google', 'siliconflow':'siliconcloud', 'traecn':'trae'}
# Products of one company are linked in sources/companies.json; these are one brand under two names.
GROUPS = [('opencode-go', 'opencode'), ('kilocode', 'kilo'),
          ('phidata', 'agno'),  # Renamed brands stay linked to their successors.
          ('codebuff', 'freebuff'), ('slock', 'raft'), ('giteeai', 'moark')]
# Exact rendering declarations only; remove React's layout styles without losing
# masks, intentional monochrome filters or colour blending in the original art.
STYLES = {'mask-type': {'alpha', 'luminance'},
          'mix-blend-mode': {'overlay', 'screen'}, 'filter': {'grayscale(100%)'},
          'stroke-width': {'1'}}

def rendering_style(source):
    result = []
    for declaration in source.split(';'):
        if not declaration.strip(): continue
        key, value = (part.strip() for part in declaration.split(':', 1))
        if (key, value) in {('flex', 'none'), ('line-height', '1')}: continue
        if value not in STYLES.get(key, set()):
            raise ValueError(f'Unsupported SVG style {key}: {value}')
        result.append(f'{key}:{value}')
    return ';'.join(result)

def inline(source):
    source = re.sub(r'<!--.*?-->', '', source, flags=re.S)
    source = re.sub(r'<\?xml [^?]*\?>', '', source)
    source = re.sub(r'<!DOCTYPE svg PUBLIC [^<>\[\]]*>', '', source)
    if '<!' in source or '<?' in source: raise ValueError('SVG declarations are not supported')
    root = ET.fromstring(source)
    for node in root.iter():
        tag = node.tag.removeprefix('{http://www.w3.org/2000/svg}')
        if tag not in TAGS: raise ValueError(f'Unsupported SVG tag {tag}')
        for attr, value in list(node.attrib.items()):
            if attr == 'style':
                style = rendering_style(value)
                if style: node.set(attr, style)
                else: del node.attrib[attr]
                continue
            if attr in ('role', 'aria-label', 'aria-labelledby', 'version', 'class'):
                del node.attrib[attr]
                continue
            if attr not in ATTRS or re.search(r'(?:https?:|data:|javascript:|[<>])', value, re.I):
                raise ValueError(f'Unsupported SVG attribute {attr}')
            if 'url(' in value and not re.fullmatch(r'url\(#[A-Za-z0-9_.-]+\)', value):
                raise ValueError('External SVG reference')
            if attr == 'id':
                if not re.fullmatch(r'[A-Za-z0-9_.-]+', value): raise ValueError('Invalid SVG id')
                node.set(attr, '__AD_ICON__' + value)
            elif 'url(#' in value: node.set(attr, value.replace('url(#', 'url(#__AD_ICON__'))
        for child in list(node):
            if child.tag.endswith('}title'): node.remove(child)
    root.set('aria-hidden', 'true')
    root.set('focusable', 'false')
    return ET.tostring(root, encoding='unicode')

COMPONENT_NAMES = {
    'xai': 'XAI', 'microsoft': 'Microsoft', 'kilo': 'Kilo',
    'opencode-go': 'OpenCodeGo', 'opencode': 'OpenCode', 'happyhorse': 'HappyHorse',
    'xuanyuan': 'Xuanyuan', 'jetbrains-ai-assistant': 'JetBrainsAIAssistant',
    'zeroone': 'ZeroOne', 'elevenx': 'ElevenX', 'ai302': 'Ai302',
    'githubcopilot': 'GitHubCopilot',
    # Preserve the public exports of contributions subsequently merged upstream.
    'empiriolabs': 'EmpirioLabs', 'llmgateway': 'LlmGateway',
}

def verified_content(entry):
    data = entry['content'].encode()
    if hashlib.sha256(data).hexdigest() != entry['sha256'] or hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest() != entry['gitBlob']:
        raise ValueError('Source digest mismatch')
    return entry['content']

def official_claims():
    """Asset files a brand owner's kit supplies. Every other source steps aside for them."""
    brands = json.loads((ROOT / 'sources/official.json').read_text())['brands']
    return {file for brand in brands.values() for file in brand.get('files', {})}

def kit_fill(source):
    """The single ink a brand kit SVG declares: (CSS class, #RRGGBB)."""
    style = ''.join(re.findall(r'<style[^>]*>(.*?)</style>', source, re.S))
    rules = re.findall(r'\.([\w-]+)\s*\{\s*fill:\s*#([0-9a-fA-F]{6})\s*;?\s*\}', style)
    if len(rules) != 1 or re.sub(r'\.[\w-]+\s*\{[^}]*\}', '', style).strip():
        raise ValueError('Expected one #RRGGBB fill rule in the kit stylesheet')
    return rules[0][0], '#' + rules[0][1].upper()

DEFAULT_INKS = {'black': '#000000', 'white': '#FFFFFF'}
INK_SHAPES = {'path', 'rect', 'circle', 'ellipse', 'polygon', 'polyline', 'line', 'text', 'tspan'}
INK_SKIPPED = {'defs', 'style', 'title', 'desc', 'metadata', 'clipPath', 'mask', 'linearGradient', 'radialGradient'}

def paint_hex(value, current=False):
    value = value.strip().lower()
    if value in ('black', 'white'): return DEFAULT_INKS[value]
    if current and value == 'currentcolor': return 'currentColor'  # Already monochrome artwork.
    # Figma pairs an sRGB hex with display-p3; a neutral grey is identical in both.
    if p3 := re.fullmatch(r'color\(display-p3\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\)', value):
        if len(set(p3.groups())) != 1 or not 0 <= float(p3.group(1)) <= 1:
            raise ValueError(f'Only neutral display-p3 greys are supported: {value}')
        return '#' + f'{round(float(p3.group(1)) * 255):02X}' * 3
    if rgb := re.fullmatch(r'rgb\((\d{1,3}), ?(\d{1,3}), ?(\d{1,3})\)', value):
        value = '#' + ''.join(f'{int(part):02x}' for part in rgb.groups())
    match = re.fullmatch(r'#([0-9a-f]{3}|[0-9a-f]{6})', value)
    if not match: raise ValueError(f'Unsupported logo paint: {value}')
    digits = match.group(1)
    return '#' + (''.join(c * 2 for c in digits) if len(digits) == 3 else digits).upper()

def _declarations(text):
    return dict((k.strip(), v.strip()) for k, v in (d.split(':', 1) for d in text.split(';') if ':' in d))

def logo_tree(source):
    """Parse a logo file and resolve each node's own fill/stroke from attributes, classes and style."""
    source = re.sub(r'<!--.*?-->', '', re.sub(r'<\?xml [^?]*\?>', '', source), flags=re.S)
    source = re.sub(r'<!DOCTYPE svg PUBLIC [^<>\[\]]*>', '', source)
    if '<!' in source: raise ValueError('SVG declarations are not supported')
    root = ET.fromstring(source)
    rules = {}
    for style in (n for n in root.iter() if local_tag(n) == 'style'):
        for selectors, body in re.findall(r'([^{}]+)\{([^}]*)\}', style.text or ''):
            for selector in selectors.split(','):
                if not re.fullmatch(r'\s*\.[\w-]+\s*', selector): raise ValueError(f'Unsupported selector: {selector}')
                rules.setdefault(selector.strip()[1:], {}).update(_declarations(body))

    def own(node):
        declared = {k: node.get(k) for k in ('fill', 'stroke', 'clip-path', 'opacity', 'fill-opacity') if node.get(k)}
        for name in node.get('class', '').split(): declared.update(rules.get(name, {}))
        styled = _declarations(node.get('style', ''))
        # Figma writes the sRGB colour as an attribute and the same colour again in display-p3; use the first.
        declared.update({k: v for k, v in styled.items() if k not in declared or not v.startswith('color(display-p3')})
        return declared
    return root, own

def local_tag(node):
    return node.tag.rsplit('}', 1)[-1]

def single_ink(source, current=False):
    """The one colour a one-ink logo file paints, resolving classes, inheritance and gradients.

    Unpainted shapes count as SVG's default black. Clip paths and masks are geometry,
    not paint. Anything unexpected stops rather than guessing. With current=True a
    file painted only in currentColor counts as one ink (artwork, never ink evidence).
    """
    root, own = logo_tree(source)
    ids = {n.get('id'): n for n in root.iter() if n.get('id')}
    paints = set()

    def add(value):
        value = value.strip()
        if value.lower() in ('none', 'transparent'): return
        if match := re.fullmatch(r'url\(#([\w.-]+)\)', value):
            gradient = ids.get(match.group(1))
            if gradient is None or local_tag(gradient) not in ('linearGradient', 'radialGradient'):
                raise ValueError(f'Unsupported paint reference: {value}')
            for stop in (n for n in gradient.iter() if local_tag(n) == 'stop'):
                add(_declarations(stop.get('style', '')).get('stop-color', stop.get('stop-color', 'black')))
            return
        paints.add(paint_hex(value, current))

    def visit(node, inherited):
        tag = local_tag(node)
        if tag in INK_SKIPPED: return
        if tag not in INK_SHAPES | {'svg', 'g'}: raise ValueError(f'Unsupported logo element: {tag}')
        current = {**inherited, **{k: v for k, v in own(node).items() if k in ('fill', 'stroke')}}
        if tag in INK_SHAPES:
            add(current.get('fill', 'black'))
            add(current.get('stroke', 'none'))
        for child in node: visit(child, current)

    visit(root, {})
    if len(paints) != 1: raise ValueError(f'Expected one ink, found {sorted(paints)}')
    return paints.pop()

def monochrome_colours(brand):
    """The custom black and/or white a brand publishes, each painted alone by every file of that ink."""
    inks = {}
    for ink, files in brand.get('inks', {}).items():
        if ink not in DEFAULT_INKS or not files: raise ValueError(f'Unknown or empty ink {ink} for {brand["name"]}')
        values = {single_ink(verified_content(entry)) for entry in files.values()}
        if len(values) != 1: raise ValueError(f'Inconsistent {ink} ink in {brand["name"]} kit: {sorted(values)}')
        inks[ink] = values.pop()
        if inks[ink] == DEFAULT_INKS[ink]: raise ValueError(f'{brand["name"]} {ink} is the default; omit it')
    return inks

def colour_theme(content):
    values = dict(re.findall(r"export const (COLOR_[A-Z0-9_]+) = ['\"](#[0-9a-fA-F]{3,8})['\"];", content))
    def hex(value):
        value = value[1:]
        if len(value) in (3, 4): value = ''.join(c*2 for c in value)
        if len(value) not in (6, 8): raise ValueError('Invalid source colour')
        return '#'+value.upper()
    primary = hex(values['COLOR_PRIMARY'])
    palette = list(dict.fromkeys([primary, *(hex(value) for value in values.values())]))
    # White there is the tile LobeHub draws the logo on, never the brand's main colour.
    if primary == '#FFFFFF': return {'colourTheme': palette[1:]}
    return {'primaryColour': primary, 'colourTheme': palette}

def colour_themes():
    source = json.loads((ROOT/'sources/lobehub-colours.json').read_text())
    if source['commit'] != json.loads((ROOT/'sources/lobehub.json').read_text())['commit']:
        raise ValueError('Colour definitions must use the reviewed artwork revision; run sync:colours')
    themes = {}
    for id, entry in source['files'].items():
        themes[id] = colour_theme(verified_content(entry))
    return themes

def pull_request_metadata(upstream, themes):
    snapshot = json.loads((ROOT/'sources/lobehub-prs.json').read_text())
    names = {}
    for pr in snapshot['pullRequests']:
        for source in pr['files'].values(): verified_content(source)
        for id, entry in pr['icons'].items():
            if id in names: raise ValueError(f'Duplicate PR icon: {id}')
            if not entry.get('metadataOnly') and id in upstream:
                raise ValueError(f'{id} now exists upstream; reconcile its reviewed PR source')
            if entry.get('metadataOnly') and id not in upstream:
                raise ValueError(f'Missing original icon for PR metadata: {id}')
            upstream[id] = {**upstream.get(id, {}), **entry}
            names[id] = entry['name']
            themes[id] = colour_theme(pr['files'][f'src/{entry["componentName"]}/style.ts']['content'])
    return names

THEMES = {'light': 'dark', 'dark': 'light'}

def colour_file_themes(stem, files):
    """Which colour file suits which background, when a brand publishes one for each."""
    alternates = [theme for theme in THEMES if f'{stem}-color-{theme}.svg' in files]
    if not alternates: return {}
    if len(alternates) != 1: raise ValueError(f'{stem} needs one default colour file and one alternate')
    theme = alternates[0]
    return dict(sorted({theme: f'{stem}-color-{theme}.svg', THEMES[theme]: f'{stem}-color.svg'}.items(), reverse=True))

def one_fill(file):
    fills = set(re.findall(r'fill="(#[0-9A-F]{6})"', (ROOT / 'assets' / file).read_text()))
    return fills.pop() if len(fills) == 1 else None

def painted(file):
    """Every colour a logo file paints, as #RRGGBB."""
    values = re.findall(r'(?:fill|stroke|stop-color)="(#[0-9A-Fa-f]{3,6}|white|black)"', (ROOT / 'assets' / file).read_text())
    return {paint_hex(value) for value in values}

def reviewed_colours(brands):
    """Main colours approved from each brand's own sources, replacing the ones LobeHub records."""
    themes = {}
    for id, brand in brands.items():
        primary, palette = brand['primary'], brand['palette']
        if not brand['sources']: raise ValueError(f'{id} colours need a source')
        if not all(re.fullmatch(r'#[0-9A-F]{6}', colour) for colour in palette): raise ValueError(f'Invalid {id} palette')
        logo = {colour for source in brand['sources'] if source['kind'] == 'logo' for colour in source['colours']}
        inks = brand.get('monochrome', {})
        if inks.keys() - DEFAULT_INKS.keys() or not set(inks.values()) <= logo:
            raise ValueError(f"{id} black and white must be in the brand's own logo")
        inks = {'monochromeColours': inks} if inks else {}
        if primary is None:
            themes[id] = {'colourTheme': palette, **inks}
            continue
        if palette[:1] != [primary]: raise ValueError(f'{id} palette must start with its main colour')
        # A website colour is a hint: it may choose between a brand's colours, never add one.
        own = {colour for source in brand['sources'] if source['kind'] in ('logo', 'guideline', 'kit') for colour in source['colours']}
        if primary not in own and not brand.get('exception', '').strip():
            raise ValueError(f"{id} main colour {primary} is not in the brand's own logo, guideline or kit")
        themes[id] = {'primaryColour': primary, 'colourTheme': palette, **inks}
    return themes

def react_outputs(icons, svgs, upstream):
    names, files = {}, {}
    exports = ["'use client';", '// Generated by scripts/build.py. Do not edit.',
               "export {ProviderIcon} from './react-provider.js';"]
    types = ["import type {ForwardRefExoticComponent, RefAttributes, SVGProps} from 'react';",
             "import type {IconInk, IconStyle, IconTheme, ProviderIconTheme} from './index.js';", "import type {IconLayout} from './svg.js';",
             "export interface IconProps extends Omit<SVGProps<SVGSVGElement>, 'width' | 'height' | 'children' | 'dangerouslySetInnerHTML'> {",
             "  /** Height in pixels; width follows the artwork. Defaults to 24. */ size?: number;",
             "  mode?: IconStyle;", "  /** Brand black or white for monochrome artwork; omit to inherit currentColor. */ ink?: IconInk;",
             "  /** Background the colour artwork sits on, for brands that publish one logo for each. */ theme?: IconTheme;", "  /** Normally generated automatically. */ prefix?: string;", "}",
             "export type IconComponent = ForwardRefExoticComponent<IconProps & RefAttributes<SVGSVGElement>>;",
             "export interface ProviderIconProps extends IconProps {provider: string; artwork?: IconLayout; variant?: string}",
             "export const ProviderIcon: ForwardRefExoticComponent<ProviderIconProps & RefAttributes<SVGSVGElement>>;"]
    for id, entry in icons.items():
        name = COMPONENT_NAMES.get(id) or upstream.get(id, {}).get('componentName')
        if not name:
            title = upstream.get(id, {}).get('name', entry['name'])
            name = ''.join(part[:1].upper()+part[1:] for part in re.findall(r'[A-Za-z0-9]+', title))
        if not re.fullmatch(r'[A-Z][A-Za-z0-9]*', name or ''):
            raise ValueError(f'Add an explicit React component name for {id}')
        if name in names.values() or name in {'ProviderIcon', 'IconComponent', 'IconProps', 'ProviderIconProps'}:
            raise ValueError(f'Duplicate/reserved React component name {name}')
        names[id] = name
        artwork = {}
        for key, styles in {'icon': entry, **entry.get('artworks', {})}.items():
            artwork[key] = {k: svgs[v] for k, v in styles.items() if k in ('monochrome', 'color')}
            # The default colour file is already there; add only the other background's.
            if alternates := {theme: svgs[file] for theme, file in entry.get('colorThemes', {}).get(key, {}).items() if file != styles['color']}:
                artwork[key]['colorThemes'] = alternates
        files[f'react/{id}.js'] = ("'use client';\n// Generated by scripts/build.py. Do not edit.\n"
            + "import {createNamedIcon} from '../react-runtime.js';\n"
            + f'export const {name} = /* @__PURE__ */ createNamedIcon({json.dumps(name)}, '
            + json.dumps(artwork, separators=(',', ':')) + ', '
            + json.dumps({'primaryColour': entry.get('primaryColour'), 'colourTheme': entry['colourTheme'],
                          **{key: entry[key] for key in ('monochromeColours', 'primaryColours') if key in entry}}, separators=(',', ':')) + ');\n')
        exports.append(f"export {{{name}}} from './react/{id}.js';")
        members = ['Color', 'Avatar']
        if 'text' in artwork: members += ['Text', 'TextColor', 'Combine']
        if 'brand' in artwork: members += ['Brand', 'BrandColor']
        if 'text-cn' in artwork: members += ['TextCn', 'TextCnColor']
        types.append(f'export const {name}: IconComponent & ProviderIconTheme & {{' + ''.join(f'{key}: IconComponent; ' for key in members) + '};')
    files['react.js'] = '\n'.join(exports)+'\n'
    files['react.d.ts'] = '// Generated by scripts/build.py. Do not edit.\n'+'\n'.join(types)+'\n'
    files['react-names.js'] = '// Generated by scripts/build.py. Do not edit.\nexport const providerIconComponentNames = Object.freeze('+json.dumps(names, separators=(',',':'))+');\n'
    return files

def outputs():
    icons, svgs = {}, {}
    discovery = discovery_metadata()
    themes = colour_themes()
    source = json.loads((ROOT/'sources/lobehub.json').read_text())
    upstream = source['icons']
    reviewed_names = pull_request_metadata(upstream, themes)
    inspiration = json.loads((ROOT / 'sources/inspiration.json').read_text())
    for id, entry in inspiration['icons'].items():
        verified_content(entry['source'])
        if id in upstream:
            raise ValueError(f'Duplicate artwork source for {id}; reconcile before importing')
        upstream[id] = {'name': entry['name'], 'componentName': entry['componentName'], 'artworks': {}}
        reviewed_names[id] = entry['name']
        repository = inspiration['repositories'][entry['repository']]
        discovery[id] = {'searchTerms': [entry['name']],
            'upstreamUrl': f'{repository["url"]}/blob/{repository["commit"]}/{entry["source"]["path"]}'}
    for id, artworks in inspiration.get('artworks', {}).items():
        for kind, entry in artworks.items():
            verified_content(entry['source'])
            if kind in upstream[id]['artworks']:
                raise ValueError(f'Duplicate {kind} artwork for {id}; reconcile before importing')
            upstream[id]['artworks'][kind] = {'color': f'{id}-{kind}-color.svg', 'monochrome': f'{id}-{kind}.svg'}
    # Brand-owner kits may replace artwork files (then link the kit) or only supply
    # the brand's own monochrome inks; neither changes catalogue identity.
    for id, brand in json.loads((ROOT / 'sources/official.json').read_text())['brands'].items():
        if not (ROOT / 'assets' / f'{id}.svg').exists(): raise ValueError(f'Unknown brand kit id: {id}')
        files = brand.get('files', {})
        for entry in files.values(): verified_content(entry)
        if brand.get('newIcon'):
            # An icon only a brand owner's own files supply, such as a renamed brand's new ID.
            if id in upstream or f'{id}.svg' not in files: raise ValueError(f'{id} is not a new kit-only icon')
            upstream[id] = {'name': brand['name'], 'artworks': {}}
            discovery[id] = {**({'fullName': brand['fullName']} if 'fullName' in brand else {}), 'searchTerms': [brand['name']]}
        for kind in ('text', 'brand'):
            styles = {style: file for style, file in (('color', f'{id}-{kind}-color.svg'), ('monochrome', f'{id}-{kind}.svg')) if file in files}
            if not styles: continue
            known = upstream.setdefault(id, {'name': brand['name'], 'artworks': {}})['artworks']
            known[kind] = {**known.get(kind, {}), **styles}
            if 'monochrome' not in known[kind]: raise ValueError(f'{id} {kind} artwork needs a monochrome file')
        if files:
            discovery[id] = {**discovery.get(id, {'searchTerms': []}), 'upstreamUrl': brand['page']}
        # A theme describes the colour artwork, so a kit that replaces it replaces the theme:
        # the kit colour file's one fill, or none. Never keep a retired logo's colours,
        # unless the brand still uses them (recorded with a reason).
        if 'keepTheme' in brand:
            if not brand['keepTheme'].strip() or not themes.get(id, {}).get('primaryColour'): raise ValueError(f'{id} has no theme to keep')
        elif f'{id}-color.svg' in files or (f'{id}.svg' in files and not (ROOT / 'assets' / f'{id}-color.svg').exists()):
            entry = files.get(f'{id}-color.svg', {})
            fill = one_fill(f'{id}-color.svg') if entry.get('style') == 'color' and 'remove' not in entry else None
            themes[id] = {'primaryColour': fill, 'colourTheme': [fill]} if fill else {'colourTheme': []}
        # Kept apart from artworks, whose values are plain file names in every 1.x manifest.
        pairs = {kind: pair for kind, stem in (('icon', id), ('text', f'{id}-text'), ('brand', f'{id}-brand'))
                 if (pair := colour_file_themes(stem, files))}
        if pairs and 'icon' not in pairs: raise ValueError(f'{id} needs light and dark colour icons too')
        if pair := pairs.get('icon'):
            # Files that paint several colours name their main one, which must be in the file.
            chosen = brand.get('mainColours', {})
            primaries = {theme: chosen.get(theme) or one_fill(file) for theme, file in pair.items()}
            for theme, file in pair.items():
                if primaries[theme] not in painted(file): raise ValueError(f'{id} {theme} colour file needs a main colour it paints')
            themes[id] = {**themes[id], 'primaryColours': primaries, 'colorThemes': pairs}
            if chosen:
                default = primaries[next(theme for theme, file in pair.items() if file == f'{id}-color.svg')]
                themes[id].update(primaryColour=default, colourTheme=[default, *sorted(painted(f'{id}-color.svg') - {default})])
        if colours := monochrome_colours(brand):
            themes[id] = {**themes.get(id, {'colourTheme': []}), 'monochromeColours': colours}
    for id, theme in reviewed_colours(json.loads((ROOT / 'sources/brand-colours.json').read_text())['brands']).items():
        if not (ROOT / 'assets' / f'{id}.svg').exists(): raise ValueError(f'Unknown colour id: {id}')
        if 'primaryColours' in themes.get(id, {}): raise ValueError(f'{id} takes its main colours from its light and dark logos')
        kept = {key: value for key, value in themes.get(id, {}).items() if key not in ('primaryColour', 'colourTheme')}
        themes[id] = {**theme, **kept}
    extras = {file for entry in upstream.values()
              for artwork, styles in entry['artworks'].items() if artwork != 'icon'
              for file in styles.values()}
    for file in sorted((ROOT/'assets').glob('*.svg')):
        source = file.read_text()
        svgs[file.name] = inline(source)
        if re.search(r'-color(-light|-dark)?$', file.stem) or file.name in extras: continue
        title = ET.fromstring(source).find('{http://www.w3.org/2000/svg}title')
        name = title.text if title is not None else upstream.get(file.stem, {}).get('name', file.stem.replace('-', ' ').title())
        name = reviewed_names.get(file.stem, name)
        if file.stem == 'openai': name = 'ChatGPT / OpenAI'
        entry = {'name': name, 'monochrome':file.name, 'alternatives':[file.stem],
                 **discovery.get(file.stem, {'searchTerms': []}),
                 **themes.get(file.stem, {'colourTheme': []})}
        if (ROOT/'assets'/f'{file.stem}-color.svg').exists(): entry['color'] = f'{file.stem}-color.svg'
        artworks = {key: value for key, value in upstream.get(file.stem, {}).get('artworks', {}).items() if key != 'icon'}
        if artworks: entry['artworks'] = artworks
        icons[file.stem] = entry
    companies = json.loads((ROOT / 'sources/companies.json').read_text())['companies']
    groups = GROUPS + [company['icons'] for company in companies.values()]
    linked = [key for group in groups for key in group]
    assert len(linked) == len(set(linked)), 'An icon belongs to one group only'
    for group in groups:
        for key in group: icons[key]['alternatives'] = list(group)
    for name, company in companies.items():
        assert set(company.get('sources', {})) <= set(company['icons']), f'{name}: a source must be for one of its icons'
        for key in company['icons']: icons[key]['company'] = name
    assert all(value in icons for value in ALIASES.values())
    assert not set(ALIASES) & set(icons), 'Aliases must not shadow actual icons'
    referenced = {file for entry in icons.values()
                  for artwork in [entry, *entry.get('artworks', {}).values()]
                  for style, file in artwork.items() if style in ('monochrome', 'color')}
    referenced |= {file for entry in icons.values() for pair in entry.get('colorThemes', {}).values()
                   for file in pair.values()}
    assert referenced == set(svgs), 'Every SVG must have a catalogue entry'
    manifest = {'version':1, 'packageVersion':json.loads((ROOT/'package.json').read_text())['version'], 'icons':icons, 'aliases':ALIASES}
    return {
        'manifest.json':json.dumps(manifest, indent=2)+'\n',
        'manifest.js':'// Generated by scripts/build.py. Do not edit.\nexport const catalog = '+json.dumps(manifest, separators=(',',':'))+';\n',
        'svg-data.js':'// Generated by scripts/build.py. Do not edit.\nexport const svg = '+json.dumps(svgs,separators=(',',':'))+';\n',
        **react_outputs(icons, svgs, upstream),
    }

if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');args=p.parse_args()
    for name,content in outputs().items():
        path=ROOT/name
        if args.check:
            assert path.read_text() == content, f'{name} is out of date; run npm run build'
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
