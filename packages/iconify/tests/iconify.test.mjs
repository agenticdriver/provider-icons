import test, {before} from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';
import {getIconData, matchIconName, validateIconSet} from '@iconify/utils';

const root = new URL('../../../', import.meta.url);
const output = new URL('work/packages/iconify/', root);
const read = path => readFileSync(new URL(path, root), 'utf8');
const json = path => JSON.parse(read(path));
const manifest = json('manifest.json');
const sets = {};

before(async () => {
  execFileSync(process.execPath, [fileURLToPath(new URL('scripts/build_iconify.mjs', root))]);
  sets.monochrome = await import(new URL('index.mjs', output));
  sets.color = await import(new URL('color/index.mjs', output));
});

const paths = svg => [...svg.matchAll(/\s(?:d|points)="([^"]*)"/g)].map(([, value]) => value.replace(/\s+/g, ' ').trim());
/** Every published name with its file, written out separately from the generator. */
function* library() {
  const owners = Object.entries(manifest.aliases);
  for (const [id, entry] of Object.entries(manifest.icons)) {
    for (const name of [id, ...owners.filter(([, owner]) => owner === id).map(([alias]) => alias)]) {
      const versions = {[name]: entry, [`${name}-brand`]: entry.artworks?.brand, [`${name}-text`]: entry.artworks?.text, [`${name}-text-cn`]: entry.artworks?.['text-cn']};
      for (const [icon, files] of Object.entries(versions)) {
        if (files) yield ['monochrome', icon, files.monochrome];
        if (files?.color) yield ['color', icon, files.color];
      }
      for (const [artwork, themes] of Object.entries(entry.colorThemes ?? {})) {
        for (const [theme, file] of Object.entries(themes)) yield ['color', `${name}${artwork === 'icon' ? '' : `-${artwork}`}-${theme}`, file];
      }
    }
  }
}

test('every library icon and version is present with its own artwork and viewBox', () => {
  const expected = {monochrome: new Set(), color: new Set()}, used = new Set();
  for (const [style, name, file] of library()) {
    expected[style].add(name);
    used.add(file);
    const icon = getIconData(sets[style].icons, name);
    assert.ok(icon, `Missing ${sets[style].icons.prefix}:${name}`);
    const source = read(`assets/${file}`).replace(/<!--[\s\S]*?-->/g, '');
    assert.deepEqual(paths(icon.body), paths(source), `${name} does not draw ${file}`);
    const box = source.match(/<svg\b[^>]*?\sviewBox="([^"]+)"/)[1].trim().split(/[\s,]+/).map(Number);
    assert.deepEqual([icon.left ?? 0, icon.top ?? 0, icon.width, icon.height], box, `${name} viewBox`);
  }
  for (const [style, {icons}] of Object.entries(sets)) {
    assert.deepEqual([...Object.keys(icons.icons), ...Object.keys(icons.aliases)].sort(), [...expected[style]].sort());
  }
  assert.deepEqual([...used].sort(), execFileSync('git', ['ls-files', 'assets'], {cwd: root, encoding: 'utf8'}).trim().split('\n').map(path => path.slice(7)).sort());
});

test('names published in 1.x remain', () => {
  // The library's own compatibility baseline: additions need no change here.
  const baseline = json('tests/fixtures/public-api-v1.json');
  const has = (style, name) => assert.ok(getIconData(sets[style].icons, name), `${sets[style].icons.prefix}:${name} was removed`);
  for (const [id, {files}] of Object.entries(baseline.icons)) {
    const names = [id, ...Object.keys(baseline.aliases).filter(alias => baseline.aliases[alias] === id)];
    for (const [artwork, styles] of Object.entries(files)) {
      for (const style of Object.keys(styles)) for (const name of names) has(style, artwork === 'icon' ? name : `${name}-${artwork}`);
    }
  }
  for (const name of ['openrouter-light', 'openrouter-dark', 'litellm-text-light', 'litellm-text-dark']) has('color', name);
  assert.equal(sets.monochrome.icons.prefix, 'provider-icons');
  assert.equal(sets.color.icons.prefix, 'provider-icons-color');
});

test('both sets pass the Iconify validator and carry their information', () => {
  const {version} = json('package.json');
  for (const [style, {icons, info, metadata, chars}] of Object.entries(sets)) {
    const names = Object.keys({...icons.icons, ...icons.aliases});
    validateIconSet(structuredClone({...icons, info, ...metadata, chars}));
    for (const name of [icons.prefix, ...names]) assert.match(name, matchIconName);
    assert.equal(info.version, version);
    assert.equal(info.total, Object.keys(icons.icons).length);
    assert.equal(info.palette, style === 'color');
    assert.equal(info.license.spdx, 'MIT');
    for (const name of [...info.samples, ...Object.values(metadata.categories).flat()]) assert.ok(names.includes(name), name);
  }
});

test('monochrome icons follow the text colour and coloured ones are not used as masks', () => {
  for (const [name, {body}] of Object.entries(sets.monochrome.icons.icons)) assert.ok(body.includes('currentColor'), name);
  // Iconify's CSS tools fill any icon containing exactly "currentColor" with one colour.
  for (const name of ['kimi', 'aws', 'claude']) assert.ok(!sets.color.icons.icons[name].body.includes('currentColor'), name);
  assert.ok(sets.color.icons.icons.kimi.body.includes('currentcolor'));
});

test('ids are unique across both sets and every reference resolves', () => {
  const seen = new Set();
  for (const {icons} of Object.values(sets)) {
    for (const [name, {body}] of Object.entries(icons.icons)) {
      const ids = [...body.matchAll(/\sid="([^"]*)"/g)].map(([, id]) => id);
      for (const id of ids) {
        assert.ok(!seen.has(id), `${id} is used twice`);
        seen.add(id);
      }
      for (const [, id] of body.matchAll(/url\(#([^)]*)\)/g)) assert.ok(ids.includes(id), `${name} refers to missing ${id}`);
      assert.doesNotMatch(body, /__AD_ICON__|href=|<script|\son\w+=/);
    }
  }
  assert.ok(seen.size > 100);
});

test('the package holds the licences and only the generated files, and also loads with require', () => {
  // npm 11 lists packages; npm 12 keys them by name.
  const [packed] = Object.values(JSON.parse(execFileSync('npm', ['pack', '--dry-run', '--ignore-scripts', '--json'], {cwd: output, encoding: 'utf8'})));
  const set = ['icons.json', 'index.d.ts', 'index.js', 'index.mjs', 'info.json', 'metadata.json'];
  const licences = execFileSync('git', ['ls-files', 'licenses'], {cwd: root, encoding: 'utf8'}).trim().split('\n');
  assert.deepEqual(packed.files.map(file => file.path).sort(),
    ['LICENSE', 'NOTICE', 'README.md', 'package.json', ...licences, ...set, ...set.map(file => `color/${file}`)].sort());
  assert.equal(packed.version, json('package.json').version);
  for (const [style, path] of [['monochrome', 'index.js'], ['color', 'color/index.js']]) {
    const required = createRequire(import.meta.url)(fileURLToPath(new URL(path, output)));
    for (const name of ['icons', 'info', 'metadata', 'chars']) assert.deepEqual(required[name], sets[style][name]);
  }
});
