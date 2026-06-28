"""
merge_requirements.py

Scans user app folders in the project root for requirements.txt files,
merges new packages into the root requirements.txt with source comments,
and reports conflicts.

Run via:  template_tools\\merge_requirements.bat
     or:  .venv\\Scripts\\python template_tools\\merge_requirements.py
"""

import os
import re
import sys
from pathlib import Path
from datetime import date

# ── Folders that are part of the DSI template — never scan these ─────────────
TEMPLATE_DIRS = {
    'hub',
    '_examples',
    '_template',
    '_importer',
    '_setup_done',
    'template_tools',
    '.venv',
    '__pycache__',
}

ROOT_REQUIREMENTS = 'requirements.txt'

# ─────────────────────────────────────────────────────────────────────────────

def parse_requirements(path):
    """
    Parse a requirements.txt and return a dict of {normalised_name: original_line}.
    Skips blank lines, comments, and options like -r / -c / -e.
    """
    packages = {}
    try:
        with open(path, encoding='utf-8', errors='replace') as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith('#') or line.startswith('-'):
                    continue
                m = re.match(r'^([A-Za-z0-9_\-\.]+)', line)
                if m:
                    key = _normalise(m.group(1))
                    packages[key] = line
    except OSError as exc:
        print(f"  WARNING: Could not read {path}: {exc}")
    return packages


def _normalise(name):
    """Lowercase and replace hyphens with underscores for consistent comparison."""
    return name.lower().replace('-', '_')


def _version_spec(line):
    """Extract the version specifier portion of a requirement line."""
    m = re.search(r'[><=!~\[].*', line.strip())
    return m.group(0).strip() if m else ''


def versions_conflict(existing, incoming):
    """
    Return True when two lines refer to the same package but different constraints.
    Identical lines and lines that merely differ in whitespace are not conflicts.
    If one line has no version constraint and the other does, that IS flagged so
    the developer is aware the incoming package will add a new constraint.
    """
    if existing.strip() == incoming.strip():
        return False
    v_exist = _version_spec(existing)
    v_new = _version_spec(incoming)
    return v_exist != v_new


# ─────────────────────────────────────────────────────────────────────────────

def main():
    root = Path(__file__).resolve().parent.parent  # template_tools/ is one level down

    print()
    print('=' * 62)
    print('  DSI Requirements Merger')
    print('=' * 62)
    print(f'  Project root: {root}')
    print()

    # ── Categorise top-level subdirectories ───────────────────────────────────
    with_reqs = []      # [(folder_name, Path)]
    without_reqs = []   # [folder_name]

    try:
        entries = sorted(os.scandir(root), key=lambda e: e.name.lower())
    except OSError as exc:
        print(f'  ERROR: Cannot scan project root: {exc}')
        return

    for entry in entries:
        if not entry.is_dir():
            continue
        name = entry.name
        if name in TEMPLATE_DIRS or name.startswith('_') or name.startswith('.'):
            continue
        req_path = Path(entry.path) / 'requirements.txt'
        if req_path.exists():
            with_reqs.append((name, req_path))
        else:
            without_reqs.append(name)

    total = len(with_reqs) + len(without_reqs)

    if total == 0:
        print('  No user app folders found in the project root.')
        print('  Copy your app folder(s) here alongside hub/, then re-run.')
        print()
        return

    # ── Scan summary ──────────────────────────────────────────────────────────
    print(f'  User app folders found: {total}')
    print()

    if with_reqs:
        print('  requirements.txt found in:')
        for name, _ in with_reqs:
            print(f'    +  {name}/')
    if without_reqs:
        print()
        print('  No requirements.txt in:')
        for name in without_reqs:
            print(f'    -  {name}/  (skipped — nothing to merge)')
    print()

    if not with_reqs:
        print('  Nothing to merge.')
        return

    # ── Load root requirements ────────────────────────────────────────────────
    root_req_path = root / ROOT_REQUIREMENTS
    root_packages = {}

    if root_req_path.exists():
        root_packages = parse_requirements(root_req_path)
        print(f'  Root {ROOT_REQUIREMENTS}: {len(root_packages)} package(s) already present.')
    else:
        print(f'  Root {ROOT_REQUIREMENTS} not found — it will be created.')
    print()

    # ── Process each app folder ───────────────────────────────────────────────
    new_packages = []       # [(original_line, source_folder)]
    conflicts = []          # [(pkg_key, existing_line, incoming_line, source_folder)]
    already_there = []      # [(pkg_key, source_folder)]

    for folder_name, req_path in with_reqs:
        app_pkgs = parse_requirements(req_path)
        print(f'  Checking {folder_name}/requirements.txt ({len(app_pkgs)} package(s))...')

        for pkg_key, incoming_line in app_pkgs.items():
            if pkg_key in root_packages:
                existing_line = root_packages[pkg_key]
                if versions_conflict(existing_line, incoming_line):
                    conflicts.append((pkg_key, existing_line, incoming_line, folder_name))
                    print(f'    [CONFLICT] {pkg_key}')
                else:
                    already_there.append((pkg_key, folder_name))
            else:
                new_packages.append((incoming_line, folder_name))
                root_packages[pkg_key] = incoming_line   # track for cross-app checks

    print()

    # ── Summary line ──────────────────────────────────────────────────────────
    print('-' * 62)
    print(f'  New packages added to root:  {len(new_packages)}')
    print(f'  Already present (no-op):     {len(already_there)}')
    print(f'  Conflicts needing review:    {len(conflicts)}')
    print('-' * 62)
    print()

    # ── Write new packages ────────────────────────────────────────────────────
    if new_packages:
        by_folder = {}
        for line, folder in new_packages:
            by_folder.setdefault(folder, []).append(line)

        with open(root_req_path, 'a', encoding='utf-8') as fh:
            for folder, lines in by_folder.items():
                fh.write(
                    f'\n# added from {folder}/ by merge_requirements.py'
                    f' ({date.today()})\n'
                )
                for line in lines:
                    fh.write(line + '\n')

        print(f'  {ROOT_REQUIREMENTS} updated with {len(new_packages)} new package(s).')
        print()
        print('  Install them now:')
        print(f'    .venv\\Scripts\\pip install -r {ROOT_REQUIREMENTS}')
        print()
    else:
        print(f'  {ROOT_REQUIREMENTS} is already up to date — nothing was written.')
        print()

    # ── Conflict details ──────────────────────────────────────────────────────
    if conflicts:
        print('=' * 62)
        print('  CONFLICTS — manual action required')
        print('=' * 62)
        print()
        print('  These packages were NOT added to root requirements.txt because')
        print('  a different version is already listed there.')
        print()

        for pkg_key, existing, incoming, folder in conflicts:
            print(f'  Package : {pkg_key}')
            print(f'    root requires : {existing}')
            print(f'    {folder} needs : {incoming}')
            print()
            print('  Resolution options:')
            print('    A) Broaden the root constraint to satisfy both apps, e.g.:')
            print(f'         {pkg_key}>=X.Y   (replace X.Y with a version both accept)')
            print()
            print(f'    B) Give {folder}/ its own virtual environment:')
            print(f'         python -m venv {folder}\\.venv')
            print(f'         {folder}\\.venv\\Scripts\\pip install -r {folder}\\requirements.txt')
            print(f'       Then run {folder} from its own server command, not the shared one.')
            print()
            print('    C) Pin to the version the root uses and test {folder} against it.')
            print()
    else:
        print('  No conflicts. All packages merged cleanly.')
        print()


if __name__ == '__main__':
    main()
