# Logo history

Logos that brands retired, kept in `@agenticdriver/provider-icons` under `history/`.
They never appear in lookups, search, components or the icon font, which always use each
brand's current logo. An app that does not import them does not bundle them.

`history.json` lists, for each icon ID, every retired version, newest first. Each version records:

- the date this package replaced it (`retired`) and why (`reason`);
- its files, keyed by artwork and style the same way as the main manifest (`files.icon.monochrome` and so on);
- where each file came from (`sources`): the original source and commit, and the file's SHA-256 hash.

```js
import history from '@agenticdriver/provider-icons/history.json' with { type: 'json' };

const [previous] = history.icons.ideogram;
const url = import.meta.resolve(`@agenticdriver/provider-icons/history/${previous.files.icon.monochrome}`);
```

Archived files keep their original bytes. Monochrome files use `currentColor`, and they pass the same SVG allowlist as the current logos: no scripts, external references or embedded images.

Logos remain the trademarks of their owners. See `LICENSE`, `NOTICE` and `licenses/` in the package for the artwork licences.
