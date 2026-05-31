from django.db import models


class Subscriber(models.Model):
    """A newsletter sign-up captured from the footer form."""

    email = models.EmailField("E-posta", unique=True)
    is_active = models.BooleanField("Aktif", default=True)
    created_at = models.DateTimeField("Kayıt", auto_now_add=True)

    class Meta:
        verbose_name = "Bülten abonesi"
        verbose_name_plural = "Bülten aboneleri"
        ordering = ["-created_at"]

    def __str__(self):
        return self.email


class ContactMessage(models.Model):
    """A message submitted through the contact form."""

    name = models.CharField("Ad Soyad", max_length=120)
    email = models.EmailField("E-posta")
    message = models.TextField("Mesaj")
    is_read = models.BooleanField("Okundu", default=False)
    created_at = models.DateTimeField("Gönderim", auto_now_add=True)

    class Meta:
        verbose_name = "İletişim mesajı"
        verbose_name_plural = "İletişim mesajları"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} <{self.email}>"
