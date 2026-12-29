// Writes the Iconify npm package to work/packages/iconify/. See packages/iconify/README.md.
import assert from 'node:assert/strict';
import {cpSync, mkdirSync, readFileSync, rmSync, writeFileSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
// assets/ with editor metadata and layout styles removed and ids marked; `npm test` proves it is current.
import {svg as artwork} from '../svg-data.js';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const target = join(root, 'work/packages/iconify');
const json = path => JSON.parse(readFileSync(join(root, path), 'utf8'));

export const PACKAGE = '@agenticdriver/provider-icons-iconify';
export const PREFIX = 'provider-icons';
export const COLOUR_PREFIX = `${PREFIX}-color`;
const NAME = /^[a-z0-9]+(-[a-z0-9]+)*$/; // Iconify's matchIconName
const CATEGORIES = {model: 'Models', provider: 'Providers', application: 'Applications'};
const SUFFIXES = {'': 'Logo', brand: 'Logo with name', text: 'Wordmark', 'text-cn': 'Chinese wordmark'};
const THEMES = {light: 'For light backgrounds', dark: 'For dark backgrounds'};
// These describe the page the SVG sits in, or repeat the viewBox.
const DROPPED = new Set(['xmlns', 'viewBox', 'width', 'height', 'x', 'y', 'id', 'aria-hidden', 'focusable']);

/** Darkness becomes text-colour opacity, as in scripts/sync_inspiration.py: black on white looks the same as the source. */
function followText(body, id, [x, y, width, height]) {
  const area = `x="${x}" y="${y}" width="${width}" height="${height}"`;
  return `<defs><filter id="${id}ink" filterUnits="userSpaceOnUse" ${area} color-interpolation-filters="sRGB"><feColorMatrix values="-1 0 0 0 1 0 -1 0 0 1 0 0 -1 0 1 0 0 0 1 0"/></filter>`
    + `<mask id="${id}mask" maskUnits="userSpaceOnUse" ${area} style="mask-type:luminance"><g filter="url(#${id}ink)">${body}</g></mask></defs>`
    + `<rect ${area} fill="currentColor" mask="url(#${id}mask)"/>`;
}

function hasFixedColour(body) {
  const drawn = body.replace(/<(mask|clipPath|filter)\b[\s\S]*?<\/\1>/g, '');
  return [...drawn.matchAll(/\s(?:fill|stroke|stop-color)="([^"]+)"/g)].some(([, paint]) => !/^(?:none|inherit|currentColor|url\(.*\))$/.test(paint));
}

function iconData(file, name, prefix) {
  const source = artwork[file];
  assert.ok(source, `No artwork for ${file}; run npm run build`);
  const [, attributes, content] = source.match(/^<svg\b([^>]*)>([\s\S]*)<\/svg>$/);
  const box = attributes.match(/\sviewBox="([^"]+)"/)[1].trim().split(/[\s,]+/).map(Number);
  assert.ok(box.length === 4 && box.every(Number.isFinite) && box[2] > 0 && box[3] > 0, `Bad viewBox in ${file}`);
  const [left, top, width, height] = box;
  // Iconify supplies its own <svg>, so paint set on the source root moves to a group.
  const kept = [...attributes.matchAll(/\s([\w:-]+)="[^"]*"/g)].filter(([, key]) => !DROPPED.has(key)).map(([text]) => text).join('');
  const id = `${prefix}-${name}--`; // No icon name contains --, so ids cannot clash between icons.
  let body = (kept ? `<g${kept}>${content.trim()}</g>` : content.trim()).replaceAll('__AD_ICON__', id);
  // Iconify's CSS tools fill any icon containing "currentColor" with one colour. SVG ignores the
  // keyword's case, so lower case keeps every colour of a logo that is only partly text-coloured.
  if (prefix === COLOUR_PREFIX) { if (hasFixedColour(body)) body = body.replaceAll('currentColor', 'currentcolor'); }
  else if (!body.includes('currentColor')) body = followText(body, id, box);
  return {body, ...(left && {left}), ...(top && {top}), width, height};
}

function add(set, name, value) {
  assert.match(name, NAME, `${name} is not an Iconify name`);
  assert.ok(!(name in set.icons) && !(name in set.aliases), `Two icons are called ${set.prefix}:${name}`);
  if (value.parent) set.aliases[name] = value;
  else set.icons[name] = value;
}

/** The monochrome and colour sets, each as {icons, info, metadata}. */
export function buildSets(manifest, version) {
  const sets = {
    monochrome: {prefix: PREFIX, icons: {}, aliases: {}, categories: {}},
    color: {prefix: COLOUR_PREFIX, icons: {}, aliases: {}, categories: {}},
  };
  const aliases = Object.entries(manifest.aliases);
  for (const [id, entry] of Object.entries(manifest.icons)) {
    for (const [artworkName, files] of Object.entries({'': entry, ...entry.artworks})) {
      const suffix = artworkName && `-${artworkName}`;
      for (const style of ['monochrome', 'color']) {
        if (!files[style]) continue;
        const set = sets[style];
        const names = [suffix];
        add(set, id + suffix, iconData(files[style], id + suffix, set.prefix));
        const themes = style === 'color' ? entry.colorThemes?.[artworkName || 'icon'] ?? {} : {};
        for (const [theme, file] of Object.entries(themes)) {
          const name = `${id}${suffix}-${theme}`;
          names.push(`${suffix}-${theme}`);
          add(set, name, file === files.color ? {parent: id + suffix} : iconData(file, name, set.prefix));
        }
        for (const [alias, owner] of aliases) {
          if (owner === id) for (const ending of names) add(set, alias + ending, {parent: id + ending});
        }
        const category = CATEGORIES[entry.category];
        if (category) (set.categories[category] ??= []).push(...names.map(ending => id + ending));
      }
    }
  }
  const sorted = value => Object.fromEntries(Object.entries(value).sort(([a], [b]) => a < b ? -1 : 1));
  return Object.fromEntries(Object.entries(sets).map(([style, set]) => {
    const colour = style === 'color';
    return [style, {
      icons: {prefix: set.prefix, icons: sorted(set.icons), aliases: sorted(set.aliases)},
      info: {
        prefix: set.prefix, name: colour ? 'Provider Icons Color' : 'Provider Icons',
        total: Object.keys(set.icons).length, version,
        author: {name: 'AgenticDriver', url: 'https://github.com/agenticdriver/provider-icons'},
        license: {title: 'MIT', spdx: 'MIT', url: 'https://github.com/agenticdriver/provider-icons/blob/main/LICENSE'},
        samples: ['claude', 'openai', 'gemini', 'qwen', 'mistral', 'deepseek'].filter(name => name in set.icons),
        category: 'Logos', palette: colour,
      },
      metadata: {categories: sorted(set.categories), suffixes: colour ? {...SUFFIXES, ...THEMES} : SUFFIXES},
    }];
  }));
}

const loader = {
  'index.mjs': `import icons from './icons.json' with {type: 'json'};
import info from './info.json' with {type: 'json'};
import metadata from './metadata.json' with {type: 'json'};

const chars = {};
export {icons, info, metadata, chars};
`,
  'index.js': `exports.icons = require('./icons.json');
exports.info = require('./info.json');
exports.metadata = require('./metadata.json');
exports.chars = {};
`,
  'index.d.ts': `import type {IconifyChars, IconifyInfo, IconifyJSON, IconifyMetaData} from '@iconify/types';

export type {IconifyChars, IconifyInfo, IconifyJSON, IconifyMetaData};

export declare const icons: IconifyJSON;
export declare const info: IconifyInfo;
export declare const metadata: IconifyMetaData;
export declare const chars: IconifyChars;
`,
};

function packageJson(library) {
  const entry = folder => ({types: `${folder}/index.d.ts`, require: `${folder}/index.js`, import: `${folder}/index.mjs`});
  return {
    name: PACKAGE, version: library.version,
    description: 'AI provider and product icons in Iconify format, for Vue, Svelte, Tailwind CSS and other Iconify tools',
    license: library.license, homepage: library.homepage, bugs: library.bugs,
    repository: {...library.repository, directory: 'packages/iconify'},
    keywords: ['iconify', 'icons', 'svg', 'vue', 'svelte', 'tailwindcss', 'ai', 'providers', 'logos'],
    main: 'index.js', module: 'index.mjs', types: 'index.d.ts',
    exports: {'.': entry('.'), './color': entry('./color'), './*': './*'},
    iconSet: {icons: 'icons.json', info: 'info.json', metadata: 'metadata.json'},
    sideEffects: false,
    dependencies: {'@iconify/types': '^2.0.0'},
    publishConfig: library.publishConfig,
  };
}

function build() {
  const library = json('package.json'), manifest = json('manifest.json');
  assert.equal(manifest.packageVersion, library.version, 'Run npm run build after changing the version');
  rmSync(target, {recursive: true, force: true});
  const write = (path, value) => {
    mkdirSync(dirname(join(target, path)), {recursive: true});
    writeFileSync(join(target, path), typeof value === 'string' ? value : `${JSON.stringify(value, null, path.endsWith('icons.json') ? 0 : 2)}\n`);
  };
  write('package.json', packageJson(library));
  for (const [style, set] of Object.entries(buildSets(manifest, library.version))) {
    const folder = style === 'color' ? 'color/' : '';
    for (const [name, value] of Object.entries(set)) write(`${folder}${name}.json`, value);
    for (const [name, value] of Object.entries(loader)) write(folder + name, value);
  }
  cpSync(join(root, 'packages/iconify/README.md'), join(target, 'README.md'));
  for (const path of ['LICENSE', 'NOTICE', 'licenses']) cpSync(join(root, path), join(target, path), {recursive: true});
  console.log(`Wrote ${PACKAGE}@${library.version} to ${target}`);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) build();
