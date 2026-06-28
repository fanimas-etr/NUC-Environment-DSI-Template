from django.shortcuts import render
from .product_data import PRODUCTS


def _subsubproduct_context(url_name):
    """Look up the product and subsubproduct that owns this url_name."""
    for product in PRODUCTS:
        for sub in product['subproducts']:
            if sub['url_name'] == url_name:
                return {'product': product, 'subsubproduct': sub,
                        'active_product': product['url_name']}
    return {}


# ── Top-level pages ──────────────────────────────────────────────────────────

def index(request):
    return render(request, 'home.html', {'products': PRODUCTS, 'active_product': ''})

def how_to_apply(request):
    return render(request, 'how_to_apply.html', {'active_product': ''})


# ── Subproduct hub pages ─────────────────────────────────────────────────────

def knowledge_hub(request):
    return render(request, 'kb_hub.html', {'product': PRODUCTS[0], 'active_product': 'subproduct1'})

def database_hub(request):
    return render(request, 'db_hub.html', {'product': PRODUCTS[1], 'active_product': 'subproduct2'})

def forms_hub(request):
    return render(request, 'forms_hub.html', {'product': PRODUCTS[2], 'active_product': 'subproduct3'})


# ── SubSubProduct pages (all share one generic view + template) ───────────────

def subsubproduct_view(request):
    context = _subsubproduct_context(request.resolver_match.url_name)
    return render(request, 'subsubproduct.html', context)
