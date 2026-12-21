#!/usr/bin/env python3
"""Archive an icon's current artwork into history/ before a rebrand replaces it.

Run it before changing the icon's assets, or pass --ref to archive the artwork as
it was at an earlier commit. Files keep their original bytes and names; their
provenance at retirement is recorded so an archived logo stays traceable.
"""
import argparse
import datetime
import hashlib
import json
import re
import subprocess

from build import ROOT

HISTORY = ROOT / 'history'
INDEX = HISTORY / 'history.json'


def read(path, ref):
    if ref is None:
        return (ROOT / path).read_bytes()
    return subprocess.run(['git', 'show', f'{ref}:{path}'], cwd=ROOT, check=True, capture_output=True).stdout


def provenance_for(name, provenance):
    """Where the file came from, using the provenance record in force at retirement."""
    for section in ('official', 'inspiration', 'lobehubPullRequests', 'lobehub'):
        group = provenance.get(section, {})
        if name in group.get('files', {}):
            return {'provenance': section, **{k: v for k, v in group.items() if k != 'files'}}
    if name in provenance.get('files', {}):
        return {'provenance': 'original', **{k: provenance[k] for k in ('repository', 'commit', 'path')}}
    raise ValueError(f'{name} has no provenance owner')


def archive(id, reason, date, ref=None, only=None):
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
        raise ValueError('Date must be YYYY-MM-DD')
    manifest = json.loads(read('manifest.json', ref))
    provenance = json.loads(read('provenance.json', ref))
    entry = manifest['icons'][id]
    artworks = {'icon': {style: entry[style] for style in ('monochrome', 'color') if style in entry},
                **entry.get('artworks', {})}
    if only is not None:
        # Archive only the files being retired; the rest still ship unchanged.
        unknown = set(only) - {name for styles in artworks.values() for name in styles.values()}
        if unknown:
            raise ValueError(f'Not artwork of {id}: {sorted(unknown)}')
        artworks = {artwork: kept for artwork, styles in artworks.items()
                    if (kept := {style: name for style, name in styles.items() if name in only})}
    index = json.loads(INDEX.read_text()) if INDEX.exists() else {'version': 1, 'icons': {}}
    if any(item['retired'] == date for item in index['icons'].get(id, [])):
        raise ValueError(f'{id} already has artwork archived on {date}')
    folder = f'{id}/{date}'
    files, sources = {}, {}
    for artwork, styles in artworks.items():
        for style, name in styles.items():
            data = read(f'assets/{name}', ref)
            target = HISTORY / folder / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            files.setdefault(artwork, {})[style] = f'{folder}/{name}'
            source = provenance_for(name, provenance)
            if 'path' in source:
                source['path'] = f"{source['path']}/{name}"
            sources[name] = {**source, 'sha256': hashlib.sha256(data).hexdigest()}
    record = {'retired': date, 'name': entry['name'], 'reason': reason, 'files': files, 'sources': sources}
    if ref is not None:
        record['archivedFrom'] = subprocess.run(['git', 'rev-parse', ref], cwd=ROOT, check=True,
                                                capture_output=True, text=True).stdout.strip()
    index['icons'][id] = sorted([*index['icons'].get(id, []), record], key=lambda item: item['retired'], reverse=True)
    index['icons'] = dict(sorted(index['icons'].items()))
    INDEX.write_text(json.dumps(index, indent=2) + '\n')
    print(f'Archived {id}: {sum(len(s) for s in files.values())} SVGs in history/{folder}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('id')
    parser.add_argument('--reason', required=True)
    parser.add_argument('--date', default=datetime.date.today().isoformat())
    parser.add_argument('--ref', help='Archive the artwork as it was at this Git commit')
    parser.add_argument('--file', action='append', dest='files',
                        help='Archive only this asset file (repeatable); default: all of the icon\'s files')
    args = parser.parse_args()
    archive(args.id, args.reason, args.date, args.ref, args.files)
