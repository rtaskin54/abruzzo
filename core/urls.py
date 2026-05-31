from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("hakkimizda/", views.about, name="about"),
    path("iletisim/", views.contact, name="contact"),
    path("bulten/", views.newsletter, name="newsletter"),
    path("iade-degisim/", views.returns, name="returns"),
    path("kargo-teslimat/", views.shipping, name="shipping"),
    path("sss/", views.faq, name="faq"),
]
