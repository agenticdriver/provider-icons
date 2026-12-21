#!/usr/bin/env python3
"""Replay artwork taken from a brand owner's own asset kit, without fetching it."""
import argparse
import hashlib
import json
import xml.etree.ElementTree as ET

from build import ROOT, inline, local_tag, logo_tree, monochrome_colours, paint_hex, single_ink, verified_content

SOURCE = ROOT / 'sources/official.json'
NS = '{http://www.w3.org/2000/svg}'


# Geometry each element keeps. Paint comes only from the resolved fill.
GEOMETRY = {
    'g': {'transform'},
    'clipPath': {'id', 'clipPathUnits'},
    'path': {'d', 'fill-rule', 'clip-rule', 'transform'},
    'rect': {'x', 'y', 'width', 'height', 'rx', 'ry', 'transform'},
    'circle': {'cx', 'cy', 'r', 'transform'},
    'ellipse': {'cx', 'cy', 'rx', 'ry', 'transform'},
    'polygon': {'points', 'fill-rule', 'transform'},
}
SHAPES = {'path', 'rect', 'circle', 'ellipse', 'polygon'}
DROPPED = {'title', 'desc', 'style', 'metadata'}
# Attributes that carry paint or labels, read through logo_tree or discarded.
PAINT = {'fill', 'stroke', 'class', 'style', 'id', 'data-name', 'role', 'aria-labelledby', 'aria-hidden'}
CARRIED = {'clip-path', 'opacity', 'fill-opacity'}  # Kept as declared, from attributes, classes or style.
ROOT_ONLY = {'viewBox', 'width', 'height', 'version', 'xmlns'}


def convert(source, name, style='monochrome'):
    """Keep a kit file's geometry and viewBox exactly; only its paint changes.

    Monochrome paints the kit's one ink with currentColor. Colour keeps each
    shape's resolved fill. Shapes the kit leaves unpainted stay unpainted.
    Strokes, gradients, masks, filters, text and images stop the import.
    """
    if style not in ('monochrome', 'color'):
        raise ValueError(f'Unknown kit style: {style}')
    ink = single_ink(source) if style == 'monochrome' else None
    root, own = logo_tree(source)
    output = ET.Element(NS + 'svg', {'viewBox': root.attrib['viewBox']})
    if ink:
        output.set('fill', 'currentColor')
    ET.SubElement(output, NS + 'title').text = name

    def copy(node, parent, inherited, in_clip):
        tag = local_tag(node)
        if tag in DROPPED:
            return
        allowed = ROOT_ONLY if tag == 'svg' else GEOMETRY.get(tag, set()) if tag != 'defs' else set()
        if tag not in GEOMETRY and tag not in ('svg', 'defs'):
            raise ValueError(f'Unexpected kit element: {tag}')
        unknown = set(node.attrib) - allowed - PAINT - CARRIED
        if unknown:
            raise ValueError(f'Unexpected {tag} attributes: {sorted(unknown)}')
        declared = own(node)
        current = {**inherited, **{k: v for k, v in declared.items() if k in ('fill', 'stroke')}}
        if tag == 'svg':
            if CARRIED & declared.keys():
                raise ValueError('Unexpected root clip-path or opacity')
            target = output
        elif tag == 'defs':
            target = ET.Element(NS + 'defs')
        else:
            attributes = {k: v for k, v in node.attrib.items() if k in allowed}
            if not in_clip:
                attributes.update({k: v for k, v in declared.items() if k in CARRIED})
            # A group that keeps nothing adds nothing; its children join the parent.
            target = parent if tag == 'g' and not attributes else ET.SubElement(parent, NS + tag, attributes)
        if tag in SHAPES and not in_clip:
            if current.get('stroke', 'none').lower() not in ('none', 'transparent'):
                raise ValueError('Kit strokes are not converted')
            fill = current.get('fill', 'black').strip()
            if fill.lower() in ('none', 'transparent'):
                target.set('fill', 'none')
            elif not ink:
                target.set('fill', paint_hex(fill))
            elif paint_hex(fill) != ink:
                raise ValueError('Monochrome kit file paints more than one ink')
        for child in node:
            if tag == 'defs' and local_tag(child) not in DROPPED | {'clipPath'}:
                raise ValueError('Kit defs may hold only clip paths')
            copy(child, target, current, in_clip or tag == 'clipPath')
        if tag == 'defs' and len(target):
            parent.append(target)

    copy(root, None, {}, False)
    return (ET.tostring(output, encoding='unicode') + '\n').encode()


def generate(snapshot):
    assets = {}
    for brand in snapshot['brands'].values():
        monochrome_colours(brand)  # Ink files are colour evidence only, never artwork.
        for file, entry in brand.get('files', {}).items():
            assets[file] = convert(verified_content(entry), brand['name'], entry.get('style', 'monochrome'))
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
    history = json.loads((ROOT / 'history/history.json').read_text())
    archived = {(name, source['sha256']) for records in history['icons'].values()
                for record in records for name, source in record['sources'].items()}
    for name in assets:
        target = ROOT / 'assets' / name
        for owner in owners:
            if name not in owner:
                continue
            # Taking over a file retires its previous artwork, which must be archived first.
            if hashlib.sha256(target.read_bytes()).hexdigest() != owner[name]:
                raise ValueError(f'Refusing to take over modified artwork: {name}')
            if (name, owner[name]) not in archived:
                raise ValueError(f'Archive the retired {name} first: scripts/archive_artwork.py')
            if not check:
                del owner[name]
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
