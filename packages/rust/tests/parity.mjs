// Prints what the JavaScript library returns, one tab-separated case per line, for
// parity.rs to compare. An empty field means `undefined` or an omitted option.
const root = new URL(`file://${process.argv[2]}/`);
const {providerIcons, providerAliases, providerIconTheme, providerIconVersion, resolveProviderIcon, searchProviderIcons} =
  await import(new URL('index.js', root));

const lines = [];
const list = values => values.join('|');
function print(...fields) {
  const line = fields.map(field => field ?? '').join('\t');
  if (/[\r\n]/.test(line) || line.split('\t').length !== fields.length) throw new Error(`Unprintable case: ${line}`);
  lines.push(line);
}

print('version', providerIconVersion);

for (const [id, icon] of Object.entries(providerIcons)) {
  const theme = providerIconTheme(id);
  if (icon.searchTerms.some(term => term.includes('|'))) throw new Error(`${id}: "|" in a search term`);
  print('icon', id, icon.name, icon.fullName, icon.category, icon.company, icon.upstreamUrl,
    theme.primaryColour, list(theme.colourTheme), theme.primaryColours?.light, theme.primaryColours?.dark,
    theme.monochromeColours?.black, theme.monochromeColours?.white, list(icon.searchTerms),
    list(Object.keys(providerAliases).filter(alias => providerAliases[alias] === id)), list(icon.alternatives),
    list(['icon', ...Object.keys(icon.artworks ?? {})].sort()));
}

const names = [...Object.keys(providerIcons), ...Object.keys(providerAliases)];
const providers = [...names, ...names.map(name => name.toUpperCase()), '', ' claude', 'claude ', 'unknown', 'constructor', '__proto__'];
for (const provider of providers) {
  const known = resolveProviderIcon(provider);
  // Related products, their aliases, and names that must be refused.
  const variants = known ? [undefined, ...known.alternatives,
    ...Object.keys(providerAliases).filter(alias => known.alternatives.includes(providerAliases[alias])),
    known.id.toUpperCase(), known.alternatives.includes('claude') ? 'openai' : 'claude', 'unknown', ''] : [undefined, 'claude'];
  for (const variant of variants)
    for (const style of [undefined, 'monochrome', 'color'])
      for (const artwork of [undefined, 'icon', 'brand', 'text', 'text-cn'])
        for (const theme of [undefined, 'light', 'dark']) {
          const found = resolveProviderIcon(provider, {variant, style, artwork, theme});
          // `variant: ''` is not an omitted option, so mark which one this is.
          print('resolve', provider, variant === undefined ? '' : 'variant', variant, style, artwork, theme,
            found?.id, found?.name, found?.file, found?.style, found?.artwork);
        }
}

const queries = new Set(['', ' ', '-', '!!!', '|', 'a', 'e', 'ai', '千', '千问', 'Nemotron', 'claude code', 'claudeCode', 'ClaudeCode',
  'code claude', 'CLAUDE', 'Clàude', 'Cla\u0301ude', 'ＣＬＡＵＤＥ', 'ﬁreworks', 'open-ai', 'open.ai', 'o p e n', 'İ', 'Σ', 'ß', '🅰', 'Ⓐ', '½',
  'x.ai', 'gpt4All', 'no such icon']);
for (const [id, icon] of Object.entries(providerIcons))
  for (const name of [id, icon.name, icon.fullName, icon.company, ...icon.searchTerms])
    if (name) for (const query of [name, name.slice(0, 3), name.slice(-4), name.replaceAll(' ', '')]) queries.add(query);
Object.keys(providerAliases).forEach(alias => queries.add(alias));
// Cutting a name can split a surrogate pair, which is not a string in Rust.
for (const query of queries) if (query.isWellFormed()) print('search', query, list(searchProviderIcons(query).map(({id}) => id)));

process.stdout.write(`${lines.join('\n')}\n`);
