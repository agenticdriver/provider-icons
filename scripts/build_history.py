#!/usr/bin/env python3
"""Check the logo archive and generate the optional history add-on package files.

history/ holds retired artwork and history.json. It is not part of the main
package; history/package.json makes it a separate, opt-in npm package.
"""
import argparse
import hashlib
import json

from build import ROOT, inline

HISTORY = ROOT / 'history'


def check_archive():
    index = json.loads((HISTORY / 'history.json').read_text())
    if index.get('version') != 1:
        raise ValueError('Unknown history.json version')
    listed = set()
    for id, records in index['icons'].items():
        if not (ROOT / 'assets' / f'{id}.svg').exists():
            raise ValueError(f'History for unknown icon {id}')
        dates = [record['retired'] for record in records]
        if dates != sorted(set(dates), reverse=True):
            raise ValueError(f'{id} history must be unique and newest first')
        for record in records:
            for styles in record['files'].values():
                for path in styles.values():
                    data = (HISTORY / path).read_bytes()
                    name = path.rsplit('/', 1)[-1]
                    if hashlib.sha256(data).hexdigest() != record['sources'][name]['sha256']:
                        raise ValueError(f'Archived artwork changed: {path}')
                    inline(data.decode())  # Archived logos still meet the SVG allowlist.
                    listed.add(path)
    present = {str(p.relative_to(HISTORY)) for p in HISTORY.rglob('*.svg') if 'licenses' not in p.parts}
    if present != listed:
        raise ValueError(f'Unlisted or missing archived files: {sorted(present ^ listed)}')
    return index


def outputs(index):
    main = json.loads((ROOT / 'package.json').read_text())
    package = {
        'name': '@agenticdriver/provider-icons-history',
        'version': main['version'],
        'description': 'Retired provider logos from @agenticdriver/provider-icons, with retirement dates and sources',
        'license': 'MIT',
        'repository': {**main['repository'], 'directory': 'history'},
        'homepage': main['homepage'],
        'publishConfig': {'access': 'public', 'tag': main['publishConfig']['tag']},
        'files': ['history.json', '*/**/*.svg', 'README.md', 'LICENSE', 'licenses'],
        'exports': {'./history.json': './history.json', './*': './*'},
    }
    return {
        HISTORY / 'package.json': (json.dumps(package, indent=2) + '\n').encode(),
        HISTORY / 'LICENSE': (ROOT / 'LICENSE').read_bytes(),
        **{HISTORY / 'licenses' / p.name: p.read_bytes() for p in sorted((ROOT / 'licenses').iterdir())},
    }


def build(check=False):
    index = check_archive()
    files = outputs(index)
    stale = sorted(str(p.relative_to(ROOT)) for p, data in files.items() if not p.exists() or p.read_bytes() != data)
    extra = sorted(str(p.relative_to(ROOT)) for p in (HISTORY / 'licenses').glob('*') if p not in files) \
        if (HISTORY / 'licenses').exists() else []
    if check:
        if stale or extra:
            raise ValueError(f'history add-on is out of date ({stale + extra}); run npm run build:history')
    else:
        for path in extra:
            (ROOT / path).unlink()
        for path, data in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    count = sum(len(records) for records in index['icons'].values())
    print(f'Logo history: {len(index["icons"])} icons, {count} retired versions; hashes verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    build(parser.parse_args().check)
