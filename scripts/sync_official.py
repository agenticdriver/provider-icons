#!/usr/bin/env python3
"""Replay artwork taken from a brand owner's own asset kit, without fetching it."""
import argparse
import hashlib
import json
import re
import xml.etree.ElementTree as ET

from build import ROOT, inline, verified_content

SOURCE = ROOT / 'sources/official.json'
NS = '{http://www.w3.org/2000/svg}'


def monochrome(source, name):
    """Keep the kit's path geometry and viewBox; paint it with currentColor.

    Kits style one ink colour through a CSS class, which the inline module drops.
    Anything beyond that single class rule and plain paths stops the import.
    """
    root = ET.fromstring(re.sub(r'<\?xml [^?]*\?>', '', source))
    style = ''.join(node.text or '' for node in root.iter(NS + 'style'))
    rules = re.findall(r'\.([\w-]+)\s*\{\s*fill:\s*(#[0-9a-fA-F]{3,6})\s*;?\s*\}', style)
    if len(rules) != 1 or re.sub(r'\.[\w-]+\s*\{[^}]*\}', '', style).strip():
        raise ValueError('Expected one fill rule in the kit stylesheet')
    output = ET.Element(NS + 'svg', {'viewBox': root.attrib['viewBox'], 'fill': 'currentColor'})
    ET.SubElement(output, NS + 'title').text = name
    for node in root.iter():
        tag = node.tag.removeprefix(NS)
        if tag in ('svg', 'defs', 'style', 'g'):
            if tag == 'g' and set(node.attrib) - {'id', 'data-name'}:
                raise ValueError('Unexpected group attributes')
            continue
        if tag != 'path' or set(node.attrib) != {'class', 'd'} or node.get('class') != rules[0][0]:
            raise ValueError(f'Unexpected kit element: {tag}')
        ET.SubElement(output, NS + 'path', {'d': node.get('d')})
    return (ET.tostring(output, encoding='unicode') + '\n').encode()


def generate(snapshot):
    assets = {}
    for brand in snapshot['brands'].values():
        for file, entry in brand['files'].items():
            assets[file] = monochrome(verified_content(entry), brand['name'])
    for data in assets.values():
        inline(data.decode())
    return assets


def sync(check=False):
    assets = generate(json.loads(SOURCE.read_text()))
    provenance_path = ROOT / 'provenance.json'
    provenance = json.loads(provenance_path.read_text())
    managed = provenance.get('official', {}).get('files', {})
    if set(managed) - assets.keys():
        raise ValueError('Removing published artwork requires explicit reconciliation')
    owners = [provenance['files'], provenance['lobehub']['files'],
              provenance['lobehubPullRequests']['files'], provenance['inspiration']['files']]
    for name in assets:
        if any(name in owner for owner in owners):
            raise ValueError(f'{name} has another provenance owner; release it there first')
        target = ROOT / 'assets' / name
        if name in managed and hashlib.sha256(target.read_bytes()).hexdigest() != managed[name]:
            raise ValueError(f'Refusing to overwrite modified artwork: {name}')
    provenance['official'] = {'sourceSnapshot': 'sources/official.json',
        'files': {name: hashlib.sha256(data).hexdigest() for name, data in sorted(assets.items())}}
    outputs = {ROOT / 'assets' / name: data for name, data in assets.items()}
    outputs[provenance_path] = (json.dumps(provenance, indent=2) + '\n').encode()
    for path, data in outputs.items():
        if check:
            if not path.exists() or path.read_bytes() != data:
                raise ValueError(f'{path.relative_to(ROOT)} is out of date; run npm run sync:official')
        else:
            path.write_bytes(data)
    print(f'Official brand kits: {len(assets)} SVGs; source hashes verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    sync(parser.parse_args().check)
