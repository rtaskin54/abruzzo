from django.urls import path

from . import views

app_name = "catalog"

urlpatterns = [
    path("urunler/", views.product_list, name="product_list"),
    path("yeni/", views.new_arrivals, name="new"),
    path("arama/", views.search, name="search"),
    path("favoriler/", views.favorites, name="favorites"),
    path("favoriler/liste/", views.favorites_list, name="favorites_list"),
    path("favori/toggle/", views.favorite_toggle, name="favorite_toggle"),
    path("favori/sync/", views.favorite_sync, name="favorite_sync"),
    path("kategori/<slug:slug>/", views.category_detail, name="category"),
    path("urun/<slug:slug>/", views.product_detail, name="product"),
]
