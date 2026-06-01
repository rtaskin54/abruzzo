from django import forms

from accounts.models import Address

from .models import Order


class CheckoutForm(forms.Form):
    address = forms.ModelChoiceField(
        queryset=Address.objects.none(),
        widget=forms.RadioSelect,
        empty_label=None,
        label="Teslimat adresi",
        error_messages={"required": "Lütfen bir teslimat adresi seçin."},
    )
    payment_method = forms.ChoiceField(
        choices=Order.PaymentMethod.choices,
        widget=forms.RadioSelect,
        label="Ödeme yöntemi",
        error_messages={"required": "Lütfen bir ödeme yöntemi seçin."},
    )
    note = forms.CharField(
        required=False,
        label="Sipariş notu",
        widget=forms.Textarea(attrs={
            "class": "field", "rows": 3,
            "placeholder": "Sipariş ile ilgili notunuz (opsiyonel)",
        }),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields["address"].queryset = Address.objects.filter(user=user)
