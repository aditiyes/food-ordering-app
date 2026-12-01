from django import forms


class CheckoutForm(forms.Form):
    delivery_address = forms.CharField(
        max_length=500,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 4,
                "autocomplete": "street-address",
            }
        ),
    )
