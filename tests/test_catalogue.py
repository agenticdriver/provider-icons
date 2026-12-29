import hashlib
import json
import re
import copy
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from build import ROOT, colour_file_themes, colour_theme, inline, kit_fill, monochrome_colours, painted, reviewed_colours, single_ink
from sync_lobehub import plan
from sync_lobehub_prs import sync, verified_files, adjust_geometry
from discovery import discovery_metadata, documentation_metadata
from sync_inspiration import sync as sync_inspiration, generate as inspiration_assets
from sync_official import sync as sync_official, generate as official_assets, convert as convert_kit, verbatim, prepared, fill_outlines
import check_history


class CatalogueTests(unittest.TestCase):
    def test_discovery_uses_pinned_source_categories_and_localized_names(self):
        entries = discovery_metadata()
        source = json.loads((ROOT / 'sources/lobehub-discovery.json').read_text())
        self.assertEqual(len(entries), len(json.loads(source['base']['content'])) + sum(len(pr['files']) for pr in source['pullRequests'].values()))
        self.assertEqual(entries['qwen']['category'], 'model')
        self.assertIn('千问', entries['qwen']['fullName'])
        self.assertEqual(entries['appwrite']['category'], 'application')
        self.assertEqual(entries['respira']['category'], 'provider')
        self.assertEqual(entries['happyhorse']['searchTerms'], ['HappyHorse'])
        with self.assertRaises(ValueError):
            documentation_metadata('---\ntitle: Bad\ncategory: NotAnIconCategory\n---', 'https://example.com')

    def test_complete_source_coverage_and_unchanged_originals(self):
        provenance = json.loads((ROOT / 'provenance.json').read_text())
        groups = [provenance['files'], provenance['lobehub']['files'], provenance['lobehubPullRequests']['files'],
                  provenance['inspiration']['files'], provenance['official']['files']]
        hashes = {name: digest for group in groups for name, digest in group.items()}
        self.assertEqual(len(hashes), sum(map(len, groups)), 'Artwork has exactly one provenance owner')
        self.assertEqual(set(hashes), {p.name for p in (ROOT / 'assets').glob('*.svg')})
        for name, digest in hashes.items():
            self.assertEqual(hashlib.sha256((ROOT / 'assets' / name).read_bytes()).hexdigest(), digest, name)

    def test_reviewed_pr_sources_replay_offline_and_detect_tampering(self):
        sync(check=True)
        pr = copy.deepcopy(json.loads((ROOT / 'sources/lobehub-prs.json').read_text())['pullRequests'][0])
        next(iter(pr['files'].values()))['content'] += '\n'
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            verified_files(pr)

    def test_inspiration_sources_replay_offline_and_detect_tampering(self):
        sync_inspiration(check=True)
        snapshot = json.loads((ROOT / 'sources/inspiration.json').read_text())
        for repository in snapshot['repositories'].values():
            self.assertEqual(hashlib.sha256((ROOT / repository['license']).read_bytes()).hexdigest(),
                             repository['licenseSha256'])
        snapshot['icons']['coderabbit']['source']['content'] += '\n'
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            inspiration_assets(snapshot)

    def test_inspiration_artwork_extends_an_existing_mark(self):
        snapshot = json.loads((ROOT / 'sources/inspiration.json').read_text())
        assets = inspiration_assets(snapshot)
        source = snapshot['artworks']['vertexai']['brand']['source']['content']
        self.assertEqual(assets['vertexai-brand-color.svg'].decode(), source)
        self.assertIn(b'currentColor', assets['vertexai-brand.svg'])
        self.assertNotIn('vertexai.svg', assets, 'the standard mark keeps its LobeHub source')
        manifest = json.loads((ROOT / 'manifest.json').read_text())
        self.assertEqual(manifest['icons']['vertexai']['artworks']['brand'],
                         {'color': 'vertexai-brand-color.svg', 'monochrome': 'vertexai-brand.svg'})
        snapshot['artworks']['vertexai']['brand']['source']['content'] += '\n'
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            inspiration_assets(snapshot)

    def test_official_kit_artwork_keeps_geometry_and_identity(self):
        sync_official(check=True)
        snapshot = json.loads((ROOT / 'sources/official.json').read_text())
        files = snapshot['brands']['ideogram']['files']
        assets = official_assets(snapshot)
        for name, entry in files.items():
            self.assertIn(f'viewBox="{ET.fromstring(entry["content"].split("?>", 1)[1]).get("viewBox")}"', assets[name].decode())
            self.assertIn(b'fill="currentColor"', assets[name])
        manifest = json.loads((ROOT / 'manifest.json').read_text())
        self.assertEqual(manifest['icons']['ideogram']['upstreamUrl'], 'https://ideogram.ai/branding/')
        self.assertEqual(manifest['icons']['ideogram']['artworks']['text'], {'monochrome': 'ideogram-text.svg'})
        self.assertEqual(monochrome_colours(snapshot['brands']['ideogram']), {'black': '#232425', 'white': '#FFF9F4'})
        self.assertEqual(manifest['icons']['ideogram']['monochromeColours'], {'black': '#232425', 'white': '#FFF9F4'})
        # A kit that replaces the colour artwork replaces its theme; a retired logo's colours never remain.
        self.assertEqual((manifest['icons']['n8n']['primaryColour'], manifest['icons']['n8n']['colourTheme']), ('#FF91AC', ['#FF91AC']))
        for id in ('ideogram', 'devin'):
            self.assertNotIn('primaryColour', manifest['icons'][id], id)
            self.assertEqual(manifest['icons'][id]['colourTheme'], [], id)
        self.assertEqual(manifest['icons']['openrouter']['primaryColour'], '#C8FF00')  # Colour icon not replaced.
        black_only = copy.deepcopy(snapshot['brands']['ideogram'])
        del black_only['inks']['white']
        self.assertEqual(monochrome_colours(black_only), {'black': '#232425'})
        del black_only['inks']['black']
        self.assertEqual(monochrome_colours(black_only), {})
        self.assertEqual(kit_fill('<svg><style>.a{fill:#fff9f4;}</style></svg>'), ('a', '#FFF9F4'))
        for style in ['.a{fill:#fff}', '.a{fill:#111111}.b{fill:#222222}', '.a{fill:#111111} path{opacity:.5}']:
            with self.assertRaises(ValueError):
                kit_fill(f'<svg><style>{style}</style></svg>')
        files['ideogram.svg']['content'] += '\n'
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            official_assets(snapshot)

    def test_kit_conversion_changes_only_paint_and_refuses_what_it_cannot_keep(self):
        svg = lambda body, root='': f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"{root}>{body}</svg>'
        holes = svg('<path fill="#0f1012" fill-rule="evenodd" d="M0 0H10V10H0Z M3 3H6V6H3Z"/>')
        self.assertEqual(convert_kit(holes, 'X').decode(),
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" fill="currentColor"><title>X</title>'
            '<path fill-rule="evenodd" d="M0 0H10V10H0Z M3 3H6V6H3Z" /></svg>\n')
        # A root fill="none" leaves unpainted shapes unpainted rather than inking them.
        unpainted = convert_kit(svg('<rect width="10" height="10"/><path d="M1 1H2V2Z" fill="#111111"/>', ' fill="none"'), 'X')
        self.assertIn(b'<rect width="10" height="10" fill="none" />', unpainted)
        colour = convert_kit(svg('<rect width="10" height="10" fill="#28E99F"/><path d="M1 1H2V2Z" fill="#2a2a2a"/>'), 'X', 'color')
        self.assertIn(b'fill="#28E99F"', colour)
        self.assertIn(b'fill="#2A2A2A"', colour)
        self.assertNotIn(b'currentColor', colour)
        for body in ['<path d="M0 0H1" stroke="#111111" fill="none"/>',
                     '<defs><linearGradient id="g"><stop stop-color="#111111"/></linearGradient></defs><path d="M0 0H1V1Z" fill="url(#g)"/>',
                     '<text>X</text>', '<path d="M0 0H1V1Z" fill="#111111"/><path d="M2 2H3V3Z" fill="#222222"/>',
                     '<path d="M0 0H1V1Z" fill="#111111" filter="url(#f)"/>']:
            with self.assertRaises(ValueError, msg=body):
                convert_kit(svg(body), 'X')

    def test_recorded_crops_and_removals_keep_the_remaining_artwork_unchanged(self):
        lockup = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 30 10" overflow="visible">'
                  '<path d="M0 0H10V10H0Z" fill="#111111"/><path d="M15 2H30V8H15Z" fill="#111111"/></svg>')
        cut = convert_kit(lockup, 'X', crop={'keep': [1], 'viewBox': '15 2 15 6', 'reason': 'Wordmark only'}).decode()
        self.assertIn('viewBox="15 2 15 6"', cut)
        self.assertIn('d="M15 2H30V8H15Z"', cut)
        self.assertNotIn('M0 0H10', cut)
        for crop in [{'keep': [1], 'viewBox': '15 2 15 6'}, {'keep': [2], 'reason': 'Missing shape'},
                     {'keep': [1], 'reason': 'x', 'scale': 2}]:
            with self.assertRaises(ValueError, msg=crop):
                convert_kit(lockup, 'X', crop=crop)
        with self.assertRaisesRegex(ValueError, 'overflow'):
            convert_kit(lockup, 'X')  # Visible overflow needs an explicit, recorded viewBox.
        mascot = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" width="256" data-tool="x">'
                  '<defs><filter id="shadow"><feDropShadow dx="0" dy="1"/></filter></defs>'
                  '<g filter="url(#shadow)"><circle cx="5" cy="5" r="4" fill="#FB923C" data-tool="y"/></g></svg>')
        kept = verbatim(mascot, 'X', {'filter'}).decode()
        self.assertNotIn('filter', kept)
        self.assertNotIn('data-', kept)
        self.assertIn('<circle cx="5" cy="5" r="4" fill="#FB923C" />', kept)
        inline(kept)
        snapshot = json.loads((ROOT / 'sources/official.json').read_text())
        snapshot['brands']['hopbase']['files']['hopbase-color.svg'].pop('style')
        with self.assertRaisesRegex(ValueError, 'Unsupported logo paint'):
            official_assets(snapshot)  # Only colour files are copied verbatim; a gradient is never one ink.
        # Trimming the margin of a verbatim file changes only its viewBox, and a blur of the backdrop draws nothing.
        blur = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><foreignObject><div xmlns="http://www.w3.org/1999/xhtml" '
                'style="backdrop-filter:blur(2px)">{}</div></foreignObject><defs><linearGradient id="a"><stop style="stop-color:#112233;stop-opacity:1"/>'
                '</linearGradient></defs><path d="M2 2H4V4Z" fill="url(#a)"/></svg>')
        trimmed = verbatim(blur.format(''), 'X', {'foreignObject'}, {'viewBox': '2 2 2 2', 'reason': 'Margin'}).decode()
        self.assertIn('viewBox="2 2 2 2"', trimmed)
        self.assertIn('<stop stop-color="#112233" stop-opacity="1" />', trimmed)
        self.assertNotIn('foreignObject', trimmed)
        inline(trimmed)
        with self.assertRaisesRegex(ValueError, 'identified'):
            verbatim(blur.format('Text'), 'X', {'foreignObject'})
        with self.assertRaisesRegex(ValueError, 'only a viewBox'):
            verbatim(blur.format(''), 'X', {'foreignObject'}, {'keep': [0], 'viewBox': '2 2 2 2', 'reason': 'Margin'})

    def test_one_path_lockups_keep_only_the_listed_outlines(self):
        lockup = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 30 10"><path d="{}" fill="#111111"/></svg>'
        crop = {'keep': [0], 'subpaths': [1, 2], 'viewBox': '15 0 15 10', 'reason': 'Wordmark only'}
        cut = convert_kit(lockup.format('M0 0H10V10ZM15 0H20V9ZM21 0H30V9Z'), 'X', crop=crop).decode()
        self.assertIn('d="M15 0H20V9ZM21 0H30V9Z"', cut)
        for data in ('M0 0H10V10Zm15 0H20V9ZM21 0H30V9Z', 'M0 0H10V10ZM15 0H20V9Z'):  # Relative start; missing outline.
            with self.assertRaisesRegex(ValueError, 'Subpaths'):
                convert_kit(lockup.format(data), 'X', crop=crop)

    def test_marks_published_only_in_colour_flatten_with_a_reason(self):
        tile = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><defs><linearGradient id="a"><stop stop-color="#3E5CF4"/></linearGradient></defs>'
                '<rect width="9" height="9" fill="url(#a)"/><path d="M2 2H4V4Z" fill="#fff"/></svg>')
        for reason in (None, ' '):
            with self.assertRaises(ValueError):
                convert_kit(tile, 'X', knockout='#FFFFFF', flatten=reason)
        mono = convert_kit(tile, 'X', knockout='#FFFFFF', flatten='Published only with a gradient.').decode()
        self.assertIn('<g mask="url(#knockout)"><rect width="9" height="9" /></g>', mono)
        self.assertNotIn('Gradient', mono)
        with self.assertRaises(ValueError):
            convert_kit(tile, 'X', 'color', flatten='Colour files keep their colours.')

    def test_two_colour_kits_become_monochrome_by_cutting_out_a_colour(self):
        tile = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10" fill="#161F34"/>'
                '<path d="M2 2H4V4H2Z" fill="#7FC8FF"/></svg>')
        mono = convert_kit(tile, 'X', knockout='#7fc8ff').decode()
        self.assertIn('<mask id="knockout" maskUnits="userSpaceOnUse" x="0" y="0" width="10" height="10">', mono)
        self.assertIn('<path d="M2 2H4V4H2Z" fill="black" />', mono)
        self.assertIn('<g mask="url(#knockout)"><rect width="10" height="10" /></g>', mono)
        inline(mono)
        with self.assertRaises(ValueError):
            convert_kit(tile, 'X')  # Two inks without a knockout stop the import.
        with self.assertRaises(ValueError):
            convert_kit(tile, 'X', knockout='#123456')  # Nothing to cut out still leaves two inks.
        moved = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10" fill="#fff"/>'
                 '<g transform="translate(2 3)"><path fill="#d30" d="M0 0h1v1z"/></g></svg>')
        self.assertIn('<g transform="translate(2 3)"><path d="M0 0h1v1z" fill="black" /></g></mask>',
                      convert_kit(moved, 'X', knockout='#DD3300').decode())  # A hole stays where its group puts it.

    def test_every_company_links_all_its_icons(self):
        manifest = json.loads((ROOT / 'manifest.json').read_text())['icons']
        companies = json.loads((ROOT / 'sources/companies.json').read_text())['companies']
        for name, company in companies.items():
            self.assertGreater(len(company['icons']), 1, name)
            for icon in company['icons']:
                self.assertEqual((manifest[icon]['company'], manifest[icon]['alternatives']), (name, company['icons']))
            for source in company.get('sources', {}).values(): self.assertTrue(source.startswith('https://'), source)
        self.assertEqual({'microsoft', 'azure', 'azureai', 'bing', 'copilot', 'github', 'githubcopilot'}, set(companies['Microsoft']['icons']))
        for icon, entry in manifest.items():  # A name such as "Aya (Cohere)" already says whose it is.
            owner = re.search(r'[（(]([^）)]+)[）)]$', entry.get('fullName', ''))
            if owner and owner[1].lower() in manifest: self.assertIn(owner[1].lower(), entry['alternatives'], icon)

    def test_prepared_artwork_is_copied_as_approved_and_says_how_it_was_made(self):
        source = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2 2"><path d="M0 0h2v2z" fill="currentColor"/></svg>'
        copied = prepared(source, 'Brand', 'Traced from its picture.').decode()
        self.assertEqual(copied.replace('<title>Brand</title>', '').replace(' />', '/>').strip(), source)
        with self.assertRaisesRegex(ValueError, 'how it was made'): prepared(source, 'Brand', ' ')

    def test_reviewed_black_and_white_come_from_the_brands_logo(self):
        brand = {'primary': None, 'palette': [], 'monochrome': {'black': '#112233'}, 'sources': [{'kind': 'logo', 'colours': ['#112233']}]}
        self.assertEqual(reviewed_colours({'x': brand})['x']['monochromeColours'], {'black': '#112233'})
        with self.assertRaisesRegex(ValueError, 'own logo'):
            reviewed_colours({'x': {**brand, 'monochrome': {'black': '#000001'}}})

    def test_renamed_brands_get_new_linked_icons_from_their_own_files(self):
        manifest = json.loads((ROOT / 'manifest.json').read_text())['icons']
        self.assertEqual(manifest['agno']['alternatives'], ['phidata', 'agno'])
        self.assertEqual(manifest['phidata']['monochrome'], 'phidata.svg')  # The old brand stays.
        self.assertIn('spacexsi', manifest['xai']['alternatives'])
        for old, new in [('codebuff', 'freebuff'), ('slock', 'raft'), ('giteeai', 'moark')]:
            self.assertEqual(manifest[old]['alternatives'], [old, new])
        self.assertEqual(manifest['spacexsi']['artworks'], {'text': {'monochrome': 'spacexsi-text.svg'}})
        self.assertEqual(manifest['spacexsi']['fullName'], 'SpaceX Super Intelligence')
        names = (ROOT / 'react-names.js').read_text()
        self.assertIn('"agno":"Agno"', names)
        self.assertIn('"spacexsi":"SpaceXSI"', names)

    def test_light_and_dark_colour_files_and_kept_themes(self):
        manifest = json.loads((ROOT / 'manifest.json').read_text())['icons']
        self.assertEqual(manifest['hopbase']['primaryColour'], '#C45100')  # Kept on purpose, with a reason.
        self.assertEqual(manifest['openrouter']['primaryColour'], '#C8FF00')  # The default is unchanged.
        self.assertEqual(manifest['openrouter']['primaryColours'], {'light': '#7624F4', 'dark': '#C8FF00'})
        self.assertEqual(manifest['openrouter']['colorThemes']['icon'], {'light': 'openrouter-color-light.svg', 'dark': 'openrouter-color.svg'})
        self.assertEqual(manifest['litellm']['colorThemes']['text']['dark'], 'litellm-text-color-dark.svg')
        self.assertNotIn('primaryColours', manifest['claude'])
        # A pair drawn in several colours names its main ones; the build checks each file paints them.
        self.assertEqual(manifest['assemblyai']['primaryColours'], {'light': '#1D1B16', 'dark': '#FFFFFF'})
        self.assertEqual(manifest['assemblyai']['primaryColour'], '#1D1B16')
        self.assertEqual(colour_file_themes('x', {'x-color.svg'}), {})
        with self.assertRaises(ValueError):
            colour_file_themes('x', {'x-color.svg', 'x-color-light.svg', 'x-color-dark.svg'})

    def test_main_colours_come_from_the_brands_own_logo_guideline_or_kit(self):
        brands = json.loads((ROOT / 'sources/brand-colours.json').read_text())['brands']
        manifest = json.loads((ROOT / 'manifest.json').read_text())['icons']
        for id, brand in brands.items():
            self.assertEqual(manifest[id].get('primaryColour'), brand['primary'], id)
            self.assertEqual(manifest[id]['colourTheme'], brand['palette'], id)
        self.assertEqual(manifest['parallel']['monochromeColours'], {'black': '#1D1C1A', 'white': '#FCFBFA'})  # Inks are kept.
        self.assertEqual([id for id, brand in brands.items() if 'exception' in brand], ['minimax'])
        def brand(kind, primary='#112233', **extra):
            return {'x': {'primary': primary, 'palette': ['#112233'], 'sources': [{'kind': kind, 'colours': ['#112233']}], **extra}}
        self.assertEqual(reviewed_colours(brand('logo')), {'x': {'primaryColour': '#112233', 'colourTheme': ['#112233']}})
        self.assertEqual(reviewed_colours(brand('website', None)), {'x': {'colourTheme': ['#112233']}})
        with self.assertRaisesRegex(ValueError, 'not in the brand'):
            reviewed_colours(brand('website'))
        reviewed_colours(brand('website', exception='A stated reason.'))
        with self.assertRaisesRegex(ValueError, 'not in the brand'):
            reviewed_colours(brand('artwork'))

    def test_white_tiles_are_never_main_colours(self):
        define = "export const COLOR_PRIMARY = '{}';\nexport const COLOR_SECONDARY = '#112233';".format
        self.assertEqual(colour_theme(define('#fff')), {'colourTheme': ['#112233']})
        self.assertEqual(colour_theme(define('#000')), {'primaryColour': '#000000', 'colourTheme': ['#000000', '#112233']})
        manifest = json.loads((ROOT / 'manifest.json').read_text())['icons']
        self.assertEqual([id for id, entry in manifest.items() if entry.get('primaryColour') == '#FFFFFF'], [])

    def test_palettes_read_from_shipped_artwork_are_painted_in_it(self):
        brands = json.loads((ROOT / 'sources/brand-colours.json').read_text())['brands']
        for id, brand in brands.items():
            for source in brand['sources']:
                if source['kind'] == 'artwork':
                    self.assertLessEqual(set(source['colours']), painted(f'{id}-color.svg'), id)

    def test_clipped_flat_pictures_become_their_own_outlines(self):
        source = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 9 9"><defs>'
                  '<clipPath id="a"><path d="M0 0H9V9Z"/></clipPath></defs><g clip-path="url(#a)"><image xlink:href="data:x"/></g>{}</svg>')
        result = convert_kit(fill_outlines(source.format(''), '#0117BE'), 'X', 'color').decode()
        self.assertIn('<path d="M0 0H9V9Z" fill="#0117BE" />', result)
        self.assertNotIn('image', result)
        with self.assertRaises(ValueError):
            fill_outlines(source.format('<path d="M0 0H1Z"/>'), '#0117BE')

    def test_line_drawn_kit_files_are_converted_only_when_recorded(self):
        source = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9" fill="none"><rect width="9" height="9" fill="#111111"/><path d="M0 0H9" stroke="#7FC8FF" stroke-width="2"/></svg>'
        with self.assertRaises(ValueError):
            convert_kit(source, 'X', 'color')
        self.assertIn('<path d="M0 0H9" stroke-width="2" fill="none" stroke="#7FC8FF" />', convert_kit(source, 'X', 'color', strokes=True).decode())
        mono = convert_kit(source, 'X', knockout='#7FC8FF', strokes=True).decode()
        self.assertIn('stroke="black"', mono[mono.index('<mask'):mono.index('</mask>')])
        self.assertNotIn('#', mono.replace('url(#knockout)', ''))

    def test_kit_takeover_requires_the_retired_artwork_in_history(self):
        sync_official(check=True)
        import sync_official as module
        original = module.ROOT
        import shutil, tempfile
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for part in ('sources', 'history'):
                shutil.copytree(original / part, root / part)
            (root / 'assets').mkdir()
            for claimed in official_assets(json.loads((original / 'sources/official.json').read_text())):
                shutil.copy(original / 'assets' / claimed, root / 'assets' / claimed)
            shutil.copy(original / 'provenance.json', root / 'provenance.json')
            provenance = json.loads((root / 'provenance.json').read_text())
            name = 'cline.svg'
            digest = provenance['official']['files'].pop(name)
            provenance['lobehub']['files'][name] = digest
            (root / 'provenance.json').write_text(json.dumps(provenance))
            index = json.loads((root / 'history/history.json').read_text())
            for record in index['icons']['cline']:
                record['sources'].pop(name)
            (root / 'history/history.json').write_text(json.dumps(index))
            module.ROOT, module.SOURCE = root, root / 'sources/official.json'
            try:
                with self.assertRaisesRegex(ValueError, 'Archive the retired cline.svg first'):
                    module.sync()
            finally:
                module.ROOT, module.SOURCE = original, original / 'sources/official.json'

    def test_logo_history_ships_apart_from_the_catalogue_and_detects_tampering(self):
        main = json.loads((ROOT / 'package.json').read_text())
        self.assertIn('history', main['files'])
        self.assertEqual(main['exports']['./history.json'], './history/history.json')
        for path in [ROOT / name for name in ('manifest.json', 'manifest.js', 'index.js', 'svg.js', 'svg-data.js', 'dom.js', 'react.js')] + sorted((ROOT / 'react').glob('*.js')):
            self.assertNotIn('history/', path.read_text(), path.name)  # Nothing current pulls in a retired logo.
        check_history.check()
        import shutil, tempfile
        original = check_history.HISTORY
        with tempfile.TemporaryDirectory() as folder:
            copy_of = Path(folder) / 'history'
            shutil.copytree(original, copy_of)
            check_history.HISTORY = copy_of
            try:
                record = json.loads((copy_of / 'history.json').read_text())['icons']['ideogram'][0]
                archived = copy_of / record['files']['icon']['monochrome']
                kept = archived.read_bytes()
                archived.write_bytes(kept.replace(b'<path', b'<path ', 1))
                with self.assertRaisesRegex(ValueError, 'Archived artwork changed'):
                    check_history.check_archive()
                archived.write_bytes(kept)
                (copy_of / 'stray.svg').write_text('<svg/>')
                with self.assertRaisesRegex(ValueError, 'Unlisted'):
                    check_history.check_archive()
            finally:
                check_history.HISTORY = original

    def test_single_ink_reads_only_the_logo_paint(self):
        ns = 'xmlns="http://www.w3.org/2000/svg"'
        cases = {
            f'<svg {ns}><path fill="#0d121c" d="M0 0h1v1z"/></svg>': '#0D121C',
            f'<svg {ns}><g fill="#FFFEFB"><path d="M0 0h1v1z"/><rect width="1" height="1"/></g></svg>': '#FFFEFB',
            f'<svg {ns}><style>.a{{fill:#201926}}</style><path class="a" d="M0 0h1v1z"/></svg>': '#201926',
            f'<svg {ns}><defs><clipPath id="c"><rect width="9" height="9" fill="white"/></clipPath></defs>'
            f'<g clip-path="url(#c)"><path fill="#262626" d="M0 0h1v1z"/></g></svg>': '#262626',
            f'<svg {ns}><defs><linearGradient id="g"><stop stop-color="#1A1D23"/><stop offset="1" stop-color="#1a1d23"/></linearGradient></defs>'
            f'<path fill="url(#g)" d="M0 0h1v1z"/></svg>': '#1A1D23',
            f'<svg {ns}><path style="fill:#262626;fill:color(display-p3 0.1500 0.1500 0.1500)" d="M0 0h1v1z"/></svg>': '#262626',
        }
        for svg, ink in cases.items():
            self.assertEqual(single_ink(svg), ink)
        for svg in [f'<svg {ns}><path d="M0 0h1v1z"/><path fill="#111111" d="M0 0h1v1z"/></svg>',  # default black + another ink
                    f'<svg {ns}><path fill="#111" stroke="#222" d="M0 0h1v1z"/></svg>',
                    f'<svg {ns}><image href="x.png"/></svg>',
                    f'<svg {ns}><path fill="currentColor" d="M0 0h1v1z"/></svg>',
                    f'<svg {ns}><style>path{{fill:#111}}</style><path d="M0 0h1v1z"/></svg>']:
            with self.assertRaises(ValueError, msg=svg):
                single_ink(svg)
        pure = {'name': 'Pure', 'inks': {'white': {'logo': {'content': f'<svg {ns}><path fill="#fff" d="M0 0h1v1z"/></svg>'}}}}
        data = pure['inks']['white']['logo']['content'].encode()
        pure['inks']['white']['logo'].update(sha256=hashlib.sha256(data).hexdigest(),
                                             gitBlob=hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest())
        with self.assertRaisesRegex(ValueError, 'default'):
            monochrome_colours(pure)

    def test_reviewed_geometry_adjustments_preserve_paths(self):
        svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 30 24"><path d="M18 5L29 9"/></svg>'
        adjusted = adjust_geometry(svg, {'viewBox': '18 4.75 11.25 4.5', 'flipY': 24, 'reason': 'Fix source framing'})
        self.assertIn(b'd="M18 5L29 9"', adjusted)
        self.assertIn(b'viewBox="18 4.75 11.25 4.5"', adjusted)
        self.assertIn(b'translate(0 24) scale(1 -1)', adjusted)
        for entry in [{'viewBox': '0 0 -1 1'}, {'viewBox': '0 0 nan 1'}, {'flipY': float('inf')}, {'script': 'bad'}]:
            with self.assertRaises(ValueError):
                adjust_geometry(svg, {**entry, 'reason': 'Invalid adjustment'})

    def test_import_plan_covers_variants_without_creating_extra_icons(self):
        result = plan([{'id': 'Example', 'title': 'Example AI'}],
                      {'example.svg', 'example-color.svg', 'example-text.svg', 'example-brand.svg'})
        self.assertEqual(list(result), ['example'])
        self.assertEqual(result['example']['artworks']['text'], {'monochrome': 'example-text.svg'})

    def test_incomplete_or_unknown_upstream_artwork_fails(self):
        toc = [{'id': 'Example', 'title': 'Example'}]
        for files in [{'example-color.svg'}, {'example.svg', 'example-unexpected.svg'},
                      {'example.svg', 'example-brand-color.svg'}]:
            with self.assertRaises(ValueError):
                plan(toc, files)
        with self.assertRaises(ValueError):
            plan(toc + toc, {'example.svg'})

    def test_safe_rendering_styles_survive_but_active_content_is_rejected(self):
        svg = '<svg xmlns="http://www.w3.org/2000/svg" style="flex:none;line-height:1;filter:grayscale(100%)"><path style="mix-blend-mode:screen" d="M0 0"/></svg>'
        output = inline(svg)
        self.assertIn('filter:grayscale(100%)', output)
        self.assertIn('mix-blend-mode:screen', output)
        self.assertNotIn('flex', output)
        for content in ['<script/>', '<use href="https://example.com/icon.svg"/>',
                        '<text font-family="Arial">Font-dependent wordmark</text>',
                        '<path onload="alert(1)"/>', '<path fill="url(https://example.com)"/>',
                        '<path style="filter:url(https://example.com)"/>',
                        '<path style="background:url(javascript:alert(1))"/>']:
            with self.assertRaises(ValueError):
                inline(f'<svg xmlns="http://www.w3.org/2000/svg">{content}</svg>')


if __name__ == '__main__':
    unittest.main()
