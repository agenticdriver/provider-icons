#!/usr/bin/env python3
"""Generate the buildable Python package in work/packages/python/ from the icon catalogue."""
import json
import re
import shutil
import subprocess
from pathlib import Path

from build import ROOT, inline

SOURCE = ROOT / 'packages/python'
OUTPUT = ROOT / 'work/packages/python'
# The JavaScript library's own order, so names never sort differently between the two.
NAME_ORDER = "import {searchProviderIcons} from './index.js'; console.log(JSON.stringify(searchProviderIcons().map(icon => icon.id)))"

def python_version(version):
    """The same version in Python's spelling: 1.4.0-alpha.1 becomes 1.4.0a1."""
    match = re.fullmatch(r'(\d+\.\d+\.\d+)(?:-alpha\.(\d+))?', version)
    if not match: raise ValueError(f'Use a stable or alpha.N version, not {version}')
    return match[1] + (f'a{match[2]}' if match[2] else '')

def main():
    version = json.loads((ROOT / 'package.json').read_text())['version']
    manifest = json.loads((ROOT / 'manifest.json').read_text())
    if manifest['packageVersion'] != version:
        raise SystemExit('manifest.json has another version; run npm run build')
    order = json.loads(subprocess.run(['node', '--input-type=module', '-e', NAME_ORDER], cwd=ROOT,
                                      check=True, capture_output=True, encoding='utf-8').stdout)
    if sorted(order) != sorted(manifest['icons']):
        raise SystemExit('manifest.js has other icons than manifest.json; run npm run build')

    if OUTPUT.exists(): shutil.rmtree(OUTPUT)
    shutil.copytree(SOURCE, OUTPUT, ignore=shutil.ignore_patterns('tests', 'requirements-dev.*', '__pycache__', '.*'))
    for name in ('LICENSE', 'NOTICE'): shutil.copyfile(ROOT / name, OUTPUT / name)
    shutil.copytree(ROOT / 'licenses', OUTPUT / 'licenses')

    package = OUTPUT / 'src/provider_icons'
    (package / '_version.py').write_text(f"__version__ = '{python_version(version)}'\n")
    catalog = {'icons': manifest['icons'], 'aliases': manifest['aliases'], 'nameOrder': order}
    (package / 'catalog.json').write_text(json.dumps(catalog, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (package / 'assets').mkdir()
    (package / 'inline').mkdir()
    files = sorted((ROOT / 'assets').glob('*.svg'))
    for file in files:
        shutil.copyfile(file, package / 'assets' / file.name)
        (package / 'inline' / file.name).write_text(inline(file.read_text(encoding='utf-8')), encoding='utf-8', newline='\n')
    print(f'Generated provider-icons {python_version(version)} with {len(files)} SVGs in {OUTPUT.relative_to(ROOT)}')

if __name__ == '__main__': main()
