from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import Address

User = get_user_model()


class EmailAuthenticationForm(AuthenticationForm):
    """Login form whose 'username' field is an e-mail address."""

    username = forms.EmailField(
        label="E-posta",
        widget=forms.EmailInput(attrs={"autofocus": True, "autocomplete": "email"}),
    )


class RegistrationForm(forms.Form):
    first_name = forms.CharField(label="Ad", max_length=150)
    last_name = forms.CharField(label="Soyad", max_length=150)
    email = forms.EmailField(label="E-posta")
    password1 = forms.CharField(label="Şifre", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Şifre (tekrar)", widget=forms.PasswordInput)

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Bu e-posta ile zaten bir hesap var.")
        return email

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Şifreler eşleşmiyor.")
        if p1:
            try:
                validate_password(p1)
            except ValidationError as exc:
                self.add_error("password1", exc)
        return cleaned

    def save(self):
        data = self.cleaned_data
        return User.objects.create_user(
            username=data["email"],
            email=data["email"],
            password=data["password1"],
            first_name=data["first_name"],
            last_name=data["last_name"],
        )


class AddressForm(forms.ModelForm):
    class Meta:
        model = Address
        fields = [
            "title", "full_name", "phone", "line1", "line2",
            "district", "city", "postal_code", "is_default",
        ]
        widgets = {
            "title": forms.TextInput(attrs={"class": "field", "placeholder": "Ev, İş…"}),
            "full_name": forms.TextInput(attrs={"class": "field"}),
            "phone": forms.TextInput(attrs={"class": "field"}),
            "line1": forms.TextInput(attrs={"class": "field"}),
            "line2": forms.TextInput(attrs={"class": "field"}),
            "district": forms.TextInput(attrs={"class": "field"}),
            "city": forms.TextInput(attrs={"class": "field"}),
            "postal_code": forms.TextInput(attrs={"class": "field"}),
        }
