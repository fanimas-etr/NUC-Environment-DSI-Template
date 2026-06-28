from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path
from . import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.index, name='index'),

    # ── Subproduct hub pages ──────────────────────────────────────────────────
    # Each entry here corresponds to a top-level product in product_data.py.
    # Add a new path + view when you add a new product.
    path('subproduct1/', views.knowledge_hub, name='subproduct1'),
    path('subproduct2/', views.database_hub,  name='subproduct2'),
    path('subproduct3/', views.forms_hub,     name='subproduct3'),

    # ── SubSubProduct pages ───────────────────────────────────────────────────
    # All served by the same generic view — the view looks up the template
    # from product_data.py using the URL name.
    path('subsubproduct1/',  views.subsubproduct_view, name='subsubproduct1'),
    path('subsubproduct2/',  views.subsubproduct_view, name='subsubproduct2'),
    path('subsubproduct3/',  views.subsubproduct_view, name='subsubproduct3'),
    path('subsubproduct4/',  views.subsubproduct_view, name='subsubproduct4'),
    path('subsubproduct5/',  views.subsubproduct_view, name='subsubproduct5'),
    path('subsubproduct6/',  views.subsubproduct_view, name='subsubproduct6'),
    path('subsubproduct7/',  views.subsubproduct_view, name='subsubproduct7'),
    path('subsubproduct8/',  views.subsubproduct_view, name='subsubproduct8'),
    path('subsubproduct9/',  views.subsubproduct_view, name='subsubproduct9'),
    path('subsubproduct10/', views.subsubproduct_view, name='subsubproduct10'),
    path('subsubproduct11/', views.subsubproduct_view, name='subsubproduct11'),
    path('subsubproduct12/', views.subsubproduct_view, name='subsubproduct12'),
    path('subsubproduct13/', views.subsubproduct_view, name='subsubproduct13'),
    path('subsubproduct14/', views.subsubproduct_view, name='subsubproduct14'),
    path('subsubproduct15/', views.subsubproduct_view, name='subsubproduct15'),
    path('subsubproduct16/', views.subsubproduct_view, name='subsubproduct16'),
    path('subsubproduct17/', views.subsubproduct_view, name='subsubproduct17'),

    # ── Utility ───────────────────────────────────────────────────────────────
    path('how-to-apply/', views.how_to_apply, name='how_to_apply'),
    path('login/',  auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='/'), name='logout'),

    # ── Add your app URLs below ───────────────────────────────────────────────
    # from django.urls import include
    # path('my-app/', include('my_app.urls')),
]
