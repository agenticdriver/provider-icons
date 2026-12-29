#!/usr/bin/env python3
"""Replay artwork taken from a brand owner's own asset kit, without fetching it."""
import argparse
import hashlib
import json
import xml.etree.ElementTree as ET

from build import ROOT, inline, local_tag, logo_tree, monochrome_colours, paint_hex, verified_content

SOURCE = ROOT / 'sources/official.json'
NS = '{http://www.w3.org/2000/svg}'


# Geometry each element keeps. Paint comes only from the resolved fill.
GEOMETRY = {
    'g': {'transform', 'fill-rule', 'clip-rule'},
    'clipPath': {'id', 'clipPathUnits'},
    'path': {'d', 'fill-rule', 'clip-rule', 'transform'},
    'rect': {'x', 'y', 'width', 'height', 'rx', 'ry', 'transform'},
    'circle': {'cx', 'cy', 'r', 'transform'},
    'ellipse': {'cx', 'cy', 'rx', 'ry', 'transform'},
    'polygon': {'points', 'fill-rule', 'transform'},
    'polyline': {'points', 'fill-rule', 'transform'},
}
SHAPES = {'path', 'rect', 'circle', 'ellipse', 'polygon', 'polyline'}
DROPPED = {'title', 'desc', 'style', 'metadata'}
# Attributes that carry paint or labels, read through logo_tree or discarded.
PAINT = {'fill', 'stroke', 'class', 'style', 'id', 'data-name', 'role', 'aria-label', 'aria-labelledby', 'aria-hidden'}
LINE = {'stroke-width', 'stroke-linecap', 'stroke-linejoin'}  # Kept only for files recorded as drawn with lines.
CARRIED = {'clip-path', 'opacity', 'fill-opacity'}  # Kept as declared, from attributes, classes or style.
ROOT_ONLY = {'viewBox', 'width', 'height', 'x', 'y', '{http://www.w3.org/XML/1998/namespace}space', 'version', 'xmlns', 'focusable', 'preserveAspectRatio'}  # Layout only.


def blur_only(node):
    """Whether a design tool's foreignObject only blurs what is behind the logo and draws nothing."""
    children = list(node)
    return (local_tag(node) == 'foreignObject' and len(children) == 1 and not len(children[0])
            and not (children[0].text or '').strip() and children[0].get('style', '').startswith('backdrop-filter:blur('))


def verbatim(source, name, remove, crop=None):
    """Copy a colour file unchanged except for the named effect elements and build metadata."""
    if crop is not None and (set(crop) != {'viewBox', 'reason'} or not crop['reason'].strip()):
        raise ValueError('A verbatim crop needs a reason and only a viewBox')
    root, _ = logo_tree(source)
    removed = {node.get('id') for node in root.iter() if local_tag(node) in remove and not blur_only(node)}
    if None in removed:
        raise ValueError('Verbatim removals must name identified elements')
    for parent in list(root.iter()):
        for child in list(parent):
            if local_tag(child) in remove | {'desc'}:
                parent.remove(child)
    for node in root.iter():
        if local_tag(node) == 'stop':  # The same paint, written as attributes the SVG allowlist accepts.
            for key, value in (part.split(':', 1) for part in node.attrib.pop('style', '').split(';') if part.strip()):
                node.set(key.strip(), value.strip())
        for key, value in list(node.attrib.items()):
            if key.startswith('data-') or any(value == f'url(#{id})' for id in removed):
                del node.attrib[key]
    for key in ('width', 'height'):
        root.attrib.pop(key, None)
    if crop:
        root.set('viewBox', crop['viewBox'])
    title = ET.Element(NS + 'title')
    title.text = name
    root.insert(0, title)
    return (ET.tostring(root, encoding='unicode') + '\n').encode()


def fill_outlines(source, colour):
    """Replace flat pictures shown through a clip path with that path, painted the picture's one colour.

    Some design tools export a one-colour logo as exact outlines clipping a flat
    bitmap. The outlines are the logo; they are kept unchanged.
    """
    root, own = logo_tree(source)
    clips = {node.get('id'): node for node in root.iter() if local_tag(node) == 'clipPath'}
    output = ET.Element(NS + 'svg', {'viewBox': root.attrib['viewBox']})
    for group in root:
        if local_tag(group) in DROPPED | {'defs'}:
            continue
        reference = own(group).get('clip-path', '')
        if local_tag(group) != 'g' or [local_tag(child) for child in group] != ['image'] or group.get('transform'):
            raise ValueError('Expected only clipped pictures')
        for shape in clips[reference.removeprefix('url(#').removesuffix(')')]:
            tag = local_tag(shape)
            if tag not in SHAPES:
                raise ValueError(f'Unexpected outline: {tag}')
            ET.SubElement(output, NS + tag, {**{k: v for k, v in shape.attrib.items() if k in GEOMETRY[tag]}, 'fill': paint_hex(colour)})
    return ET.tostring(output, encoding='unicode')


def subpaths(data, keep):
    """Keep the listed closed outlines of one path, unchanged, such as the letters of a one-path lockup."""
    parts = ['M' + part for part in data.split('M')[1:]]
    if data.split('M')[0].strip() or 'm' in data or not keep or max(keep) >= len(parts):
        raise ValueError('Subpaths need a path whose outlines each start with an absolute M')
    return ''.join(parts[i] for i in keep)


def prepared(source, name, how):
    """Copy artwork that was cut from, or drawn to match, the brand's own logo and then approved in review."""
    if not how.strip():
        raise ValueError('Prepared artwork must say how it was made')
    root, _ = logo_tree(source)
    title = ET.Element(NS + 'title')
    title.text = name
    root.insert(0, title)
    return (ET.tostring(root, encoding='unicode') + '\n').encode()


def convert(source, name, style='monochrome', crop=None, knockout=None, strokes=False, flatten=None, remove=()):
    """Keep a kit file's geometry and viewBox exactly; only its paint changes.

    Monochrome paints the kit's one ink with currentColor. Colour keeps each
    shape's resolved fill. Shapes the kit leaves unpainted stay unpainted.
    Strokes, gradients, masks, filters, text and images stop the import.

    A recorded crop keeps only the listed shapes (counted in document order,
    outside clip paths) unchanged and sets the viewBox, such as a wordmark that
    a brand publishes only inside a lockup. When the lockup is a single path,
    `subpaths` lists which of its outlines to keep.

    A knockout colour makes a two-colour logo monochrome: shapes in that colour
    are cut out of the ink shapes beneath them through a mask, paths unchanged.

    Flatten, with a reason, makes a one-ink silhouette of a mark published only in
    several colours or gradients: every shape is painted in the one ink.

    `remove` leaves out filters, such as a drop shadow.
    """
    if style not in ('monochrome', 'color'):
        raise ValueError(f'Unknown kit style: {style}')
    if crop is not None and (not crop.get('reason', '').strip() or set(crop) - {'keep', 'subpaths', 'viewBox', 'reason'}):
        raise ValueError('A crop needs a reason and only keep/subpaths/viewBox')
    if knockout and style != 'monochrome':
        raise ValueError('Only monochrome conversions cut out a colour')
    if flatten is not None and (style != 'monochrome' or not flatten.strip()):
        raise ValueError('Only monochrome conversions flatten, with a reason')
    # Monochrome needs exactly one ink among the shapes kept (a crop may leave others out).
    ink = style == 'monochrome'
    knockout = paint_hex(knockout) if knockout else None
    inks, holes = set(), []
    if set(remove) - {'filter'}:
        raise ValueError('Conversions leave out only filters')
    root, own = logo_tree(source)
    output = ET.Element(NS + 'svg', {'viewBox': (crop or {}).get('viewBox', root.attrib['viewBox'])})
    keep = (crop or {}).get('keep')
    counter = iter(range(1_000_000))
    if ink:
        output.set('fill', 'currentColor')
    ET.SubElement(output, NS + 'title').text = name

    def paint(value):
        """The paint's hex, or None for a gradient that a flattened mark repaints."""
        return None if flatten and value.startswith('url(#') else paint_hex(value, current=ink)

    def cut(shape, groups):
        """Keep a hole where its groups place it, now that it moves into the mask."""
        for attributes in reversed(groups):
            group = ET.Element(NS + 'g', attributes)
            group.append(shape)
            shape = group
        holes.append(shape)

    def copy(node, parent, inherited, in_clip, groups=()):
        tag = local_tag(node)
        if tag in DROPPED:
            return
        allowed = ROOT_ONLY if tag == 'svg' else GEOMETRY.get(tag, set()) if tag != 'defs' else set()
        if tag == 'svg' and crop and 'viewBox' in crop and node.get('overflow') == 'visible':
            allowed = allowed | {'overflow'}  # The recorded viewBox already shows what overflowed.
        if strokes and tag in SHAPES | {'g'}:
            allowed = allowed | LINE
        if tag in SHAPES and not in_clip and keep is not None and next(counter) not in keep:
            return
        if tag not in GEOMETRY and tag not in ('svg', 'defs'):
            raise ValueError(f'Unexpected kit element: {tag}')
        unknown = {k for k in node.attrib if not k.startswith('data-')} - allowed - PAINT - CARRIED  # data-* is build metadata.
        unknown -= set(remove)
        if tag == 'g':
            unknown -= LINE  # Without strokes, which stop the import, these draw nothing.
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
            if tag == 'path' and not in_clip and 'subpaths' in (crop or {}):
                attributes['d'] = subpaths(attributes['d'], crop['subpaths'])
            if not in_clip:
                attributes.update({k: v for k, v in declared.items() if k in CARRIED})
            # A group that keeps nothing adds nothing; its children join the parent.
            target = parent if tag == 'g' and not attributes else ET.SubElement(parent, NS + tag, attributes)
            if tag == 'g' and attributes:
                groups = (*groups, attributes)
        if tag in SHAPES and not in_clip:
            fill = current.get('fill', 'black').strip()
            line = current.get('stroke', 'none').strip()
            if line.lower() not in ('none', 'transparent'):
                if not strokes or fill.lower() != 'none':
                    raise ValueError('Kit strokes are not converted')
                target.set('fill', 'none')
                if knockout and paint(line) == knockout:
                    parent.remove(target)
                    target.set('stroke', 'black')
                    cut(target, groups)
                elif ink:
                    inks.add(paint(line))
                    target.set('stroke', 'currentColor')
                else:
                    target.set('stroke', paint_hex(line))
            elif fill.lower() in ('none', 'transparent'):
                target.set('fill', 'none')
            elif knockout and paint(fill) == knockout:
                parent.remove(target)
                target.set('fill', 'black')
                cut(target, groups)
            elif ink:
                inks.add(paint(fill))
            else:
                target.set('fill', paint_hex(fill))
        for child in node:
            if tag == 'defs' and local_tag(child) in ('linearGradient', 'radialGradient', *remove):
                continue  # A shape that uses one stops the import, or is repainted when flattened.
            if tag == 'defs' and local_tag(child) not in DROPPED | {'clipPath'}:
                raise ValueError('Kit defs may hold only clip paths')
            copy(child, target, current, in_clip or tag == 'clipPath', groups)
        if tag == 'defs' and len(target):
            parent.append(target)

    copy(root, None, {}, False)
    if keep is not None and (not keep or max(keep) >= next(counter)):
        raise ValueError('A crop must keep shapes the file has')
    if ink and not flatten and len(inks) != 1:
        raise ValueError(f'Monochrome kit file must paint one ink, found {sorted(inks)}')
    if knockout:
        if not holes:
            raise ValueError('A knockout needs shapes to cut out')
        x, y, width, height = output.get('viewBox').split()
        defs = ET.Element(NS + 'defs')
        mask = ET.SubElement(defs, NS + 'mask', {'id': 'knockout', 'maskUnits': 'userSpaceOnUse',
                                                 'x': x, 'y': y, 'width': width, 'height': height})
        ET.SubElement(mask, NS + 'rect', {'x': x, 'y': y, 'width': width, 'height': height, 'fill': 'white'})
        mask.extend(holes)
        group = ET.Element(NS + 'g', {'mask': 'url(#knockout)'})
        group.extend([child for child in output if local_tag(child) != 'title'])
        for child in list(group):
            output.remove(child)
        output.extend([defs, group])
    return (ET.tostring(output, encoding='unicode') + '\n').encode()


def generate(snapshot):
    assets = {}
    for brand in snapshot['brands'].values():
        monochrome_colours(brand)  # Ink files are colour evidence only, never artwork.
        for file, entry in brand.get('files', {}).items():
            if 'prepared' in entry:
                assets[file] = prepared(verified_content(entry), brand['name'], entry['prepared'])
            elif 'remove' in entry and entry.get('style') == 'color':
                assets[file] = verbatim(verified_content(entry), brand['name'], set(entry['remove']), entry.get('crop'))
            else:
                source = verified_content(entry)
                if 'outlineFill' in entry:
                    source = fill_outlines(source, entry['outlineFill'])
                assets[file] = convert(source, brand['name'], entry.get('style', 'monochrome'),
                                       entry.get('crop'), entry.get('knockout'), entry.get('strokes', False), entry.get('flatten'), entry.get('remove', ()))
    for data in assets.values():
        inline(data.decode())
    return assets


def sync(check=False):
    snapshot = json.loads(SOURCE.read_text())
    assets = generate(snapshot)
    # The same mark from its owner's file corrects an earlier copy; nothing is retired.
    corrected = {file for brand in snapshot['brands'].values() for file, entry in brand.get('files', {}).items()
                 if entry.get('corrects', '').strip()}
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
            if name not in corrected and (name, owner[name]) not in archived:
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
