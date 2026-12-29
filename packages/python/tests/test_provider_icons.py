"""Checks the generated or installed package against this repository and its JavaScript library.

Generate it first: python3 scripts/build_python.py
"""

import copy
import hashlib
import json
import pickle
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import provider_icons
from provider_icons import get_icon, list_icons, search_icons

REPOSITORY = Path(__file__).resolve().parents[3]


def icon_id(icon):
    return icon and icon.id


class ParityTest(unittest.TestCase):
    """The JavaScript library is the reference for every icon and option."""

    @classmethod
    def setUpClass(cls):
        cls.cases = {}
        script = Path(__file__).with_name("parity.mjs")
        with subprocess.Popen(["node", script], stdout=subprocess.PIPE, encoding="utf-8") as node:
            for line in node.stdout:
                kind, *case = json.loads(line)
                cls.cases.setdefault(kind, []).append(case)
        if node.returncode:
            raise RuntimeError(f"parity.mjs failed with exit code {node.returncode}")

    def compare(self, kind, actual):
        cases = self.cases[kind]
        wrong = []
        for case in cases:
            found = actual(*case[:-1])
            if found != case[-1]:
                wrong.append(f"{kind} {case[:-1]}: JavaScript {case[-1]!r}, Python {found!r}")
        self.assertTrue(cases)
        if wrong:
            self.fail(f"{len(wrong)} of {len(cases)} differ:\n" + "\n".join(wrong[:10]))

    def test_metadata(self):
        cases = self.cases["icon"]
        self.assertEqual([icon.id for icon in list_icons()], [case[0] for case in cases])
        for id, entry, aliases in cases:
            icon = get_icon(id)
            with self.subTest(id):
                self.assertEqual(icon.name, entry["name"])
                self.assertEqual(icon.full_name, entry.get("fullName"))
                self.assertEqual(icon.category, entry.get("category"))
                self.assertEqual(icon.company, entry.get("company"))
                self.assertEqual(icon.upstream_url, entry.get("upstreamUrl"))
                self.assertEqual(list(icon.aliases), aliases)
                self.assertEqual(list(icon.search_terms), entry["searchTerms"])
                self.assertEqual(list(icon.alternatives), entry["alternatives"])
                self.assertEqual(list(icon.artworks), ["icon", *entry.get("artworks", {})])
                self.assertEqual(icon.primary_colour, entry.get("primaryColour"))
                self.assertEqual(list(icon.colour_theme), entry["colourTheme"])
                both = icon.primary_colours
                self.assertEqual(
                    both and {"light": both.light, "dark": both.dark}, entry.get("primaryColours")
                )
                inks = icon.monochrome_colours
                self.assertEqual(
                    inks and {key: value for key in ("black", "white") if (value := getattr(inks, key))},
                    entry.get("monochromeColours"),
                )

    def test_resolve(self):
        def resolve(id, options):
            icon = get_icon(id)
            found = icon.resolve(**options)
            self.assertEqual(icon.path(**options), found and found.path)
            return found and {
                "id": found.id,
                "name": found.name,
                "file": found.file,
                "style": found.style,
                "artwork": found.artwork,
                "requestedStyle": found.requested_style,
                "alternatives": list(found.alternatives),
            }

        self.compare("resolve", resolve)

    def test_svg(self):
        def svg(id, options, drawing):
            source = get_icon(id).svg(**options, **{"prefix": "test", **drawing})
            return source and hashlib.sha256(source.encode()).hexdigest()

        self.compare("svg", svg)

    def test_lookup(self):
        self.compare("lookup", lambda name, variant: icon_id(get_icon(name, variant=variant)))

    def test_variants(self):
        self.compare("variant", lambda id, variant: icon_id(get_icon(id, variant=variant)))
        expected = {(id, variant) for id, variant, _ in self.cases["variant"]}
        names = [name for icon in list_icons() for name in (icon.id, *icon.aliases)]
        found = {
            (id, variant)
            for id in names
            for variant in (*names, "unknown-provider", "", "CLAUDE")
            if get_icon(id, variant=variant)
        }
        self.assertEqual(found, expected)

    def test_search(self):
        self.compare(
            "search",
            lambda query, category: [icon.id for icon in search_icons(query, category=category)],
        )


class PackageTest(unittest.TestCase):
    def test_holds_exactly_this_repositorys_artwork(self):
        package = Path(provider_icons.__file__).parent
        source = {file.name: file.read_bytes() for file in (REPOSITORY / "assets").glob("*.svg")}
        shipped = {file.name: file.read_bytes() for file in (package / "assets").iterdir()}
        self.assertEqual(shipped.keys(), source.keys())
        self.assertEqual([name for name in source if shipped[name] != source[name]], [])
        self.assertEqual({file.name for file in (package / "inline").iterdir()}, source.keys())

    def test_version(self):
        version = json.loads((REPOSITORY / "package.json").read_text())["version"]
        self.assertEqual(provider_icons.__version__, version.replace("-alpha.", "a"))

    def test_import_reads_no_catalogue_or_artwork(self):
        script = (
            "import sys\n"
            "opened = []\n"
            "sys.addaudithook(lambda event, args: event == 'open' and opened.append(str(args[0])))\n"
            "import provider_icons\n"
            "assert not [file for file in opened if file.endswith(('.svg', '.json'))], opened\n"
            "provider_icons.get_icon('claude').svg()\n"
            "assert len([file for file in opened if file.endswith('.svg')]) == 1, opened\n"
        )
        subprocess.run([sys.executable, "-c", script], check=True)

    def test_notebook_display(self):
        for shown in (get_icon("claude"), get_icon("claude").resolve(style="color")):
            self.assertEqual(ET.fromstring(shown._repr_svg_()).get("height"), "32")
            self.assertEqual(shown._repr_html_(), shown._repr_svg_())

    def test_default_ids_keep_different_artwork_apart(self):
        owners = {}
        for icon in list_icons():
            for ink in (None, "black", "white"):
                for artwork in icon.artworks:
                    for style in ("monochrome", "color"):
                        for theme in ("light", "dark"):
                            markup = icon.svg(style=style, artwork=artwork, theme=theme, ink=ink)
                            for node in ET.fromstring(markup).iter():
                                if id := node.get("id"):
                                    self.assertEqual(owners.setdefault(id, markup), markup)
        self.assertTrue(owners)

    def test_icons_are_immutable_and_can_be_cached(self):
        icon = get_icon("openrouter")
        with self.assertRaises(AttributeError):
            icon.name = "Other"
        search_icons("claude").clear()
        list_icons().clear()
        self.assertTrue(search_icons("claude") and list_icons())
        self.assertEqual(pickle.loads(pickle.dumps(icon)), icon)
        self.assertEqual(copy.deepcopy(icon), icon)
        self.assertEqual(len({icon, copy.deepcopy(icon)}), 1)


if __name__ == "__main__":
    unittest.main()
