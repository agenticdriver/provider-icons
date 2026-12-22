#!/usr/bin/env python3
"""Check the logo archive: history/ holds retired artwork and history.json."""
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
    present = {str(p.relative_to(HISTORY)) for p in HISTORY.rglob('*.svg')}
    if present != listed:
        raise ValueError(f'Unlisted or missing archived files: {sorted(present ^ listed)}')
    return index


def check():
    index = check_archive()
    count = sum(len(records) for records in index['icons'].values())
    print(f'Logo history: {len(index["icons"])} icons, {count} retired versions; hashes verified')


if __name__ == '__main__':
    check()
