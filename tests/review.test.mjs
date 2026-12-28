import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {approve, artwork, changes, checkReviewed, choiceFor, compareSource, digest, oldLogoFate, summary, proposedRole} from '../scripts/review.mjs';

const catalogue = (icons, files) => ({icons, read: file => files[file]});
const icon = (name, id, extra = {}) => ({name, monochrome: `${id}.svg`, alternatives: [id], colourTheme: [], ...extra});
const before = catalogue({a: icon('A', 'a', {color: 'a-color.svg'}), b: icon('B', 'b'), c: icon('C', 'c')},
  {'a.svg': 'old', 'a-color.svg': 'same', 'b.svg': 'b', 'c.svg': 'c'});
const after = catalogue({a: icon('A', 'a', {color: 'a-color.svg'}), b: icon('B', 'b', {monochromeColours: {black: '#111111'}}), c: icon('C', 'c'), d: icon('D', 'd')},
  {'a.svg': 'new', 'a-color.svg': 'same', 'b.svg': 'b', 'c.svg': 'c', 'd.svg': 'd'});
const items = changes(before, after);
const accepted = {parts: Object.fromEntries(items.flatMap(item => item.parts.filter(part => part.changed)
  .map(part => [part.key, {choice: 'accept', hash: part.hash}]))), notes: {}};

test('a review lists each changed icon with all its files and leaves unchanged icons out', () => {
  assert.deepEqual(items.map(item => [item.id, item.kind]), [['a', 'Changed logos'], ['d', 'New icons'], ['b', 'Colour changes']]);
  assert.deepEqual(items[0].parts.map(part => [part.key, part.changed]), [['a.svg', true], ['a-color.svg', false], ['a:colours', false]]);
  assert.equal(items[1].parts[0].before, undefined);
  assert.deepEqual(items[2].parts.filter(part => part.changed).map(part => part.key), ['b:colours']);
});

test('only artwork that is fully accepted can be recorded for release', () => {
  const parts = artwork(after);
  const record = approve(items, accepted, parts, 'v1.0.0', 'h');
  checkReviewed(after, record, 'h');
  assert.throws(() => checkReviewed(after, record, 'edited'), /history/);
  for (const choice of ['ignore', 'reject', undefined]) {
    const decisions = {parts: {...accepted.parts, 'a.svg': {choice, hash: items[0].parts[0].hash}}};
    assert.throws(() => approve(items, decisions, parts, 'v1.0.0'), /a\.svg/);
  }
  assert.throws(() => checkReviewed(after, null), /review/);
  assert.throws(() => checkReviewed(before, record), /review/);
  const recoloured = catalogue({...after.icons, b: icon('B', 'b', {monochromeColours: {black: '#222222'}})}, {'a.svg': 'new', 'a-color.svg': 'same', 'b.svg': 'b', 'c.svg': 'c', 'd.svg': 'd'});
  assert.notEqual(digest(artwork(recoloured)), record.digest);
});

test('a decision lapses when the artwork changes after it was made', () => {
  const [part] = items[0].parts;
  assert.equal(choiceFor(accepted, part), 'accept');
  assert.equal(choiceFor(accepted, {...part, hash: 'edited'}), null);
});

test('a replaced logo is reported as kept, corrected or missing from the history', () => {
  const part = {file: 'a.svg', before: 'old'}, sha256 = createHash('sha256').update('old').digest('hex');
  assert.match(oldLogoFate(part, [{sources: {'a.svg': {sha256}}}]), /^kept/);
  assert.match(oldLogoFate(part, [{sources: {'a.svg': {sha256: 'other'}}}]), /^NOT kept/);
  assert.match(oldLogoFate(part, undefined, 'same logo'), /^not kept: same logo/);
});

test('source checks detect a file that differs from the recorded one', () => {
  const sha256 = createHash('sha256').update('<svg/>').digest('hex');
  assert.equal(compareSource({sha256}, Buffer.from('<svg/>')), 'match');
  assert.equal(compareSource({sha256}, Buffer.from('<svg />')), 'changed');
  assert.equal(compareSource({sha256, extractedFrom: 'header', original: '<svg/>'}, Buffer.from('<header><svg/></header>')), 'match');
  const embedded = Buffer.from('<link href="data:image/svg+xml;base64,PHN2Zy8+">');
  assert.equal(compareSource({sha256, extractedFrom: 'favicon', original: '<svg/>'}, embedded), 'match');
  assert.equal(compareSource({sha256, extractedFrom: 'favicon', original: '<svg></svg>'}, embedded), 'changed');
  assert.equal(compareSource({sha256, archivePath: 'logo.svg'}, Buffer.from('not a zip')), 'changed');
});

test('the summary gives every decision with its source and flags unofficial or changed ones', () => {
  const [item] = structuredClone(items);
  item.parts[0].sources = [{label: 'a.svg', official: true, page: 'https://a.example/brand', url: 'https://a.example/kit.zip', archivePath: 'a.svg', retrieved: '2026-01-01', check: 'changed'}];
  const text = summary({title: 'T', release: [item], potential: []}, {parts: {'a.svg': {choice: 'reject', hash: item.parts[0].hash}}, notes: {a: 'use\nthe tile'}});
  assert.match(text, /\*\*REJECT\*\* a\.svg/);
  assert.match(text, /https:\/\/a\.example\/kit\.zip → a\.svg \(page https:\/\/a\.example\/brand.*DIFFERENT/);
  assert.match(text, /Note: use \/ the tile/);
  item.parts[0].sources = [{label: 'a.svg', official: false, owner: 'LobeHub', url: 'https://github.com/x'}];
  assert.match(summary({title: 'T', release: [item], potential: []}, {}), /UNDECIDED[^]*not the brand's own file/);
  const colours = {id: 'c', name: 'C', kind: 'Potential changes', parts: [{key: 'potential:c:colours', changed: true, hash: 'x', before: null, after: {primary: '#FF0000'},
    sources: [{label: 'Brand guideline', url: 'https://c.example/brand', evidence: 'names #FF0000 as primary', retrieved: '2026-12-22'}]}]};
  assert.match(summary({title: 'T', release: [], potential: [colours]}, {}), /Brand guideline: https:\/\/c\.example\/brand \(names #FF0000 as primary; found 2026-12-22\)/);
});

test('a proposed file is named by what it is', () => {
  assert.equal(proposedRole('a', 'a.svg'), 'Icon');
  assert.equal(proposedRole('a', 'a-color-dark.svg'), 'Icon, colour for dark backgrounds');
  assert.equal(proposedRole('a', 'a-text.svg'), 'Wordmark');
  assert.equal(proposedRole('a', 'a-text-color.svg'), 'Wordmark, colour');
  assert.equal(proposedRole('a', 'a-brand.svg'), 'a-brand.svg');
});
