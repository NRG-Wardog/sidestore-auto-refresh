"""Read exact maintained owner bytes; no historical fixture fallback."""
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def owner_pin(owner="LiveContainer"):
    return json.loads(((ROOT/'ci/build/candidate-graph.json')).read_text())["owners"][owner][1]


def owner_root(owner="LiveContainer"):
    variable = {"AnisetteKit": "MAINTAINED_ANISETTEKIT_TEST_SOURCE",
                "LiveContainer": "MAINTAINED_LIVE_CONTAINER_TEST_SOURCE",
                "idevice": "MAINTAINED_IDEVICE_TEST_SOURCE",
                "SideStore": "MAINTAINED_SIDESTORE_TEST_SOURCE",
                "SideStore/Dependencies/SideSign": "MAINTAINED_SIDESIGN_TEST_SOURCE",
                "SideStore/Dependencies/minimuxer": "MAINTAINED_MINIMUXER_TEST_SOURCE"}[owner]
    return Path(os.environ.get(variable, ROOT/"sources"/owner))


def owner_source(source_path, owner="LiveContainer"):
    expected = owner_pin(owner)
    root = owner_root(owner)
    actual = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
    if actual != expected:
        raise ValueError(f'{owner} checkout is not the current pinned owner')
    committed = subprocess.check_output(['git', '-C', str(root), 'show', f'{expected}:{source_path}'])
    path = root/source_path
    actual_source = path.read_bytes() if not path.is_symlink() else None
    if actual_source is None or actual_source.replace(b'\r\n', b'\n') != committed.replace(b'\r\n', b'\n'):
        raise ValueError(f'{owner} source differs from its pinned Git blob')
    return committed.decode('utf-8')
