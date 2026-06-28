# template_tools

Convenience scripts for working with this DSI hub project.
Double-click the `.bat` file for the tool you need — each one handles its own setup checks.

| Script | Purpose |
|---|---|
| `server_start.bat` | Start the development server (first run creates the venv automatically) |
| `import_app.bat` | Import an existing Django app into the hub — wires URLs, settings, nav, and templates automatically |
| `merge_requirements.bat` | Scan app folders for requirements.txt, merge new packages into the root requirements.txt, and report version conflicts |

---

## import_app

Ten-step automated importer for bringing an existing Django app into the DSI hub:

1. Locates the app folder (pass the name as an argument or enter it when prompted)
2. Parses the app's `urls.py` — builds a path → url_name map, detects namespace
3. Analyzes the app's `base.html` — extracts nav hierarchy, app name, banner text, header buttons
4. Copies the app folder into the project root (skips if already there)
5. Renames the app's `base.html` → `_original_base.html` so hub's shell wins
6. Rewrites absolute `href="/path/"` references → `{% url 'namespace:name' %}` tags
7. Registers the app in `hub/settings.py` `INSTALLED_APPS`
8. Adds `path('app-slug/', include('app.urls'))` to `hub/urls.py`
9. Adds nav items as product entries in `hub/product_data.py`
10. Generates `IMPORT_REPORT.md` with what was done and what needs manual review

**Run it:**
```
template_tools\import_app.bat my_app_folder
```
or pass no argument to be prompted:
```
template_tools\import_app.bat
```

**After import:**
- Open `IMPORT_REPORT.md` and complete the manual steps
- Fill in `TODO` values in `hub/product_data.py`
- Run `server_start.bat` and test every page

---

## merge_requirements

Finds every non-template subfolder in the project root that contains a `requirements.txt`,
then adds any packages not already present in the root `requirements.txt` — with a comment
marking which folder they came from and the date they were added.

**Reports:**
- Which folders have a `requirements.txt` and which don't
- What was added to the root file
- Any version conflicts between an app's requirements and the root, with three resolution options per conflict

**Run it:**
```
template_tools\merge_requirements.bat
```
or directly:
```
.venv\Scripts\python template_tools\merge_requirements.py
```
