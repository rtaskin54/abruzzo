from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("sepet/odeme/", views.checkout, name="checkout"),
    path("siparis/tamam/<str:order_number>/", views.order_confirmation, name="confirmation"),
    path("hesap/siparislerim/", views.order_list, name="order_list"),
    path("hesap/siparis/<str:order_number>/", views.order_detail, name="order_detail"),
]
