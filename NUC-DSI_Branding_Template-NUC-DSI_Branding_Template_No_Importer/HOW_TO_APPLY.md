# How to Build on the DSI Entergy Starter Template

This guide walks a brand new user through everything needed to get a project running on the
`NUC-DSI_Branding_Template_No_Importer` branch — from initial setup through adding your own
pages and apps. No prior experience with this template is required.

---

## What Is This?

`NUC-DSI_Branding_Template_No_Importer` is a ready-to-run Django project with Entergy branding
already in place. You get the header, navigation bar, footer, home page, and shared styling out
of the box. Your job is to add your own pages and tools on top of it.

It is the right starting point when you are **building something new from scratch**. If you
have an existing Django app you want to bring in, switch to the
`NUC-DSI_Branding_Template_Middleware_Importer` branch instead — it has an automated importer
for that.

---

## Before You Start

Make sure you have:

- **Python 3.10 or newer** — open a terminal and run `python --version` to check.
  If it's missing, download it from python.org and re-run the check.
- **Git** (to clone this repo) or just download the ZIP from GitHub.
- A terminal / command prompt. All commands below use Windows syntax.

---

## Step 1 — Get the Project Running

**1. Clone or download this branch:**
```
git clone -b NUC-DSI_Branding_Template_No_Importer https://github.com/EntergyCloud/NUC-DSI_Branding_Template.git my_project
cd my_project
```

**2. Create a virtual environment:**
```
python -m venv .venv
```
This creates a `.venv/` folder — an isolated Python installation just for this project.

**3. Activate the virtual environment:**
```
.venv\Scripts\activate
```
Your terminal prompt should now show `(.venv)` at the start. You must do this in every new
terminal session before running any Python or Django commands.

**4. Install dependencies:**
```
pip install -r requirements.txt
```

**5. Run initial database setup:**
```
python manage.py migrate
```
This creates the SQLite database file. You won't see anything visual — it just runs quietly.

**6. Start the server:**
```
python manage.py runserver
```
Or double-click **`server_start.bat`**.

Open `http://localhost:8000` — you should see the DSI hub home page with placeholder cards.

---

## Step 2 — Rename the Placeholders

The home page cards and navigation are driven entirely by **`hub/product_data.py`**. Open it
and you'll see placeholder entries like `Subproduct1`, `SubSubProduct1`, etc.

Replace these with your real tool names. Here is the structure:

```python
PRODUCTS = [
    {
        'name': 'My Tool',                           # Label in nav and on home page card
        'url_name': 'my_tool_hub',                   # Internal nickname for the hub page URL
        'description': 'What this tool does.',       # Text shown on the home page card
        'subproducts': [
            {
                'name': 'Main Page',                 # Label on the tool's hub card
                'url_name': 'my_tool:main_view',     # URL nickname for the actual page
                'summary': 'What this page does.',   # Text shown on the tool's hub card
            },
        ],
    },
]
```

**Every field you change here updates automatically** — the home page cards, the nav bar,
and the hub pages all pull from this single file.

---

## Step 3 — Add Your Own Pages

You have two options depending on how complex your content is.

### Option A — Add a page directly to the hub app

Best for: simple pages, one-off reports, embedded data tables.

**1. Add a view function to `hub/views.py`:**
```python
def fuel_summary(request):
    data = [
        {'region': 'North', 'cost': 14200},
        {'region': 'South', 'cost': 11800},
    ]
    return render(request, 'fuel_summary.html', {'data': data})
```

**2. Create the template at `hub/templates/fuel_summary.html`:**
```html
{% extends 'base.html' %}

{% block content %}
<h1>Fuel Cost Summary</h1>
<table>
  <tr><th>Region</th><th>Cost</th></tr>
  {% for row in data %}
  <tr><td>{{ row.region }}</td><td>${{ row.cost }}</td></tr>
  {% endfor %}
</table>
{% endblock %}
```

**3. Register the URL in `hub/urls.py`:**
```python
from . import views

urlpatterns = [
    ...
    path('fuel-summary/', views.fuel_summary, name='fuel_summary'),
]
```

**4. Add it to `product_data.py`:**
```python
{
    'name': 'Fuel Reports',
    'url_name': 'fuel_reports_hub',
    'description': 'Regional fuel cost reporting.',
    'subproducts': [
        {
            'name': 'Fuel Cost Summary',
            'url_name': 'fuel_summary',
            'summary': 'Breakdown of fuel costs by region.',
        },
    ],
},
```

Restart the server. The card should appear on the home page and the page should load at
`http://localhost:8000/fuel-summary/`.

---

### Option B — Mount a separate Django app

Best for: existing apps with their own models, views, and URL structure.

**1. Copy your app folder into the project root** (alongside `hub/`):
```
my_project/
  hub/
  outage_tracker/    ← your app goes here
  manage.py
```

**2. Register it in `hub/settings.py`:**
```python
INSTALLED_APPS = [
    ...
    'outage_tracker',    # add this line
]
```
`INSTALLED_APPS` is just a Python list — add your app's folder name as a string.

**3. Wire its URLs into `hub/urls.py`:**
```python
from django.urls import path, include

urlpatterns = [
    ...
    path('outage-tracker/', include('outage_tracker.urls')),
]
```
`include()` tells Django "pull in all the URL routes defined in `outage_tracker/urls.py`
and mount them under `/outage-tracker/`."

**4. Run migrations if your app has database models:**
```
python manage.py makemigrations outage_tracker
python manage.py migrate
```
Skip this step if your app doesn't define any models.

**5. Add it to `product_data.py`:**
```python
{
    'name': 'Outage Tracker',
    'url_name': 'outage_tracker_hub',
    'description': 'View and filter historical outage records.',
    'subproducts': [
        {
            'name': 'Outage Records',
            'url_name': 'outage_tracker:index',
            'summary': 'Full table of recorded outages with location and duration.',
        },
    ],
},
```

`DSIWrapperMiddleware` will automatically wrap your app's pages in the DSI shell — you do
not need to change any of your app's templates.

---

## Step 4 — Customise the Shell

| What to change | Where |
|---|---|
| App name in header / browser tab | `hub/templates/base.html` — search for `[App Name]` |
| Navigation items and order | `hub/product_data.py` — reorder or rename `PRODUCTS` entries |
| Home page card text | `hub/product_data.py` — edit `description` fields |
| Logo image | Replace `hub/img/EntergyLogo_MAIN_White.png` and update the `<img>` tag in `base.html` |
| Colors and fonts | `hub/css/style.css` |
| Database (when ready for production) | `hub/settings.py` → `DATABASES` section |
| Secret key (before deploying) | Set the `DJANGO_SECRET_KEY` environment variable |

---

## End-to-End Example

Here is a complete example: adding a one-page **Rate Calculator** tool to the hub.

**`hub/views.py`** — add at the bottom:
```python
def rate_calculator(request):
    result = None
    if request.method == 'POST':
        kwh = float(request.POST.get('kwh', 0))
        rate = 0.12
        result = round(kwh * rate, 2)
    return render(request, 'rate_calculator.html', {'result': result})
```

**`hub/templates/rate_calculator.html`** — create this file:
```html
{% extends 'base.html' %}

{% block content %}
<h1>Rate Calculator</h1>
<form method="post">
  {% csrf_token %}
  <label>kWh used: <input type="number" name="kwh" step="0.01"></label>
  <button type="submit">Calculate</button>
</form>

{% if result is not None %}
<p>Estimated cost: <strong>${{ result }}</strong></p>
{% endif %}
{% endblock %}
```

**`hub/urls.py`** — add one line:
```python
path('rate-calculator/', views.rate_calculator, name='rate_calculator'),
```

**`hub/product_data.py`** — add one product:
```python
{
    'name': 'Rate Tools',
    'url_name': 'rate_tools_hub',
    'description': 'Calculators and estimators for customer rate analysis.',
    'subproducts': [
        {
            'name': 'Rate Calculator',
            'url_name': 'rate_calculator',
            'summary': 'Estimate cost from kWh usage at the standard rate.',
        },
    ],
},
```

Restart the server. Visit `http://localhost:8000` — the Rate Tools card appears. Click
through to the Rate Calculator, enter a number, and submit. The result appears on the same
page, wrapped in the full DSI shell.

---

## Checklist Before Calling It Done

- [ ] Server starts without errors
- [ ] New page(s) appear in the navigation bar
- [ ] Home page cards show the correct names and descriptions
- [ ] Every page loads and displays correctly
- [ ] Login and logout still work
- [ ] If you added models: `makemigrations` and `migrate` have been run
- [ ] No placeholder text remains in `product_data.py`
- [ ] Secret key is set via environment variable if deploying anywhere

---

## Common Issues

**"Page not found" (404)**
Check `hub/urls.py` — the `path()` for your new page must be present. Also confirm the
function name in `views.py` matches what `urls.py` is importing.

**Page loads but has no DSI styling (no header/nav)**
If you added a page to the hub app directly, your template must start with
`{% extends 'base.html' %}`. For a mounted separate app, confirm `DSIWrapperMiddleware`
is listed in `MIDDLEWARE` in `hub/settings.py`.

**"No module named X" on startup**
A package your code imports isn't installed. Run:
```
.venv\Scripts\pip install <package_name>
```
Then add it to `requirements.txt` so the next person who clones the project gets it too.

**Database errors / "table does not exist"**
You added models but haven't run migrations yet. Run:
```
python manage.py makemigrations
python manage.py migrate
```

**`{% url 'view_name' %}` raises NoReverseMatch**
The `url_name` in your template doesn't match what's defined in `urls.py`. For a mounted
app with `app_name = 'my_app'` in its `urls.py`, use the namespaced form: `my_app:view_name`.

---

*Questions or issues? Contact the DSI team.*
