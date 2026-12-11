from django.conf import settings
from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("sepet/odeme/", views.checkout, name="checkout"),
    path("siparis/tamam/<str:order_number>/", views.order_confirmation, name="confirmation"),
    path("hesap/siparislerim/", views.order_list, name="order_list"),
    path("hesap/siparis/<str:order_number>/", views.order_detail, name="order_detail"),
    # Basic Auth'tan muaf yol (core.middleware): tam olarak bu path'te durmalı.
    path(settings.IYZICO_CALLBACK_PATH.lstrip("/"), views.iyzico_callback, name="iyzico_callback"),
]
