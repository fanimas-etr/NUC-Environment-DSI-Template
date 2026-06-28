# DSI Entergy Hub — Starter Template

> **Early Development — Use With Expectations Set Accordingly**
>
> This is an early-stage starter, not a finished product. It gives you the DSI Entergy shell
> (branding, nav, home page) ready to build on. You are expected to add your own apps, views,
> and pages on top of it.

A ready-to-run Django project with Entergy branding, shared navigation, and a home page
already in place. Clone it, install dependencies, and start building — no setup wizard required.

---

## Why This Template Exists

The DSI group builds a lot of small tools and apps. Without a shared starting point, each one
ends up with its own look, its own navigation pattern, and its own stylesheet — which makes
the overall portfolio inconsistent and harder to maintain.

This template solves that in two ways:

1. **Entergy Branding Compliance** — the colors, typography, logos, and layout follow
   Entergy's official branding guidance out of the box. Every app built on this template
   presents a consistent, on-brand experience without any extra effort from the developer.

2. **DSI Style Unity** — all DSI tools share the same navigation shell and visual language,
   so users moving between tools always feel like they're in the same ecosystem.

Apps built on this template can be deployed in two ways:
- **Standalone** — as an independent app with the Entergy shell applied.
- **Integrated** — plugged into the DSI Hub, a central dashboard where users discover and
  launch tools through a card-based interface.

The tradeoff is intentional: your app adopts the DSI stylesheet instead of building its own.
That is the point.

---

## Which Branch Should I Use?

This repository has two branches. You are on `NUC-DSI_Branding_Template_No_Importer`.

| Branch | Best for |
|---|---|
| `NUC-DSI_Branding_Template_No_Importer` ← you are here | Starting a brand-new project on the DSI shell |
| `NUC-DSI_Branding_Template_Middleware_Importer` | Wrapping an existing Django app in the DSI shell |

If you have an existing Django app to bring in, switch to `NUC-DSI_Branding_Template_Middleware_Importer` instead.

---

## What You Get

- Entergy header, navigation bar, and footer — pre-wired
- A home page that auto-generates cards from `hub/product_data.py`
- `DSIWrapperMiddleware` — any app you mount will have its pages automatically wrapped
  in the DSI shell at runtime, no template changes needed
- Placeholder products and sub-products you can rename or replace
- SQLite database (swap for PostgreSQL/MySQL in `hub/settings.py` when ready)

---

## Quick Start

**Double-click **`template_tools\server_start.bat`**.**

**OR**

**1. Create and activate a virtual environment:**
```
python -m venv .venv
.venv\Scripts\activate
```

**2. Install dependencies:**
```
pip install -r requirements.txt
```

**3. Run initial migrations:**
```
python manage.py migrate
```

**4. Start the server:**
```
python manage.py runserver
```

**THEN**

Open `http://localhost:8000` — you should see the DSI hub home page.

---

## Project Structure

```
hub/                        The main Django app — branding shell lives here
  settings.py               All project settings
  urls.py                   URL routing — add your app includes here
  views.py                  Hub page views
  product_data.py           Edit this to update nav labels and home page cards
  dsi_middleware.py         Wraps mounted app responses in the DSI shell automatically
  templates/                base.html, home.html, _hub_cards.html
  css/                      DSI stylesheet (style.css)
  js/                       (empty — add your own JS here)
  img/                      Entergy logos and favicons
_examples/                  Reference snippets from existing DSI tools — copy what you need
  templates/                Example hub page layouts and in-app UI templates
  js/                       Example JS widgets (chat, autocomplete, toast, etc.)
manage.py
requirements.txt
template_tools\
  server_start.bat          Start the development server
  import_app.bat            Import an existing Django app
  merge_requirements.bat    Merge requirements from an imported app
```

## Key Terms

If you're new to Django, these terms appear throughout this guide.

| Term | What it means in plain English |
|---|---|
| **Virtual environment (`.venv`)** | An isolated folder that holds Python and all packages for this project. Keeps packages from conflicting with other projects on your machine. |
| **`INSTALLED_APPS`** | A list in `settings.py` that tells Django which app folders are active. If an app isn't listed here, Django ignores it. |
| **`urls.py`** | Maps web addresses (like `/my-tool/`) to the Python functions that handle them. The hub has a master one that links to each app's. |
| **`include()`** | Used in `urls.py` to pull in all the URL routes from another app's `urls.py`. |
| **`url_name`** | A nickname for a URL used in `product_data.py` and templates, so links still work if the URL path changes. |
| **Migrations** | Django's way of creating database tables from your model definitions. Run `makemigrations` then `migrate` whenever you add or change models. |
| **Template** | An HTML file with `{% %}` tags that Django fills with real data before sending to the browser. |

---

## Adding Your Own Content

### Option 1 — Add pages directly to the hub app

1. Add a view to `hub/views.py`
2. Add a URL to `hub/urls.py`
3. Create a template in `hub/templates/` that extends `base.html`:
   ```html
   {% extends 'base.html' %}
   {% block content %}
     <h1>My Page</h1>
   {% endblock %}
   ```
4. Add an entry to `hub/product_data.py` so it appears on the home page and nav

### Option 2 — Mount a separate Django app

1. Copy your app folder into the project root (alongside `hub/`)
2. Add it to `INSTALLED_APPS` in `hub/settings.py`
3. Add an `include()` to `hub/urls.py`
4. Run migrations if the app has models
5. Add an entry to `hub/product_data.py`

`DSIWrapperMiddleware` will automatically wrap your app's pages in the DSI shell —
no template changes required.

---

## Customising the Shell

| What to change | Where |
|---|---|
| App name in header and footer | `hub/templates/base.html` — search for `[App Name]` |
| Navigation items | `hub/product_data.py` — edit the `name` and `url_name` fields |
| Home page card descriptions | `hub/product_data.py` — edit the `description` fields |
| Logo | Replace `hub/img/EntergyLogo_MAIN_White.png` and update the `<img>` in `base.html` |
| Colors and fonts | `hub/css/style.css` |
| Database | `hub/settings.py` → `DATABASES` |
| Secret key | Set `DJANGO_SECRET_KEY` environment variable before deploying |

---

## Dependencies

```
django>=4.2
pandas>=2.0
```

Add packages to `requirements.txt` as your project grows.

---

*Internal DSI tool — questions or issues, contact the DSI team.*
