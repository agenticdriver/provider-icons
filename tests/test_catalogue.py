import hashlib
import json
import copy
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from build import ROOT, inline, kit_fill, monochrome_colours
from sync_lobehub import plan
from sync_lobehub_prs import sync, verified_files, adjust_geometry
from discovery import discovery_metadata, documentation_metadata
from sync_inspiration import sync as sync_inspiration, generate as inspiration_assets
from sync_official import sync as sync_official, generate as official_assets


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
        unpaired = copy.deepcopy(snapshot['brands']['ideogram'])
        del unpaired['whiteFiles']['ideogram-text.svg']
        with self.assertRaisesRegex(ValueError, 'same artwork'):
            monochrome_colours(unpaired)
        self.assertEqual(kit_fill('<svg><style>.a{fill:#fff9f4;}</style></svg>'), ('a', '#FFF9F4'))
        for style in ['.a{fill:#fff}', '.a{fill:#111111}.b{fill:#222222}', '.a{fill:#111111} path{opacity:.5}']:
            with self.assertRaises(ValueError):
                kit_fill(f'<svg><style>{style}</style></svg>')
        files['ideogram.svg']['content'] += '\n'
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            official_assets(snapshot)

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
