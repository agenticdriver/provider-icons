# @agenticdriver/provider-icons-history

Retired logos from [`@agenticdriver/provider-icons`](https://www.npmjs.com/package/@agenticdriver/provider-icons).
This package is optional. Install it only if you need the artwork a brand used before a rebrand. The main package always ships each brand's current logo.

```sh
npm install @agenticdriver/provider-icons-history
```

`history.json` lists, for each icon ID, every retired version, newest first. Each version records:

- the date this package replaced it (`retired`) and why (`reason`);
- its files, keyed by artwork and style the same way as the main manifest (`files.icon.monochrome` and so on);
- where each file came from (`sources`): the original source and commit, and the file's SHA-256 hash.

```js
import history from '@agenticdriver/provider-icons-history/history.json' with { type: 'json' };

const [previous] = history.icons.ideogram;
const url = new URL(previous.files.icon.monochrome, import.meta.resolve('@agenticdriver/provider-icons-history/history.json'));
```

Archived files keep their original bytes. Monochrome files use `currentColor`, and they pass the same SVG allowlist as the main package: no scripts, external references or embedded images.

Logos remain the trademarks of their owners. See `LICENSE` and `licenses/` for the artwork licences.
