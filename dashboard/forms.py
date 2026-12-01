from django import forms

from orders.services import available_order_transitions


class OrderStatusForm(forms.Form):
    status = forms.ChoiceField()

    def __init__(self, *args, order, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].choices = available_order_transitions(order.status)
        self.fields["status"].widget.attrs["class"] = "form-select form-select-sm"
