#!/usr/bin/env node
/** Review logo changes in a local page. The page only records decisions; it never edits artwork. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync} from 'node:fs';
import {createServer} from 'node:http';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const directory = join(root, 'work/review');
const proposals = join(root, 'work/proposals');
const historyPath = join(root, 'history/history.json');
const recordPath = join(root, 'sources/reviewed.json');
const COLOURS = 'colours';
export const CHOICES = ['accept', 'ignore', 'reject'];

const json = path => JSON.parse(readFileSync(path, 'utf8'));
const save = (path, value) => {
  mkdirSync(dirname(path), {recursive: true});
  writeFileSync(path, `${JSON.stringify(value, null, 2)}\n`);
};
const hash = data => createHash('sha256').update(data).digest('hex');
const git = (...args) => execFileSync('git', args, {cwd: root, encoding: 'utf8', maxBuffer: 32_000_000});

/** Every SVG an icon ships, by the role it plays. */
export function iconFiles(entry) {
  const files = [];
  const add = (artwork, value, key) => {
    if (value.monochrome) files.push({file: value.monochrome, role: artwork});
    const themes = Object.entries(entry.colorThemes?.[key] ?? {}).map(([theme, file]) => ({file, theme, role: `${artwork}, colour for ${theme} backgrounds`}));
    const main = themes.find(({file}) => file === value.color);
    if (main) files.push({...main, role: `${main.role} (default)`});
    else if (value.color) files.push({file: value.color, role: `${artwork}, colour`});
    files.push(...themes.filter(theme => theme !== main));
  };
  add('Icon', entry, 'icon');
  for (const [artwork, value] of Object.entries(entry.artworks ?? {})) {
    add(artwork === 'text' ? 'Wordmark' : artwork[0].toUpperCase() + artwork.slice(1), value, artwork);
  }
  return files;
}

export const colours = entry => ({
  black: entry?.monochromeColours?.black ?? null, white: entry?.monochromeColours?.white ?? null,
  primary: entry?.primaryColour ?? null, theme: entry?.colourTheme ?? [],
  ...(entry?.primaryColours && {primaries: entry.primaryColours}),
});

/** A catalogue is {icons, read(file)}. Its artwork is every shipped SVG plus each icon's colours. */
export function artwork(catalogue) {
  const parts = {};
  for (const [id, entry] of Object.entries(catalogue.icons)) {
    for (const {file} of iconFiles(entry)) parts[file] ??= hash(catalogue.read(file));
    parts[`${id}:${COLOURS}`] = hash(JSON.stringify(colours(entry)));
  }
  return parts;
}

export const digest = parts => hash(Object.keys(parts).sort().map(key => `${parts[key]}  ${key}\n`).join(''));

/** What differs between two catalogues, one item per icon with one part per decision. */
export function changes(before, after) {
  const [old, now] = [artwork(before), artwork(after)];
  const items = [];
  for (const id of new Set([...Object.keys(before.icons), ...Object.keys(after.icons)])) {
    const [a, b] = [before.icons[id], after.icons[id]];
    const files = new Map([...(a ? iconFiles(a) : []), ...(b ? iconFiles(b) : [])].map(value => [value.file, value]));
    const parts = [...files].map(([file, {role, theme}]) => ({key: file, file, role, theme, hash: now[file] ?? 'removed',
      changed: old[file] !== now[file], before: old[file] && before.read(file), after: now[file] && after.read(file)}));
    const key = `${id}:${COLOURS}`;
    parts.push({key, role: 'Colours', hash: now[key] ?? 'removed', changed: old[key] !== now[key] && Boolean(a || b?.monochromeColours || b?.primaryColour),
      before: a && colours(a), after: b && colours(b)});
    if (!parts.some(part => part.changed)) continue;
    const kind = !a ? 'New icons' : !b ? 'Removed icons' : parts.some(part => part.file && part.changed) ? 'Changed logos' : 'Colour changes';
    items.push({id, name: (b ?? a).name, kind, parts});
  }
  const order = ['Changed logos', 'New icons', 'Removed icons', 'Colour changes'];
  return items.sort((x, y) => order.indexOf(x.kind) - order.indexOf(y.kind) || x.name.localeCompare(y.name, 'en'));
}

/** Saved choices count only while the artwork they were made on is unchanged. */
export function choiceFor(decisions, part) {
  const saved = decisions.parts?.[part.key];
  return saved?.hash === part.hash && CHOICES.includes(saved.choice) ? saved.choice : null;
}

export function approve(items, decisions, parts, baseline, history) {
  const open = items.flatMap(item => item.parts.filter(part => part.changed && choiceFor(decisions, part) !== 'accept')
    .map(part => `${part.key} (${choiceFor(decisions, part) ?? 'undecided'})`));
  assert.deepEqual(open, [], `Not every change is accepted: ${open.join(', ')}`);
  return {version: 1, baseline, digest: digest(parts), history,
    accepted: Object.fromEntries(items.flatMap(item => item.parts.filter(part => part.changed).map(part => [part.key, part.hash])))};
}

function workingTree() {
  const manifest = json(join(root, 'manifest.json'));
  return {icons: manifest.icons, version: manifest.packageVersion, read: file => readFileSync(join(root, 'assets', file), 'utf8')};
}

/** Release guard. It needs no Git history, so it also holds in CI. */
export function checkReviewed(catalogue = workingTree(), record = existsSync(recordPath) ? json(recordPath) : null, history = hash(readFileSync(historyPath))) {
  assert.equal(record?.digest, digest(artwork(catalogue)),
    'Logo artwork or colours differ from the last approved review: run `npm run review`, then `npm run review:record`');
  assert.equal(record.history, history, 'The logo history changed since the last approved review: run `npm run review`, then `npm run review:record`');
}

function baselineTree() {
  const tag = git('describe', '--tags', '--abbrev=0', '--match', 'v[0-9]*').trim();
  const changed = new Set(git('diff', '--name-only', tag, '--', 'assets').trim().split('\n'));
  const tree = workingTree();
  return {tag, icons: JSON.parse(git('show', `${tag}:manifest.json`)).icons,
    provenance: JSON.parse(git('show', `${tag}:provenance.json`)),
    read: file => changed.has(`assets/${file}`) ? git('show', `${tag}:assets/${file}`) : tree.read(file)};
}

/** Where a brand's own file came from, with everything needed to check it. */
export function officialSource(brand, entry, label) {
  const steps = [];
  if (entry.crop) steps.push(`Cropped. ${entry.crop.reason}`);
  if (entry.knockout) steps.push(`Cut the ${entry.knockout} shapes out of the ink. ${entry.reason ?? ''}`.trim());
  if (entry.outlineFill) steps.push(entry.reason);
  if (entry.flatten) steps.push(`Painted in one ink. ${entry.flatten}`);
  if (entry.remove?.length) steps.push(`Removed ${entry.remove.join(', ')}. ${entry.reason ?? ''}`.trim());
  return {label, official: true, page: brand.page, retrieved: brand.retrieved, url: entry.url, archivePath: entry.archivePath,
    archive: entry.archivePath && brand.archive?.url,
    extractedFrom: entry.extractedFrom, sha256: entry.sha256, archiveSha256: entry.archiveSha256, original: entry.content, steps};
}

function fileSource(file, provenance, official, icon) {
  for (const brand of Object.values(official.brands)) {
    if (provenance.official?.files[file] && brand.files?.[file]) return officialSource(brand, brand.files[file], file);
  }
  if (provenance.lobehub.files[file]) {
    const {repository, commit, path} = provenance.lobehub;
    return {label: file, official: false, owner: 'LobeHub', url: `${repository}/blob/${commit}/${path}/${file}`};
  }
  const owner = provenance.lobehubPullRequests.files[file] ? 'LobeHub pull request' :
    provenance.inspiration.files[file] ? 'Inspiration collection' : 'Original collection';
  return {label: file, official: false, owner, url: icon?.upstreamUrl ?? provenance.repository};
}

const member = 'import sys,io,zipfile;sys.stdout.buffer.write(zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())).read(sys.argv[1]))';

/** Compare what a brand serves today with the recorded file. */
export function compareSource(source, body) {
  if (hash(body) === source.sha256) return 'match';
  if (source.archivePath) {
    try {
      const data = execFileSync('python3', ['-I', '-c', member, source.archivePath], {input: body, maxBuffer: 32_000_000, stdio: ['pipe', 'pipe', 'ignore']});
      return hash(data) === source.sha256 ? 'match' : 'changed';
    } catch {
      return 'changed';
    }
  }
  if (!source.extractedFrom) return 'changed';
  const page = body.toString('utf8');
  return page.includes(source.original.trim()) || page.includes(Buffer.from(source.original).toString('base64')) ? 'match' : 'changed';
}

async function checkSources(sources) {
  const urls = [...new Set(sources.map(source => source.url))];
  assert.ok(urls.every(Boolean), 'A source has no URL');
  const bodies = new Map();
  await Promise.all(Array.from({length: 6}, async () => {
    for (let url = urls.pop(); url; url = urls.pop()) {
      try {
        assert.equal(new URL(url).protocol, 'https:');
        const response = await fetch(url, {signal: AbortSignal.timeout(30_000)});
        bodies.set(url, response.ok ? Buffer.from(await response.arrayBuffer()) : `HTTP ${response.status}`);
      } catch (error) {
        bodies.set(url, error.cause?.code ?? error.name);
      }
    }
  }));
  for (const source of sources) {
    const body = bodies.get(source.url);
    source.check = typeof body === 'string' ? 'unreachable' : compareSource(source, body);
    if (typeof body === 'string') source.problem = body;
  }
}

/** Whether a replaced logo is kept in the logo history. */
export function oldLogoFate(part, records = [], corrects = undefined) {
  if (records.some(record => record.sources[part.file]?.sha256 === hash(part.before))) return 'kept in the logo history';
  return corrects ? `not kept: ${corrects}` : 'NOT kept in the logo history';
}

function releaseItems(before, after) {
  const official = json(join(root, 'sources/official.json'));
  const provenance = json(join(root, 'provenance.json'));
  const picked = json(join(root, 'sources/brand-colours.json')).brands;
  const history = json(historyPath).icons;
  const items = changes(before, after);
  const changed = new Set(items.map(item => item.id));
  for (const item of items) {
    const [old, now] = [before.icons[item.id], after.icons[item.id]];
    const brand = official.brands[item.id];
    for (const part of item.parts) {
      if (part.file) {
        if (part.before) part.oldSource = {...fileSource(part.file, before.provenance, {brands: {}}, old),
          fate: oldLogoFate(part, history[item.id], brand?.files?.[part.file]?.corrects)};
        if (part.after) part.sources = [fileSource(part.file, provenance, official, now)];
      } else {
        part.sources = Object.entries(brand?.inks ?? {}).flatMap(([ink, files]) =>
          Object.entries(files).map(([name, entry]) => officialSource(brand, entry, `Brand ${ink}, ${name}`)));
        for (const {kind, url, archivePath, retrieved, evidence} of picked[item.id]?.sources ?? []) {
          part.sources.push({label: `Main colour, from the brand's ${kind}`, url, archivePath, retrieved, evidence});
        }
      }
    }
    item.why = item.kind === 'Changed logos' ? history[item.id]?.at(-1).reason :
      brand?.renameEvidence ?? (item.kind !== 'Colour changes' ? undefined : picked[item.id]?.reason ?? picked[item.id]?.exception ??
        'Adds the black or white this brand uses in its own logo files. The shapes are unchanged.');
    item.linked = linked(item.id, now, after, changed);
  }
  return items;
}

/** What a file of an icon that is not in the package yet will be, from its name. */
export function proposedRole(id, file) {
  const [, text, color, theme] = file.slice(id.length).match(/^(-text)?(-color)?(?:-(light|dark))?\.svg$/) ?? [];
  if (text === undefined && color === undefined && file !== `${id}.svg`) return file;
  return `${text ? 'Wordmark' : 'Icon'}${color ? ', colour' : ''}${theme ? ` for ${theme} backgrounds` : ''}`;
}

const linked = (id, entry, tree, changed = new Set()) => (entry?.alternatives ?? []).filter(other => other !== id).map(other => ({
  id: other, name: tree.icons[other].name, changed: changed.has(other),
  files: iconFiles(tree.icons[other]).map(({file, role}) => ({file, role, svg: tree.read(file)})),
}));

/** Changes that are not in the package yet: work/proposals/<id>.json, {id, name, why, files, colours}. */
function potentialItems(tree) {
  if (!existsSync(proposals)) return [];
  return readdirSync(proposals).filter(name => name.endsWith('.json')).sort().map(name => {
    const {id, name: title, why, files = {}, colours: proposed} = json(join(proposals, name));
    const entry = tree.icons[id];
    const roles = new Map((entry ? iconFiles(entry) : []).map(value => [value.file, value.role]));
    const shipped = new Set(roles.keys());
    for (const file of Object.keys(files)) if (!roles.has(file)) roles.set(file, proposedRole(id, file));
    const parts = [...roles].map(([file, role]) => {
      const before = shipped.has(file) ? tree.read(file) : undefined;
      const value = files[file];
      return {key: `potential:${file}`, file, role, theme: value?.theme, before, after: value?.svg ?? before, changed: Boolean(value),
        hash: hash(value?.svg ?? before), sources: value?.sources ?? []};
    });
    if (proposed) parts.push({key: `potential:${id}:${COLOURS}`, role: 'Colours', changed: true, before: entry && colours(entry),
      after: proposed.value, hash: hash(JSON.stringify(proposed.value)), sources: proposed.sources ?? []});
    return {id, name: title ?? entry.name, kind: 'Potential changes', why, parts, linked: linked(id, entry, tree)};
  });
}

const CHECKS = {match: 'the brand still serves this exact file', changed: 'DIFFERENT from what the brand serves now',
  unreachable: 'could not be re-checked'};

const describe = value => value ? [`black ${value.black ?? 'pure'}`, `white ${value.white ?? 'pure'}`,
  ...(value.primaries ? Object.entries(value.primaries).map(([theme, colour]) => `primary on ${theme} ${colour}${colour === value.primary ? ' (default)' : ''}`) :
    [`primary ${value.primary ?? 'none'}`])].join(', ') : 'nothing';

export function summary({title, release, potential}, decisions) {
  const lines = [`# ${title}`, ''];
  const section = (heading, items) => {
    if (!items.length) return;
    const parts = items.flatMap(item => item.parts.filter(part => part.changed));
    const count = choice => parts.filter(part => choiceFor(decisions, part) === choice).length;
    lines.push(`## ${heading}`, '', `${count('accept')} accepted, ${count('ignore')} ignored, ${count('reject')} rejected, ${count(null)} undecided.`, '');
    for (const item of items) {
      lines.push(`### ${item.name} (\`${item.id}\`)`);
      const note = decisions.notes?.[`${item.kind === 'Potential changes' ? 'potential:' : ''}${item.id}`]?.trim();
      if (note) lines.push(`Note: ${note.replace(/\s*\n\s*/g, ' / ')}`);
      for (const part of item.parts.filter(value => value.changed)) {
        lines.push(`- **${(choiceFor(decisions, part) ?? 'undecided').toUpperCase()}** ${part.file ?? `colours: ${describe(part.before)} → ${describe(part.after)}`}`);
        if (part.oldSource) lines.push(`  - Old logo: ${part.oldSource.fate}`);
        for (const source of part.sources ?? []) {
          const inside = source.archivePath ? ` → ${source.archivePath}` : '';
          const where = source.archive ? `${source.url} (also ${source.archive}${inside})` : `${source.url}${inside}`;
          lines.push(source.evidence ? `  - ${source.label}: ${where} (${source.evidence}; found ${source.retrieved})` : source.official ?
            `  - ${source.label}: ${where} (page ${source.page}, taken ${source.retrieved}; ${CHECKS[source.check] ?? 'not re-checked'}${source.problem ? `, ${source.problem}` : ''})` :
            `  - ${source.label}: ${where} (${source.owner}, not the brand's own file)`);
        }
      }
      lines.push('');
    }
  };
  section('Added for this release', release);
  section('Potential changes', potential);
  return `${lines.join('\n').trim()}\n`;
}

/** An ignored change is kept as a potential change, so it survives being taken out of the release. */
function keepIgnored(items, decisions) {
  for (const item of items) {
    const parts = item.parts.filter(part => part.changed && choiceFor(decisions, part) === 'ignore');
    if (!parts.length) continue;
    const path = join(proposals, `${item.id}.json`);
    const kept = existsSync(path) ? json(path) : {id: item.id, name: item.name, why: item.why, files: {}};
    for (const part of parts) {
      if (part.file && part.after) kept.files[part.file] = {svg: part.after, sources: part.sources};
      else if (!part.file) kept.colours = {value: part.after, sources: part.sources};
    }
    save(path, kept);
  }
}

const decisionsPath = join(directory, 'decisions.json');
const loadDecisions = () => existsSync(decisionsPath) ? json(decisionsPath) : {parts: {}, notes: {}};

async function serve(args) {
  const before = baselineTree(), after = workingTree();
  const review = {title: `Logo changes since ${before.tag.slice(1)}`, release: releaseItems(before, after), potential: potentialItems(after)};
  const all = [...review.release, ...review.potential];
  const known = new Set(all.flatMap(item => item.parts.map(part => part.key)));
  if (!args.includes('--offline')) {
    console.error('Checking the recorded sources against what each brand serves today…');
    await checkSources(all.flatMap(item => item.parts.filter(part => part.changed).flatMap(part => part.sources ?? [])).filter(source => source.official));
  }
  const port = Number(args.find(value => value.startsWith('--port='))?.slice(7) ?? 4310);
  const origin = `http://127.0.0.1:${port}`;
  const server = createServer(async (request, response) => {
    const send = (status, type, body) => response.writeHead(status, {'content-type': type, 'cache-control': 'no-store'}).end(body);
    try {
      // Only this page may talk to the server: refuse rebound hosts and other origins.
      if (request.headers.host !== `127.0.0.1:${port}` && request.headers.host !== `localhost:${port}`) return send(403, 'text/plain', 'Forbidden');
      if (request.method === 'GET' && request.url === '/') {
        const page = readFileSync(join(root, 'scripts/review.html'), 'utf8');
        const data = JSON.stringify({...review, decisions: loadDecisions()}).replaceAll('<', '\\u003c');
        return send(200, 'text/html; charset=utf-8', page.replace('/*DATA*/null', () => data));
      }
      if (request.method !== 'POST' || !['/save', '/submit', '/summary'].includes(request.url)) return send(404, 'text/plain', 'Not found');
      if (request.headers['content-type'] !== 'application/json') return send(415, 'text/plain', 'JSON only');
      let body = '';
      for await (const chunk of request) body += chunk;
      const input = JSON.parse(body);
      const decisions = {
        parts: Object.fromEntries(Object.entries(input.parts).filter(([key, value]) => known.has(key) && CHOICES.includes(value.choice))),
        notes: Object.fromEntries(Object.entries(input.notes).filter(([, value]) => typeof value === 'string' && value.trim())),
      };
      save(decisionsPath, decisions);
      const text = summary(review, decisions);
      if (request.url === '/submit') {
        keepIgnored(review.release, decisions);
        writeFileSync(join(directory, 'summary.md'), text);
      }
      send(200, 'text/plain; charset=utf-8', text);
      if (request.url !== '/submit') return;
      console.log(text);
      // Let the page receive its confirmation before the process ends.
      response.on('close', () => process.exit(0));
      setTimeout(() => process.exit(0), 1000);
    } catch (error) {
      if (!response.headersSent) send(500, 'text/plain', String(error.message));
    }
  });
  server.listen(port, '127.0.0.1', () => console.error(`Review ${review.release.length} changed icons and ${review.potential.length} potential changes at ${origin}`));
}

function record() {
  const before = baselineTree(), after = workingTree();
  save(recordPath, approve(changes(before, after), loadDecisions(), artwork(after), before.tag, hash(readFileSync(historyPath))));
  console.log(`Recorded the approved artwork in sources/reviewed.json`);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const command = process.argv[2];
  if (command === 'record') record();
  else if (command === 'check') checkReviewed();
  else await serve(process.argv.slice(2));
}
