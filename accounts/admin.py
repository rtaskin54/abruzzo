from django.contrib import admin

from .models import Address


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "full_name", "city", "is_default")
    list_filter = ("is_default", "city")
    search_fields = ("full_name", "phone", "user__email")
