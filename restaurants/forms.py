from django import forms
from django.utils.text import slugify

from .models import MenuItem, Restaurant


class SluggedModelForm(forms.ModelForm):
    slug = forms.SlugField(required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            css_class = "form-check-input" if isinstance(
                field.widget, forms.CheckboxInput
            ) else "form-control"
            field.widget.attrs["class"] = css_class

    def clean_slug(self):
        source = self.cleaned_data.get("slug") or self.cleaned_data.get("name", "")
        base_slug = slugify(source)
        candidate = base_slug
        queryset = self._meta.model.objects.all()
        if self._meta.model is MenuItem:
            restaurant = self.cleaned_data.get("restaurant")
            if restaurant is None and self.instance.pk:
                restaurant = self.instance.restaurant
            if restaurant is not None:
                queryset = queryset.filter(restaurant=restaurant)
        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)

        suffix = 2
        while queryset.filter(slug=candidate).exists():
            candidate = f"{base_slug}-{suffix}"
            suffix += 1
        return candidate


class RestaurantForm(SluggedModelForm):
    class Meta:
        model = Restaurant
        fields = (
            "name",
            "slug",
            "cuisine",
            "description",
            "address",
            "latitude",
            "longitude",
            "phone",
            "email",
            "opening_hours",
            "is_active",
        )
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "address": forms.Textarea(attrs={"rows": 3}),
        }


class MenuItemForm(SluggedModelForm):
    class Meta:
        model = MenuItem
        fields = (
            "restaurant",
            "name",
            "slug",
            "category",
            "description",
            "price",
            "image",
            "is_vegetarian",
            "is_available",
        )
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "price": forms.NumberInput(attrs={"min": "0", "step": "0.01"}),
        }
