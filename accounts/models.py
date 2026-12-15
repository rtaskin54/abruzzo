from django.conf import settings
from django.db import models


class Address(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Kullanıcı",
        related_name="addresses",
        on_delete=models.CASCADE,
    )
    title = models.CharField("Adres başlığı", max_length=60, help_text="Ev, İş vb.")
    full_name = models.CharField("Ad Soyad", max_length=200)
    phone = models.CharField("Telefon", max_length=30)
    line1 = models.CharField("Adres", max_length=255)
    line2 = models.CharField("Adres (devam)", max_length=255, blank=True)
    district = models.CharField("İlçe", max_length=100)
    city = models.CharField("İl", max_length=100)
    postal_code = models.CharField("Posta kodu", max_length=20, blank=True)
    is_default = models.BooleanField("Varsayılan adres", default=False)
    created_at = models.DateTimeField("Eklenme", auto_now_add=True)

    class Meta:
        verbose_name = "Adres"
        verbose_name_plural = "Adresler"
        ordering = ["-is_default", "-created_at"]

    def __str__(self):
        return f"{self.title} · {self.full_name}"

    def save(self, *args, **kwargs):
        # First address for a user is the default automatically.
        if not self.pk and not Address.objects.filter(user=self.user).exists():
            self.is_default = True
        super().save(*args, **kwargs)
        # Only one default per user.
        if self.is_default:
            Address.objects.filter(user=self.user).exclude(pk=self.pk).update(
                is_default=False
            )

    def delete(self, *args, **kwargs):
        was_default, user = self.is_default, self.user
        result = super().delete(*args, **kwargs)
        # Varsayılan silinince en yeni adres varsayılan olur.
        if was_default:
            newest = Address.objects.filter(user=user).order_by("-created_at").first()
            if newest:
                Address.objects.filter(pk=newest.pk).update(is_default=True)
        return result
