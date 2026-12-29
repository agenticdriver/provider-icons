// Prints what the JavaScript library returns for every icon and option, one JSON line per case.
import {createHash} from 'node:crypto';
import {providerAliases, providerIcons, resolveProviderIcon, searchProviderIcons} from '../../../index.js';
import {providerIconSvg} from '../../../svg.js';

const print = (...line) => console.log(JSON.stringify(line));
const hash = svg => svg === undefined ? null : createHash('sha256').update(svg).digest('hex');
const given = options => Object.fromEntries(Object.entries(options).filter(([, value]) => value !== null));

const styles = ['monochrome', 'color', 'sepia'];
const artworks = ['icon', 'brand', 'text', 'text-cn', 'missing'];
const themes = [null, 'light', 'dark', 'dim'];
const drawings = [
  {}, {ink: 'black'}, {ink: 'white', size: 32}, {size: 17.5}, {size: 24, ink: 'black'},
  {ink: 'red'}, {size: 0}, {size: -1}, {size: '32'}, {size: true}, {prefix: '1bad'}, {prefix: 'bad id'}, {prefix: ''},
];

for (const [id, entry] of Object.entries(providerIcons)) {
  print('icon', id, entry, Object.keys(providerAliases).filter(alias => providerAliases[alias] === id));
  for (const style of styles) for (const artwork of artworks) for (const theme of themes) {
    const options = {style, artwork, theme};
    print('resolve', id, options, resolveProviderIcon(id, given(options)) ?? null);
    for (const drawing of drawings) {
      print('svg', id, options, drawing, hash(providerIconSvg(id, {prefix: 'test', ...given(options), ...drawing})));
    }
  }
}

const ids = Object.keys(providerIcons), aliases = Object.keys(providerAliases);
for (const name of [...ids, ...aliases, ...ids.map(id => id.toUpperCase()), ...aliases.map(id => id.toUpperCase()),
  'unknown-provider', '', ' claude', 'constructor', '__proto__', null, 7]) {
  print('lookup', name, null, resolveProviderIcon(name)?.id ?? null);
}
for (const id of [...ids, ...aliases]) for (const variant of [...ids, ...aliases, 'unknown-provider', '', 'CLAUDE']) {
  const found = resolveProviderIcon(id, {variant});
  // Listing only the pairs that resolve keeps the output small; the test checks the rest are None.
  if (found) print('variant', id, variant, found.id);
}

const queries = new Set(['', ' ', '-', '千问', 'nemotron', 'claude code', 'CLAUDE-code', 'cla ude', 'open', 'ai', 'e\u0301', 'no such icon', null]);
for (const [id, entry] of Object.entries(providerIcons)) {
  for (const name of [id, entry.name, entry.fullName, entry.company, ...entry.searchTerms]) if (name) {
    queries.add(name).add(name.toUpperCase()).add(name.slice(0, 3));
  }
}
for (const alias of aliases) queries.add(alias);
for (const query of queries) for (const category of [null, 'model', 'provider', 'application', 'other', 'missing']) {
  print('search', query, category, searchProviderIcons(query, given({category})).map(icon => icon.id));
}
