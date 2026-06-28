"""
import_app.py  —  DSI Template App Importer

Imports a Django app (or entire multi-app project) into the DSI hub.

Single-app:
    template_tools\\import_app.bat my_app

Multi-app project (detects sub-apps automatically):
    template_tools\\import_app.bat NUC-DSI-PMRT-main

Ten automated steps:
  1.  Detect Django project module (reads manage.py — works for any project name)
  2.  Detect app vs. multi-app project structure
  3.  Find cross-app ForeignKey dependencies; warn on anything missing
  4.  Parse urls.py  → {path: url_name} + namespace
  5.  Analyze base.html → nav hierarchy, app name, banner, buttons
  6.  Copy app folder(s) to project root
  7.  Rename each app's base.html → _original_base.html
  8.  Rewrite absolute href="/path/" → {% url %} in all templates
  9.  Register app(s) in INSTALLED_APPS + add include() to urls.py
 10.  Add nav entries to product_data.py  +  generate IMPORT_REPORT.md
"""

import ast
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

# ── Bootstrap beautifulsoup4 ──────────────────────────────────────────────────
try:
    from bs4 import BeautifulSoup
    _BS4 = True
except ImportError:
    print('  Installing beautifulsoup4...')
    r = subprocess.run(
        [sys.executable, '-m', 'pip', 'install', '--quiet', 'beautifulsoup4'],
        capture_output=True,
    )
    if r.returncode == 0:
        from bs4 import BeautifulSoup
        _BS4 = True
    else:
        _BS4 = False
        print('  WARNING: beautifulsoup4 unavailable — HTML analysis skipped.')

# ── Project root ──────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent

# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _die(msg):
    print(f'\n  ERROR: {msg}\n')
    sys.exit(1)


def _slug(name):
    return name.lower().replace('_', '-').replace(' ', '-')


def _normalise_path(raw):
    if '<' in raw or '(' in raw or '*' in raw or '?' in raw:
        return None
    p = raw.lstrip('^').rstrip('$').strip()
    if not p.startswith('/'):
        p = '/' + p
    if not p.endswith('/'):
        p += '/'
    return p


def _safe_read(path):
    try:
        return path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return ''

# ─────────────────────────────────────────────────────────────────────────────
# STEP 1 — Detect the Django project module (reads manage.py)
# ─────────────────────────────────────────────────────────────────────────────

def find_project_module():
    """
    Read manage.py to find the project module name (e.g. 'Test1' or 'hub').
    Falls back to scanning for any directory with a settings.py.
    """
    manage = ROOT / 'manage.py'
    if manage.exists():
        m = re.search(
            r"""setdefault\s*\(\s*['"]DJANGO_SETTINGS_MODULE['"]\s*,\s*['"](\w+)\.settings['"]\s*\)""",
            _safe_read(manage),
        )
        if m:
            return m.group(1)

    # Fallback: scan for a directory that has settings.py and urls.py
    _skip = {'.venv', '__pycache__', 'template_tools', 'static', 'media'}
    for d in sorted(ROOT.iterdir()):
        if d.is_dir() and not d.name.startswith(('.', '_')) and d.name not in _skip:
            if (d / 'settings.py').exists() and (d / 'urls.py').exists():
                return d.name

    return 'hub'  # last resort


PROJECT_MODULE = find_project_module()
SETTINGS_PATH  = ROOT / PROJECT_MODULE / 'settings.py'
URLS_PATH      = ROOT / PROJECT_MODULE / 'urls.py'
PRODUCT_DATA   = ROOT / PROJECT_MODULE / 'product_data.py'

# ─────────────────────────────────────────────────────────────────────────────
# STEP 2 — App vs. multi-app project detection
# ─────────────────────────────────────────────────────────────────────────────

# Folders to never treat as importable Django apps
_INFRA_DIRS = {
    PROJECT_MODULE, 'hub', 'template_tools', '.venv', '__pycache__',
    'static', 'media', 'node_modules', 'migrations', 'tests',
    '_template', '_importer', '_setup_done', '_examples',
}
# Django built-in app names — not missing deps, just standard Django
_DJANGO_BUILTINS = {
    'django', 'auth', 'admin', 'contenttypes', 'sessions', 'messages',
    'staticfiles', 'sites', 'humanize', 'postgres',
}


def _is_django_app(folder):
    """True if folder looks like a Django app (not a project root)."""
    return (
        (folder / 'apps.py').exists()
        or (
            (folder / 'models.py').exists()
            and ((folder / 'views.py').exists() or (folder / 'urls.py').exists())
        )
    )


def _is_project_root(folder):
    """True if folder is a multi-app Django project root."""
    if (folder / 'manage.py').exists():
        return True
    sub_app_count = sum(
        1 for d in folder.iterdir()
        if d.is_dir() and _is_django_app(d) and not d.name.startswith(('_', '.'))
    )
    return sub_app_count >= 2


def find_all_apps(src_dir):
    """
    Return a list of app directories to import.
    - If src_dir is itself a single Django app: [src_dir]
    - If src_dir is a multi-app project: all app sub-directories
    """
    if _is_django_app(src_dir) and not _is_project_root(src_dir):
        return [src_dir]

    apps = []
    for child in sorted(src_dir.iterdir()):
        if (
            child.is_dir()
            and not child.name.startswith(('.', '_'))
            and child.name not in _INFRA_DIRS
            and _is_django_app(child)
        ):
            apps.append(child)
    return apps

# ─────────────────────────────────────────────────────────────────────────────
# STEP 3 — Cross-app ForeignKey dependency detection
# ─────────────────────────────────────────────────────────────────────────────

_FK_RE = re.compile(
    r"""(?:ForeignKey|ManyToManyField|OneToOneField)\s*\(\s*['"](\w+)\."""
)


def find_model_deps(app_dir):
    """
    Scan models.py files for ForeignKey('other_app.Model', ...) references.
    Returns set of other app names this app depends on.
    """
    deps = set()
    for mf in app_dir.rglob('models.py'):
        for m in _FK_RE.finditer(_safe_read(mf)):
            other = m.group(1)
            if other.lower() not in _DJANGO_BUILTINS and other != app_dir.name:
                deps.add(other)
    return deps

# ─────────────────────────────────────────────────────────────────────────────
# STEP 4 — Parse urls.py
# ─────────────────────────────────────────────────────────────────────────────

def find_urls_file(folder):
    """Return the first urls.py found in folder or one level down."""
    direct = folder / 'urls.py'
    if direct.exists():
        return direct
    for child in sorted(folder.iterdir()):
        if child.is_dir():
            c = child / 'urls.py'
            if c.exists():
                return c
    return None


def parse_urlpatterns(urls_path):
    """
    Walk AST of urls.py and return:
        path_map:      {'/path/': 'url_name'}
        app_namespace: str | None
    """
    path_map = {}
    app_namespace = None
    source = _safe_read(urls_path)
    if not source:
        return path_map, app_namespace

    ns = re.search(r"""^app_name\s*=\s*['"](\w+)['"]""", source, re.MULTILINE)
    if ns:
        app_namespace = ns.group(1)

    try:
        tree = ast.parse(source)
    except SyntaxError:
        return path_map, app_namespace

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = ''
        if isinstance(node.func, ast.Name):
            fn = node.func.id
        elif isinstance(node.func, ast.Attribute):
            fn = node.func.attr
        if fn not in ('path', 're_path', 'url'):
            continue
        if not node.args:
            continue
        first = node.args[0]
        if not isinstance(first, ast.Constant) or not isinstance(first.value, str):
            continue
        url_name = None
        for kw in node.keywords:
            if kw.arg == 'name' and isinstance(kw.value, ast.Constant):
                url_name = kw.value.value
                break
        if url_name:
            norm = _normalise_path(first.value)
            if norm:
                path_map[norm] = url_name

    return path_map, app_namespace


def parse_hub_url_names():
    """Return set of url names already in the project's urls.py."""
    names = set()
    source = _safe_read(URLS_PATH)
    if not source:
        return names
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return names
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg == 'name' and isinstance(kw.value, ast.Constant):
                    names.add(kw.value.value)
    return names

# ─────────────────────────────────────────────────────────────────────────────
# STEP 5 — Analyze base.html
# ─────────────────────────────────────────────────────────────────────────────

class AppInfo:
    __slots__ = (
        'app_name', 'nav_items', 'banner_text',
        'header_buttons', 'logo_src', 'unresolved_hrefs', 'base_html_path',
    )
    def __init__(self):
        self.app_name        = None
        self.nav_items       = []
        self.banner_text     = None
        self.header_buttons  = []
        self.logo_src        = None
        self.unresolved_hrefs = []
        self.base_html_path  = None


def find_base_html(folder):
    for p in folder.rglob('base.html'):
        return p
    return None


def _mask_django_tags(html):
    placeholders = {}
    counter = [0]
    def replace(m):
        key = f'DSITPL{counter[0]}X'
        placeholders[key] = m.group(0)
        counter[0] += 1
        return key
    masked = re.sub(r'\{[{%][^}]*?[}%]\}', replace, html, flags=re.DOTALL)
    return masked, placeholders


def _href_to_url_name(href, path_map, app_namespace):
    if not href or any(href.startswith(p) for p in ('#', 'http', 'mailto', '{')):
        return None, False
    norm = _normalise_path(href)
    if not norm:
        return None, False
    raw = path_map.get(norm)
    if not raw:
        return norm, False
    return (f'{app_namespace}:{raw}' if app_namespace else raw), True


def _li_to_nav_item(li, path_map, app_namespace, unresolved):
    a = li.find('a')
    if not a:
        return None
    text = a.get_text(strip=True)
    if not text or len(text) > 60:
        return None
    href  = a.get('href', '').strip()
    qname, resolved = _href_to_url_name(href, path_map, app_namespace)
    if not resolved and qname:
        unresolved.append(href)
    children = []
    sub_ul = li.find('ul')
    if sub_ul:
        for child_li in sub_ul.find_all('li', recursive=False):
            child = _li_to_nav_item(child_li, path_map, app_namespace, unresolved)
            if child:
                children.append(child)
    return {'name': text, 'href': href, 'url_name': qname if resolved else None, 'children': children}


def analyze_base_html(base_path, path_map, app_namespace):
    info = AppInfo()
    info.base_html_path = base_path
    if not _BS4:
        return info

    html = _safe_read(base_path)
    if not html:
        return info

    masked, _ = _mask_django_tags(html)
    soup = BeautifulSoup(masked, 'html.parser')

    # App name
    # Strip DSITPL placeholder tokens left by _mask_django_tags (e.g. {% block title %})
    _strip_placeholders = lambda s: re.sub(r'DSITPL\d+X', '', s).strip()

    title_tag = soup.find('title')
    if title_tag and title_tag.string:
        raw = re.split(r'\s*[\|\-–—]\s*', title_tag.string.strip())[0].strip()
        raw = _strip_placeholders(raw)
        if raw and len(raw) < 80:
            info.app_name = raw
    if not info.app_name:
        header = soup.find('header')
        if header:
            h = header.find(['h1', 'h2', 'span'])
            if h:
                t = _strip_placeholders(h.get_text(strip=True))
                if t and len(t) < 80:
                    info.app_name = t

    # Logo
    header = soup.find('header')
    if header:
        img = header.find('img')
        if img:
            info.logo_src = img.get('src', '')

    # Navigation
    nav_tag    = soup.find('nav')
    search_in  = nav_tag or header or soup
    unresolved = []

    top_ul = search_in.find('ul') if search_in else None
    if top_ul:
        for li in top_ul.find_all('li', recursive=False):
            item = _li_to_nav_item(li, path_map, app_namespace, unresolved)
            if item:
                info.nav_items.append(item)
    elif search_in:
        for a in search_in.find_all('a'):
            text = a.get_text(strip=True)
            if not text or len(text) > 60:
                continue
            href  = a.get('href', '').strip()
            qname, resolved = _href_to_url_name(href, path_map, app_namespace)
            if not resolved and qname:
                unresolved.append(href)
            info.nav_items.append({'name': text, 'href': href,
                                    'url_name': qname if resolved else None, 'children': []})

    info.unresolved_hrefs = [(h, str(base_path)) for h in unresolved]

    # Banner
    _BANNER = {'banner', 'alert', 'disclaimer', 'notice', 'warning', 'info-bar', 'announcement'}
    for tag in soup.find_all(True):
        cls  = set(c.lower() for c in tag.get('class', []))
        role = tag.get('role', '').lower()
        if (cls & _BANNER) or role in ('alert', 'note', 'status'):
            text = tag.get_text(' ', strip=True)
            if 15 < len(text) < 600:
                info.banner_text = text
                break

    # Header buttons
    _SKIP_BTN = {'navbar-toggler', 'nav-toggle', 'hamburger', 'nav-collapse-btn'}
    for btn in (header or soup).find_all('button'):
        if set(btn.get('class', [])) & _SKIP_BTN:
            continue
        label  = btn.get_text(strip=True)
        btn_id = btn.get('id', '')
        title  = btn.get('title', '')
        if not label and not title and not btn_id:
            continue
        script_body = ''
        if btn_id:
            for script in soup.find_all('script'):
                if script.string and btn_id in script.string:
                    script_body += script.string.strip() + '\n'
        info.header_buttons.append({'label': label, 'id': btn_id,
                                     'title': title, 'script': script_body})

    return info

# ─────────────────────────────────────────────────────────────────────────────
# STEP 6 — Copy app folder(s)
# ─────────────────────────────────────────────────────────────────────────────

def copy_app(src_dir, app_name):
    dest = ROOT / app_name
    if src_dir.resolve() == dest.resolve():
        return dest, 'already in project root'
    if dest.exists():
        return dest, f'{app_name}/ already exists — using existing copy'
    shutil.copytree(str(src_dir), str(dest))
    return dest, f'copied to {app_name}/'

# ─────────────────────────────────────────────────────────────────────────────
# STEP 7 — Rename app's base.html → _original_base.html
# ─────────────────────────────────────────────────────────────────────────────

def rename_app_base_html(app_dest):
    renamed    = []
    inheriting = []
    for base in app_dest.rglob('base.html'):
        base.rename(base.parent / '_original_base.html')
        renamed.append(str(base.relative_to(ROOT)))
    _ext_re = re.compile(r"""\{%-?\s*extends\s+['"]base\.html['"]\s*-?%\}""")
    for tmpl in app_dest.rglob('*.html'):
        if _ext_re.search(_safe_read(tmpl)):
            inheriting.append(str(tmpl.relative_to(ROOT)))
    return renamed, inheriting

# ─────────────────────────────────────────────────────────────────────────────
# STEP 8 — Rewrite absolute hrefs → {% url %} tags
# ─────────────────────────────────────────────────────────────────────────────

def rewrite_template_hrefs(app_dest, path_map, app_namespace):
    if not path_map:
        return 0, []

    rewritten  = 0
    unresolved = []
    _href_re   = re.compile(r'''(href=)(["'])([^"']+)\2''')

    for tmpl in app_dest.rglob('*.html'):
        content  = _safe_read(tmpl)
        original = content

        def _sub(m):
            nonlocal rewritten
            prefix, _q, href = m.group(1), m.group(2), m.group(3)
            if any(href.startswith(p) for p in ('{', 'http', '#', 'mailto', '//')):
                return m.group(0)
            norm = _normalise_path(href)
            if not norm:
                return m.group(0)
            raw = path_map.get(norm)
            if raw:
                q = f'{app_namespace}:{raw}' if app_namespace else raw
                rewritten += 1
                return f'{prefix}"{{% url \'{q}\' %}}"'
            unresolved.append((href, str(tmpl.relative_to(ROOT))))
            return m.group(0)

        content = _href_re.sub(_sub, content)
        if content != original:
            tmpl.write_text(content, encoding='utf-8')

    return rewritten, unresolved

# ─────────────────────────────────────────────────────────────────────────────
# STEP 9a — Register in INSTALLED_APPS
# ─────────────────────────────────────────────────────────────────────────────

def add_to_installed_apps(app_name):
    if not SETTINGS_PATH.exists():
        return False, f'{SETTINGS_PATH.relative_to(ROOT)} not found'
    content = _safe_read(SETTINGS_PATH)
    if re.search(rf"""['"]{ re.escape(app_name) }['"]""", content):
        return True, 'already in INSTALLED_APPS'
    new_line = f"    '{app_name}',  # imported by import_app.py ({date.today()})\n"
    # Try after the "Add your apps" comment
    updated = re.sub(
        r'(    # Add your apps below this line:\n)',
        lambda m: m.group(1) + new_line, content,
    )
    if updated == content:
        # Fallback: before closing ] of INSTALLED_APPS
        updated = re.sub(
            r'(INSTALLED_APPS\s*=\s*\[)(.*?)(\])',
            lambda m: m.group(1) + m.group(2) + new_line + m.group(3),
            content, count=1, flags=re.DOTALL,
        )
    if updated == content:
        return False, 'could not find INSTALLED_APPS — add manually'
    SETTINGS_PATH.write_text(updated, encoding='utf-8')
    return True, f"'{app_name}' added"


# ─────────────────────────────────────────────────────────────────────────────
# STEP 9b — Add include() to urls.py
# ─────────────────────────────────────────────────────────────────────────────

def add_url_include(app_name):
    if not URLS_PATH.exists():
        return False, f'{URLS_PATH.relative_to(ROOT)} not found'
    content  = _safe_read(URLS_PATH)
    app_slug = _slug(app_name)
    if f"include('{app_name}.urls')" in content or f'include("{app_name}.urls")' in content:
        return True, 'include() already present'
    if 'include' not in content:
        content = re.sub(
            r'from django\.urls import (path)',
            r'from django.urls import \1, include', content,
        )
    new_line = (
        f"    path('{app_slug}/', include('{app_name}.urls')),  "
        f"# imported from {app_name}/ ({date.today()})\n"
    )
    updated = re.sub(
        r'(    # ── Add your app URLs below[^\n]*\n)',
        lambda m: m.group(1) + new_line, content,
    )
    if updated == content:
        updated = re.sub(r'(\n\])', '\n' + new_line + ']', content, count=1)
    if updated == content:
        return False, 'could not find insertion point — add manually'
    URLS_PATH.write_text(updated, encoding='utf-8')
    return True, f"path('{app_slug}/', ...) added"

# ─────────────────────────────────────────────────────────────────────────────
# STEP 9c — Update product_data.py
# ─────────────────────────────────────────────────────────────────────────────

def _url_repr(url_name, fallback):
    if url_name:
        return repr(url_name)
    slug = re.sub(r'[^a-z0-9]+', '_', fallback.lower()).strip('_')
    return repr(f'TODO_{slug}')


def _build_product_entry(item, indent=4):
    sp, sp2, sp3 = ' '*indent, ' '*(indent+4), ' '*(indent+8)
    lines = [
        f'{sp}{{',
        f'{sp2}"name": {repr(item["name"])},',
        f'{sp2}"url_name": {_url_repr(item["url_name"], item["name"])},',
        f'{sp2}"description": "TODO: add a short description.",',
    ]
    if item['children']:
        lines.append(f'{sp2}"subproducts": [')
        for c in item['children']:
            lines += [f'{sp3}{{',
                      f'{sp3}    "name": {repr(c["name"])},',
                      f'{sp3}    "url_name": {_url_repr(c["url_name"], c["name"])},',
                      f'{sp3}    "summary": "TODO: one-line summary.",',
                      f'{sp3}}},']
        lines.append(f'{sp2}],')
    else:
        lines.append(f'{sp2}"subproducts": [],')
    lines.append(f'{sp}}},')
    return '\n'.join(lines)


def update_product_data(app_info, source_name):
    if not PRODUCT_DATA.exists():
        return False, 'product_data.py not found'
    if not app_info.nav_items:
        return False, 'no nav items detected — add entries manually'
    content = _safe_read(PRODUCT_DATA).rstrip()
    if not content.endswith(']'):
        return False, 'PRODUCTS list end not found — add entries manually'
    entries = '\n'.join(_build_product_entry(i) for i in app_info.nav_items)
    block   = f'\n    # ── Imported from {source_name} by import_app.py ({date.today()}) ──\n{entries}\n'
    PRODUCT_DATA.write_text(content[:-1] + block + ']\n', encoding='utf-8')
    return True, f'{len(app_info.nav_items)} section(s) added'

# ─────────────────────────────────────────────────────────────────────────────
# STEP 10 — Generate IMPORT_REPORT.md
# ─────────────────────────────────────────────────────────────────────────────

def generate_report(source_name, app_names, app_info,
                    step_results, href_unresolved, url_conflicts, dep_warnings):
    lines = [
        f'# Import Report — {source_name}',
        f'*Generated {date.today()} by import_app.py*',
        f'*Project module: `{PROJECT_MODULE}`*',
        '',
        '---', '', '## Steps completed', '',
    ]
    for step, ok, detail in step_results:
        lines.append(f'- {"✔" if ok else "✘"} **{step}** — {detail}')

    lines += ['', '---', '', '## Manual steps required', '']

    # Missing dependencies
    if dep_warnings:
        lines += [
            '### Cross-app dependencies not imported',
            'These apps are referenced by ForeignKey but were not part of this import.',
            'Add them to `INSTALLED_APPS` and re-run migrations:',
            '',
        ]
        for app, dep in dep_warnings:
            lines.append(f'- `{app}` needs `{dep}`')
        lines.append('')

    # Migrations
    needs_mig = False
    for aname in app_names:
        dest = ROOT / aname
        if dest.exists():
            for mf in dest.rglob('models.py'):
                src = _safe_read(mf)
                if 'class ' in src and 'models.Model' in src:
                    needs_mig = True
                    break
    if needs_mig:
        lines += [
            '### Database migrations required',
            'One or more imported apps have models. Run:',
            '```',
            '.venv\\Scripts\\python manage.py makemigrations',
            '.venv\\Scripts\\python manage.py migrate',
            '```', '',
        ]

    # Custom middleware
    for aname in app_names:
        dest = ROOT / aname
        if dest.exists():
            for pf in dest.rglob('*.py'):
                src = _safe_read(pf)
                if ('def process_request' in src or 'def __call__' in src) and 'Middleware' in src:
                    lines += [
                        '### Custom middleware detected',
                        f'`{aname}` contains custom middleware.',
                        f'Add it to `MIDDLEWARE` in `{PROJECT_MODULE}/settings.py`.',
                        'Order matters — see DEVELOPER_NOTES.md Path B Step 6.',
                        '',
                    ]
                    break

    # URL conflicts
    if url_conflicts:
        lines += [
            '### URL name conflicts',
            'These names exist in both the hub and the imported app.',
            'Set `app_name` in the app\'s `urls.py` to namespace them:',
            '',
        ]
        for name in sorted(url_conflicts):
            lines.append(f'- `{name}`')
        lines.append('')

    # Unresolved hrefs
    if href_unresolved:
        seen = {}
        for href, tmpl in href_unresolved:
            seen.setdefault(href, []).append(tmpl)
        lines += [
            '### Unresolved href paths',
            'Could not match to a url_name — update manually:', '',
        ]
        for href, tmpls in seen.items():
            lines.append(f'- `{href}` — in {", ".join(f"`{t}`" for t in tmpls[:2])}')
        lines.append('')

    # Buttons
    if app_info.header_buttons:
        lines += [
            '### Header buttons to wire up',
            f'Slot these into `{PROJECT_MODULE}/templates/base.html`:',
            '',
        ]
        for btn in app_info.header_buttons:
            label = btn['label'] or btn['title'] or btn['id'] or '(no label)'
            lines.append(f'- **{label}**' + (f' (`#{btn["id"]}`' if btn['id'] else ''))
            if btn['script']:
                lines.append('  - JS handler present — check `_original_base.html`')
        lines.append('')

    # Banner
    if app_info.banner_text:
        lines += [
            '### Disclaimer banner text',
            f'Update the banner in `{PROJECT_MODULE}/templates/base.html`:',
            '```',
            app_info.banner_text[:300],
            '```', '',
        ]

    # TODOs
    lines += [
        '### product_data.py TODOs',
        f'Search `{PROJECT_MODULE}/product_data.py` for `TODO` and fill in',
        'descriptions, summaries, and unresolved `url_name` values.',
        '',
    ]

    # Verify checklist
    lines += [
        '---', '', '## Verify', '',
        '1. Run `server_start.bat` and open `http://localhost:8000`',
    ]
    for aname in app_names:
        lines.append(f'2. Check `http://localhost:8000/{_slug(aname)}/` loads')
    lines += [
        '3. Confirm DSI nav shows imported sections',
        '4. Walk every nav link — check for broken URLs',
        '5. Check browser console for 404 JS/CSS errors',
        '',
        '---',
        '*Tick off each item above as you go.*',
    ]

    report_path = ROOT / 'IMPORT_REPORT.md'
    report_path.write_text('\n'.join(lines), encoding='utf-8')
    return report_path

# ─────────────────────────────────────────────────────────────────────────────
# User input
# ─────────────────────────────────────────────────────────────────────────────

def get_app_dir():
    if len(sys.argv) > 1:
        name = sys.argv[1].strip()
    else:
        print()
        print('  Enter the app folder name to import (must be in the project root),')
        print('  or a full path to a folder anywhere on your machine.')
        print()
        name = input('  App folder: ').strip().strip('"').strip("'")

    for candidate in (ROOT / name, Path(name)):
        if candidate.is_dir():
            return candidate
    _die(f'Folder not found: {ROOT / name}')

# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

def main():
    print()
    print('=' * 62)
    print('  DSI App Importer')
    print('=' * 62)
    print(f'  Project module : {PROJECT_MODULE}')
    print(f'  Settings       : {SETTINGS_PATH.relative_to(ROOT)}')
    print()

    src_dir     = get_app_dir()
    source_name = src_dir.name
    print(f'  Source : {src_dir}')
    print()

    # ── Multi-app detection ───────────────────────────────────────────────────
    all_apps = find_all_apps(src_dir)
    if not all_apps:
        _die(
            f'No Django apps found in {source_name}/\n'
            f'  Expected sub-folders containing models.py or apps.py.'
        )
    if len(all_apps) > 1:
        print(f'  Multi-app project detected — {len(all_apps)} apps:')
        for a in all_apps:
            print(f'    - {a.name}/')
    else:
        print(f'  Single app: {all_apps[0].name}/')
    print()

    # ── Cross-app FK dependencies ─────────────────────────────────────────────
    all_app_names = {a.name for a in all_apps}
    dep_warnings  = []
    for app in all_apps:
        for dep in find_model_deps(app):
            if dep not in all_app_names and dep not in _DJANGO_BUILTINS:
                dep_warnings.append((app.name, dep))
    if dep_warnings:
        print('  WARNING — cross-app dependencies not in this import:')
        for aname, dep in dep_warnings:
            print(f'    {aname}/ needs: {dep}')
        print()

    step_results   = []
    href_unresolved = []
    all_conflicts  = set()

    # ── URL + base.html analysis (project-level, done once) ──────────────────
    print('  [1/6] Parsing URLs and base.html...')

    # For multi-app, use the source root's urls.py and base.html
    urls_file     = find_urls_file(src_dir)
    path_map      = {}
    app_namespace = None
    if urls_file:
        path_map, app_namespace = parse_urlpatterns(urls_file)
        ns_note = f' (namespace: {app_namespace})' if app_namespace else ' (no namespace)'
        print(f'         {len(path_map)} URL patterns{ns_note}')
    else:
        # Try the first sub-app's urls.py
        for a in all_apps:
            urls_file = find_urls_file(a)
            if urls_file:
                path_map, app_namespace = parse_urlpatterns(urls_file)
                break

    hub_names    = parse_hub_url_names()
    all_conflicts = set(path_map.values()) & hub_names

    base_html = find_base_html(src_dir)
    app_info  = AppInfo()
    if base_html and _BS4:
        app_info = analyze_base_html(base_html, path_map, app_namespace)
        print(f'         App name : {app_info.app_name or "(not detected)"}')
        print(f'         Nav items: {len(app_info.nav_items)}  |  Buttons: {len(app_info.header_buttons)}')
        step_results.append(('Analyze base.html', True,
            f'{len(app_info.nav_items)} nav items, {len(app_info.header_buttons)} buttons'))
    else:
        reason = 'no base.html found' if not base_html else 'beautifulsoup4 unavailable'
        print(f'         base.html: {reason}')
        step_results.append(('Analyze base.html', False, reason))
    print()

    # ── Per-app: copy, rename base.html, rewrite hrefs, register ─────────────
    print(f'  [2/6] Copying {len(all_apps)} app(s)...')
    for app in all_apps:
        _dest, msg = copy_app(app, app.name)
        print(f'         {app.name}/: {msg}')
    step_results.append(('Copy app(s)', True, f'{len(all_apps)} app(s) processed'))
    print()

    print('  [3/6] Renaming base.html files...')
    total_renamed = 0
    total_inherit = 0
    for app in all_apps:
        dest = ROOT / app.name
        if dest.exists():
            renamed, inheriting = rename_app_base_html(dest)
            total_renamed += len(renamed)
            total_inherit += len(inheriting)
    msg = f'{total_renamed} renamed; {total_inherit} template(s) now inherit hub base.html'
    print(f'         {msg}')
    step_results.append(('Rename base.html', True, msg))
    print()

    print('  [4/6] Rewriting href paths...')
    total_rewritten = 0
    if path_map:
        for app in all_apps:
            dest = ROOT / app.name
            if dest.exists():
                n, unres = rewrite_template_hrefs(dest, path_map, app_namespace)
                total_rewritten += n
                href_unresolved  += unres
        print(f'         {total_rewritten} rewritten, {len(href_unresolved)} unresolved')
        step_results.append(('Rewrite hrefs', True,
            f'{total_rewritten} rewritten, {len(href_unresolved)} unresolved'))
    else:
        print('         Skipped (no URL map)')
        step_results.append(('Rewrite hrefs', False, 'skipped — no urls.py parsed'))
    print()

    print('  [5/6] Registering apps and URLs...')
    for app in all_apps:
        ok, msg = add_to_installed_apps(app.name)
        print(f'         INSTALLED_APPS  {app.name}: {msg}')
        step_results.append((f'INSTALLED_APPS {app.name}', ok, msg))
        if (src_dir / app.name / 'urls.py').exists() or (ROOT / app.name / 'urls.py').exists():
            ok, msg = add_url_include(app.name)
            print(f'         include()       {app.name}: {msg}')
            step_results.append((f'include() {app.name}', ok, msg))
    print()

    print('  [6/6] Updating product_data.py...')
    ok, msg = update_product_data(app_info, source_name)
    print(f'         {msg}')
    step_results.append(('Update product_data.py', ok, msg))
    print()

    # ── merge_requirements ────────────────────────────────────────────────────
    merge = ROOT / 'template_tools' / 'merge_requirements.py'
    if merge.exists():
        print('  Running merge_requirements...')
        subprocess.run([sys.executable, str(merge)], check=False)
        print()

    # ── Report ────────────────────────────────────────────────────────────────
    generate_report(
        source_name, list(all_app_names), app_info,
        step_results, href_unresolved, all_conflicts, dep_warnings,
    )

    print('=' * 62)
    print('  Done. Open IMPORT_REPORT.md before starting the server.')
    print('=' * 62)
    print()


if __name__ == '__main__':
    main()
