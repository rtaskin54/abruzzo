from django.urls import path

from . import views

app_name = "cart"

urlpatterns = [
    path("", views.cart_detail, name="detail"),
    path("ekle/", views.cart_add, name="add"),
    path("guncelle/", views.cart_update, name="update"),
    path("sil/", views.cart_remove, name="remove"),
]
