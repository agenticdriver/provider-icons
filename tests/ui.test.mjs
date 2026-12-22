import test from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {JSDOM} from 'jsdom';
import * as React from 'react';
import {renderToString, renderToStaticMarkup} from 'react-dom/server';
import {build} from 'esbuild';
import ts from 'typescript';
import {providerIcons, providerIconComponentNames, providerIconTheme} from '../index.js';
import {providerIconSvg} from '../svg.js';
import {createProviderIcon, mountProviderIcon} from '../dom.js';
import * as components from '../react.js';

const root = fileURLToPath(new URL('../', import.meta.url));
const document = new JSDOM('<div id="icon">Placeholder</div>').window.document;
const parse = svg => new JSDOM(svg, {contentType: 'image/svg+xml'}).window.document;

test('source-defined colour themes are immutable and available without React', () => {
  const claude = providerIconTheme('claude');
  assert.equal(claude.primaryColour, '#D97757');
  assert.equal(claude.colorPrimary, '#D97757');
  assert.deepEqual(claude.colourTheme, ['#D97757']);
  assert.equal(claude.colourTheme, claude.colorTheme);
  assert.equal(providerIconTheme('CHATGPT').primaryColour, '#000000');
  assert.equal(providerIconTheme('__proto__'), undefined);
  assert.equal(providerIconTheme('unknown'), undefined);
  assert.throws(() => claude.colourTheme.push('#123456'));
  for (const [id, entry] of Object.entries(providerIcons)) {
    const component = components[providerIconComponentNames[id]];
    assert.deepEqual(component.colourTheme, entry.colourTheme, id);
    assert.equal(component.primaryColour, entry.primaryColour, id);
    assert.equal(component.colorPrimary, entry.primaryColour, id);
    assert.equal(component.colourTheme, component.colorTheme, id);
    assert.ok(Object.isFrozen(component.colourTheme));
    assert.equal(new Set(entry.colourTheme).size, entry.colourTheme.length);
    for (const colour of entry.colourTheme) assert.match(colour, /^#[0-9A-F]{6}(?:[0-9A-F]{2})?$/);
  }
});

function assertReferences(markup) {
  const ids = [...markup.matchAll(/\bid="([^"]+)"/g)].map(match => match[1]);
  assert.equal(ids.length, new Set(ids).size, 'IDs are unique across placements and layout parts');
  for (const [, id] of markup.matchAll(/url\(#([^)]+)\)/g)) assert.ok(ids.includes(id), `Missing ${id}`);
}

test('sized layouts retain real wordmark proportions and reject unavailable/invalid options', () => {
  const svg = parse(providerIconSvg('ppio', {artwork: 'combine', style: 'color', size: 56})).documentElement;
  assert.equal(svg.getAttribute('height'), '56');
  assert.equal(svg.getAttribute('width'), '182');
  assert.equal(svg.querySelectorAll('svg').length, 2);
  assert.equal(svg.querySelectorAll('text').length, 0, 'Vector wordmark, no substitute font');
  const missing = Object.entries(providerIcons).find(([, entry]) => !entry.artworks?.text)[0];
  assert.equal(providerIconSvg(missing, {artwork: 'combine'}), undefined);
  for (const size of [0, -1, NaN, Infinity, '24', '" onload="bad']) {
    assert.equal(providerIconSvg('ppio', {size}), undefined);
  }
  for (const artwork of ['__proto__', 'constructor', 'unknown']) assert.equal(providerIconSvg('ppio', {artwork}), undefined);
  assert.equal(providerIconSvg('ppio', {artwork: 'combine', prefix: '" onload="bad'}), undefined);
  const first = providerIconSvg('gemini', {artwork: 'combine', style: 'color'});
  const second = providerIconSvg('gemini', {artwork: 'avatar', style: 'color'});
  assertReferences(first + second);
});

test('a theme picks the colour logo made for that background', () => {
  const colour = options => providerIconSvg('openrouter', {style: 'color', ...options});
  assert.match(colour({}), /#C8FF00/);
  assert.equal(colour({theme: 'dark', prefix: 'p'}), colour({prefix: 'p'}));
  assert.match(colour({theme: 'light'}), /#7624F4/);
  assert.match(colour({theme: 'light', artwork: 'avatar'}), /#7624F4/);
  assert.equal(colour({theme: 'sepia'}), undefined);
  assert.equal(providerIconSvg('openrouter', {theme: 'light', prefix: 'p'}), providerIconSvg('openrouter', {prefix: 'p'}), 'Monochrome ignores it');
  assert.equal(providerIconSvg('claude', {style: 'color', theme: 'light', prefix: 'p'}), providerIconSvg('claude', {style: 'color', prefix: 'p'}));
  const combined = providerIconSvg('litellm', {style: 'color', artwork: 'combine', theme: 'dark'});
  assert.match(combined, /#FFFFFF/);
  assert.doesNotMatch(combined, /#0117BE/, 'The wordmark follows the theme too');
  assert.deepEqual(components.OpenRouter.primaryColours, {light: '#7624F4', dark: '#C8FF00'});
  assert.deepEqual(providerIconTheme('openrouter').primaryColours, components.OpenRouter.primaryColours);
  for (const [theme, expected] of [['light', /#7624F4/], ['dark', /#C8FF00/]]) {
    const markup = renderToStaticMarkup(React.createElement(components.OpenRouter.Color, {theme}));
    assert.match(markup, expected);
    assert.doesNotMatch(markup, /theme=/);
  }
});

test('brand ink colours monochrome marks only when asked', () => {
  const inks = node => [...node.querySelectorAll('svg')].concat(node.matches('svg') ? [node] : [])
    .map(svg => svg.getAttribute('color')).filter(Boolean);
  for (const [id, artwork] of [['ideogram', 'icon'], ['ideogram', 'text'], ['claude', 'combine']]) {
    assert.doesNotMatch(providerIconSvg(id, {artwork, prefix: 'p'}), /\scolor="/, 'No ink keeps currentColor output');
  }
  assert.deepEqual(providerIconTheme('ideogram').monochromeColours, {black: '#232425', white: '#FFF9F4'});
  assert.equal(providerIconTheme('claude').monochromeColours, undefined);
  for (const [ink, colour] of [['black', '#232425'], ['white', '#FFF9F4']]) {
    for (const artwork of ['icon', 'text']) {
      assert.deepEqual(inks(parse(providerIconSvg('ideogram', {artwork, ink})).documentElement), [colour], artwork);
    }
    // Combine colours logo and wordmark; Avatar keeps its currentColor disc.
    assert.deepEqual(inks(parse(providerIconSvg('ideogram', {artwork: 'combine', ink})).documentElement), [colour, colour]);
    const avatar = parse(providerIconSvg('ideogram', {artwork: 'avatar', ink})).documentElement;
    assert.deepEqual(inks(avatar), [colour]);
    assert.equal(avatar.querySelector('circle').getAttribute('fill'), 'currentColor');
    // No colour artwork: mode colour falls back to the inked monochrome mark.
    assert.deepEqual(inks(parse(providerIconSvg('ideogram', {style: 'color', ink})).documentElement), [colour]);
  }
  // A brand may publish one custom ink; the other stays pure.
  assert.deepEqual(providerIconTheme('firecrawl').monochromeColours, {black: '#262626'});
  assert.deepEqual(inks(parse(providerIconSvg('firecrawl', {ink: 'black'})).documentElement), ['#262626']);
  assert.deepEqual(inks(parse(providerIconSvg('firecrawl', {ink: 'white'})).documentElement), ['#FFFFFF']);
  assert.deepEqual(providerIconTheme('zapier').monochromeColours, {white: '#FFFEFB'});
  assert.deepEqual(inks(parse(providerIconSvg('zapier', {ink: 'black'})).documentElement), ['#000000']);
  assert.deepEqual(inks(parse(providerIconSvg('zapier', {ink: 'white'})).documentElement), ['#FFFEFB']);
  assert.deepEqual(inks(parse(providerIconSvg('claude', {ink: 'white'})).documentElement), ['#FFFFFF']);
  assert.deepEqual(inks(parse(providerIconSvg('claude', {ink: 'black'})).documentElement), ['#000000']);
  assert.deepEqual(inks(parse(providerIconSvg('claude', {style: 'color', ink: 'black'})).documentElement), [], 'Colour artwork keeps its own colours');
  for (const ink of ['grey', '#232425', '" onload="bad', null]) assert.equal(providerIconSvg('ideogram', {ink}), undefined);
  const named = renderToStaticMarkup(React.createElement(components.Ideogram, {ink: 'white'}));
  assert.match(named, /color="#FFF9F4"/);
  assert.equal(renderToStaticMarkup(React.createElement(components.Ideogram, {ink: 'white', style: {color: 'red'}})).match(/style="([^"]*)"/)[1].includes('color:red'), true);
  assert.match(renderToStaticMarkup(React.createElement(components.ProviderIcon, {provider: 'ideogram', artwork: 'text', ink: 'black'})), /color="#232425"/);
  assert.deepEqual(components.Ideogram.monochromeColours, {black: '#232425', white: '#FFF9F4'});
  assert.ok(Object.isFrozen(components.Ideogram.monochromeColours));
  assert.equal(components.Claude.monochromeColours, undefined);
  assert.equal(createProviderIcon('ideogram', {document, ink: 'white'}).getAttribute('color'), '#FFF9F4');
});

test('DOM helpers mount complete, accessible SVGs with no user stylesheet or ID management', () => {
  const icon = mountProviderIcon('#icon', 'ppio', {document, artwork: 'combine', style: 'color', size: 56, label: 'PPIO'});
  assert.equal(icon, document.querySelector('#icon > svg'));
  assert.equal(icon.getAttribute('height'), '56');
  assert.equal(icon.getAttribute('width'), '182');
  assert.equal(icon.getAttribute('role'), 'img');
  assert.equal(icon.getAttribute('aria-label'), 'PPIO');
  assert.equal(icon.hasAttribute('aria-hidden'), false);
  assert.equal(mountProviderIcon('#icon', 'unknown', {document}), undefined);
  assert.equal(document.querySelector('#icon > svg'), icon, 'Unavailable icon leaves the placeholder intact');
  assert.equal(mountProviderIcon('#missing', 'ppio', {document}), undefined);
  const target = new JSDOM('<div></div>').window.document.querySelector('div');
  const other = mountProviderIcon(target, 'gemini', {style: 'color', artwork: 'avatar'});
  assert.equal(other.ownerDocument, target.ownerDocument);
  assert.equal(other.getAttribute('height'), '24');
  assert.equal(other.getAttribute('aria-hidden'), 'true');
  const labelled = createProviderIcon('openai', {document, label: '<script>"bad"</script>', className: 'brand'});
  assert.equal(labelled.querySelector('script'), null);
  assert.equal(labelled.getAttribute('class'), 'brand');
  assertReferences(other.outerHTML + createProviderIcon('gemini', {document, style: 'color'}).outerHTML);
});

test('each named React export exposes only the artwork supplied by its catalogue entry', () => {
  for (const [id, entry] of Object.entries(providerIcons)) {
    const Component = components[providerIconComponentNames[id]];
    assert.ok(Component, `Missing ${id} component`);
    const members = {Color: 'icon', Avatar: 'avatar'};
    if (entry.artworks?.text) Object.assign(members, {Text: 'text', TextColor: 'text', Combine: 'combine'});
    if (entry.artworks?.brand) Object.assign(members, {Brand: 'brand', BrandColor: 'brand'});
    if (entry.artworks?.['text-cn']) Object.assign(members, {TextCn: 'text-cn', TextCnColor: 'text-cn'});
    assert.equal(Boolean(Component.Combine), Boolean(entry.artworks?.text));
    for (const name of ['default', ...Object.keys(members)]) {
      const markup = renderToStaticMarkup(React.createElement(name === 'default' ? Component : Component[name], {size: 32}));
      assert.match(markup, /^<svg\b/, `${id}.${name}`);
      assert.match(markup, /height="32"/);
      assert.doesNotMatch(markup, /__AD_ICON__|NaN|<script/);
      assertReferences(markup);
    }
  }
});

test('React components provide sizing, colour, labels and dynamic selection', () => {
  const markup = renderToStaticMarkup(React.createElement(components.PPIO.Combine, {size: 56, mode: 'color', 'aria-label': 'PPIO', className: 'test'}));
  const svg = parse(markup).documentElement;
  assert.equal(svg.getAttribute('width'), '182');
  assert.equal(svg.getAttribute('height'), '56');
  assert.equal(svg.getAttribute('role'), 'img');
  assert.equal(svg.hasAttribute('aria-hidden'), false);
  assert.equal(svg.getAttribute('class'), 'test');
  const pair = renderToStaticMarkup(React.createElement(React.Fragment, null,
    React.createElement(components.Gemini.Combine, {mode: 'color'}),
    React.createElement(components.Gemini.Color)));
  assertReferences(pair);
  assert.match(pair, /url\(#/);
  const dynamic = renderToStaticMarkup(React.createElement(components.ProviderIcon, {provider: 'claude', variant: 'claude-code', mode: 'color', artwork: 'avatar'}));
  assert.match(dynamic, /<circle/);
  assert.equal(renderToStaticMarkup(React.createElement(components.ProviderIcon, {provider: 'unavailable'})), '');
  assert.equal(renderToStaticMarkup(React.createElement(components.Claude, {size: -1})), '');
});

test('named imports bundle only their selected artwork', async () => {
  const result = await build({stdin: {contents: "import {Claude} from './react.js'; export default Claude.Combine;", resolveDir: root}, bundle: true, write: false, format: 'esm', minify: true, metafile: true, external: ['react'], logLevel: 'silent'});
  const inputs = Object.keys(Object.values(result.metafile.outputs)[0].inputs);
  assert.ok(inputs.some(file => file.endsWith('react/claude.js')));
  assert.ok(!inputs.some(file => file.endsWith('react/openai.js')));
  assert.ok(!inputs.some(file => file.endsWith('svg-data.js')));
  assert.ok(result.outputFiles[0].contents.length < 50_000, 'A named icon must not bundle the full catalogue');
});

test('copyable public API examples pass strict TypeScript', () => {
  const filename = path.join(root, 'work/example.tsx');
  const source = `import {PPIO, Claude, OpenAI, Ideogram, ProviderIcon} from '@agenticdriver/provider-icons/react';
import {mountProviderIcon, createProviderIcon} from '@agenticdriver/provider-icons/dom';
import {providerIconSvg} from '@agenticdriver/provider-icons/svg';
import {providerIconTheme, providerIcons, searchProviderIcons, resolveProviderIcon} from '@agenticdriver/provider-icons';
export const Example = () => <><PPIO.Combine size={56} mode="color" /><Claude.Color size={24} /><OpenAI.Text /><ProviderIcon provider="ppio" artwork="combine" mode="color" /></>;
mountProviderIcon('#icon', 'ppio', {artwork: 'combine', size: 56});
const svg: SVGSVGElement | undefined = createProviderIcon('claude', {label: 'Claude'});
const text: string | undefined = providerIconSvg('ppio', {artwork: 'combine', size: 56});
const primary: string | undefined = Claude.primaryColour;
const palette: readonly string[] = Claude.colourTheme;
const alias: string | undefined = Claude.colorPrimary;
const theme = providerIconTheme('claude');
export const Inked = () => <><Ideogram ink="white" /><ProviderIcon provider="ideogram" artwork="text" ink="black" /></>;
const brandBlack: string | undefined = Ideogram.monochromeColours?.black;
const inkedSvg: string | undefined = providerIconSvg('ideogram', {ink: 'white'});
// @ts-expect-error ink is black or white
export const BadInk = () => <Ideogram ink="grey" />;
const entry = providerIcons.openai;
const alternatives: readonly string[] = entry.alternatives;
// @ts-expect-error catalogue alternatives are immutable
entry.alternatives.push('claude');
// @ts-expect-error artwork filenames are immutable
entry.artworks!.text!.monochrome = 'missing.svg';
// @ts-expect-error search exposes the same immutable metadata
searchProviderIcons('openai')[0].artworks!.text!.color = 'missing.svg';
// @ts-expect-error catalogue identity is immutable
entry.name = 'changed';
resolveProviderIcon('openai')!.alternatives.push('consumer-owned copy');
// @ts-expect-error unavailable artwork must not be advertised
export const Missing = () => <OpenAI.TextCn />;
// @ts-expect-error React takes CSS style separately from icon mode
export const Invalid = () => <Claude style="color" />;`;
  const options = {strict: true, noEmit: true, skipLibCheck: true, jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.ESNext, moduleResolution: ts.ModuleResolutionKind.Bundler, target: ts.ScriptTarget.ES2022};
  const host = ts.createCompilerHost(options), original = host.getSourceFile;
  host.getSourceFile = (file, ...args) => file === filename ? ts.createSourceFile(file, source, ts.ScriptTarget.ES2022, true) : original(file, ...args);
  const diagnostics = ts.getPreEmitDiagnostics(ts.createProgram([filename], options, host));
  assert.deepEqual(diagnostics.map(d => ts.flattenDiagnosticMessageText(d.messageText, '\n')), []);
});

test('React hydration keeps gradient IDs and refs stable', async () => {
  const ref = React.createRef();
  const app = React.createElement(React.Fragment, null,
    React.createElement(components.Gemini.Combine, {mode: 'color', ref}),
    React.createElement(components.Gemini.Color));
  const html = renderToString(app);
  const dom = new JSDOM(`<div id="app">${html}</div>`, {pretendToBeVisual: true});
  const beforeHydration = dom.window.document.querySelector('#app').innerHTML;
  const previous = new Map(['window', 'document', 'IS_REACT_ACT_ENVIRONMENT'].map(key => [key, Object.getOwnPropertyDescriptor(globalThis, key)]));
  Object.defineProperties(globalThis, {window: {value: dom.window, configurable: true}, document: {value: dom.window.document, configurable: true}, IS_REACT_ACT_ENVIRONMENT: {value: true, configurable: true}});
  let mounted;
  try {
    const {hydrateRoot} = await import('react-dom/client');
    const errors = [];
    await React.act(async () => { mounted = hydrateRoot(dom.window.document.querySelector('#app'), app, {onRecoverableError: error => errors.push(error.message)}); });
    assert.deepEqual(errors, []);
    assert.equal(dom.window.document.querySelector('#app').innerHTML, beforeHydration);
    assert.equal(ref.current.tagName, 'svg');
    assertReferences(html);
  } finally {
    if (mounted) await React.act(async () => mounted.unmount());
    dom.window.close();
    for (const [key, descriptor] of previous) descriptor ? Object.defineProperty(globalThis, key, descriptor) : delete globalThis[key];
  }
});
