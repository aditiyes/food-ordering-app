from django.contrib import messages
from django.db.models.deletion import ProtectedError
from django.db.models import Count, Prefetch, Q
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from accounts.decorators import admin_required

from .forms import MenuItemForm, RestaurantForm
from .models import MenuItem, Restaurant


class RestaurantListView(ListView):
    model = Restaurant
    template_name = "restaurants/list.html"
    context_object_name = "restaurants"
    paginate_by = 9

    def get_queryset(self):
        queryset = Restaurant.objects.filter(is_active=True)
        search_query = self.request.GET.get("q", "").strip()
        cuisine = self.request.GET.get("cuisine", "").strip()
        category = self.request.GET.get("category", "").strip()
        food_type = self.request.GET.get("food_type", "").strip()
        matching_items = MenuItem.objects.filter(is_available=True)

        if search_query:
            matching_items = matching_items.filter(
                Q(name__icontains=search_query)
                | Q(description__icontains=search_query)
            )
            queryset = queryset.filter(
                Q(name__icontains=search_query)
                | Q(description__icontains=search_query)
                | Q(pk__in=matching_items.values("restaurant_id"))
            )
        if category:
            matching_items = matching_items.filter(category__iexact=category)
        if food_type in {"veg", "non_veg"}:
            matching_items = matching_items.filter(
                is_vegetarian=(food_type == "veg")
            )
        if category or food_type:
            queryset = queryset.filter(
                pk__in=matching_items.values("restaurant_id")
            )
        if cuisine:
            queryset = queryset.filter(cuisine__iexact=cuisine)

        return (
            queryset.annotate(
                available_item_count=Count(
                    "menu_items",
                    filter=Q(menu_items__is_available=True),
                    distinct=True,
                )
            )
            .prefetch_related(
                Prefetch(
                    "menu_items",
                    queryset=matching_items.order_by("name"),
                    to_attr="filtered_menu_items",
                )
            )
            .distinct()
            .order_by("name")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_query"] = self.request.GET.get("q", "").strip()
        context["selected_cuisine"] = self.request.GET.get("cuisine", "").strip()
        context["selected_category"] = self.request.GET.get("category", "").strip()
        context["food_type"] = self.request.GET.get("food_type", "").strip()
        context["cuisines"] = (
            Restaurant.objects.filter(is_active=True)
            .exclude(cuisine="")
            .values_list("cuisine", flat=True)
            .distinct()
            .order_by("cuisine")
        )
        context["categories"] = (
            MenuItem.objects.filter(is_available=True)
            .exclude(category="")
            .values_list("category", flat=True)
            .distinct()
            .order_by("category")
        )
        return context


class RestaurantDetailView(DetailView):
    model = Restaurant
    template_name = "restaurants/detail.html"
    context_object_name = "restaurant"

    def get_queryset(self):
        return Restaurant.objects.filter(is_active=True)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        menu_items = self.object.menu_items.filter(is_available=True)
        search_query = self.request.GET.get("q", "").strip()
        cuisine = self.request.GET.get("cuisine", "").strip()
        category = self.request.GET.get("category", "").strip()
        food_type = self.request.GET.get("food_type", "").strip()

        if search_query:
            menu_items = menu_items.filter(
                Q(name__icontains=search_query)
                | Q(description__icontains=search_query)
            )
        if category:
            menu_items = menu_items.filter(category__iexact=category)
        if food_type in {"veg", "non_veg"}:
            menu_items = menu_items.filter(is_vegetarian=(food_type == "veg"))

        context["menu_items"] = menu_items.order_by("category", "name")
        context["search_query"] = search_query
        context["selected_cuisine"] = cuisine
        context["selected_category"] = category
        context["food_type"] = food_type
        context["categories"] = (
            self.object.menu_items.filter(is_available=True)
            .exclude(category="")
            .values_list("category", flat=True)
            .distinct()
            .order_by("category")
        )
        return context


class AdminRequiredMixin:
    cancel_url_name = None

    @method_decorator(admin_required)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.cancel_url_name:
            context["cancel_url"] = reverse_lazy(self.cancel_url_name)
        return context


class RestaurantManageListView(AdminRequiredMixin, ListView):
    model = Restaurant
    template_name = "restaurants/manage_list.html"
    context_object_name = "restaurants"
    paginate_by = 20

    def get_queryset(self):
        return Restaurant.objects.annotate(
            menu_item_count=Count("menu_items", distinct=True)
        )


class RestaurantCreateView(AdminRequiredMixin, CreateView):
    model = Restaurant
    form_class = RestaurantForm
    template_name = "restaurants/manage_form.html"
    success_url = reverse_lazy("restaurants:manage_restaurants")
    cancel_url_name = "restaurants:manage_restaurants"
    extra_context = {"title": "Add restaurant"}

    def form_valid(self, form):
        messages.success(self.request, "Restaurant created.")
        return super().form_valid(form)


class RestaurantUpdateView(AdminRequiredMixin, UpdateView):
    model = Restaurant
    form_class = RestaurantForm
    template_name = "restaurants/manage_form.html"
    success_url = reverse_lazy("restaurants:manage_restaurants")
    cancel_url_name = "restaurants:manage_restaurants"
    extra_context = {"title": "Edit restaurant"}

    def form_valid(self, form):
        messages.success(self.request, "Restaurant updated.")
        return super().form_valid(form)


class RestaurantDeleteView(AdminRequiredMixin, DeleteView):
    model = Restaurant
    template_name = "restaurants/confirm_delete.html"
    success_url = reverse_lazy("restaurants:manage_restaurants")
    cancel_url_name = "restaurants:manage_restaurants"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["item_label"] = "restaurant"
        return context

    def form_valid(self, form):
        try:
            response = super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request,
                "This restaurant has existing orders and cannot be deleted. "
                "Deactivate it instead.",
            )
            return redirect(self.success_url)
        messages.success(self.request, "Restaurant deleted.")
        return response


class MenuItemManageListView(AdminRequiredMixin, ListView):
    model = MenuItem
    template_name = "restaurants/manage_menu_list.html"
    context_object_name = "menu_items"
    paginate_by = 25

    def get_queryset(self):
        queryset = MenuItem.objects.select_related("restaurant")
        search_query = self.request.GET.get("q", "").strip()
        if search_query:
            queryset = queryset.filter(
                Q(name__icontains=search_query)
                | Q(restaurant__name__icontains=search_query)
            )
        return queryset


class MenuItemCreateView(AdminRequiredMixin, CreateView):
    model = MenuItem
    form_class = MenuItemForm
    template_name = "restaurants/manage_form.html"
    success_url = reverse_lazy("restaurants:manage_menu_items")
    cancel_url_name = "restaurants:manage_menu_items"
    extra_context = {"title": "Add menu item"}

    def form_valid(self, form):
        messages.success(self.request, "Menu item created.")
        return super().form_valid(form)


class MenuItemUpdateView(AdminRequiredMixin, UpdateView):
    model = MenuItem
    form_class = MenuItemForm
    template_name = "restaurants/manage_form.html"
    success_url = reverse_lazy("restaurants:manage_menu_items")
    cancel_url_name = "restaurants:manage_menu_items"
    extra_context = {"title": "Edit menu item"}

    def form_valid(self, form):
        messages.success(self.request, "Menu item updated.")
        return super().form_valid(form)


class MenuItemDeleteView(AdminRequiredMixin, DeleteView):
    model = MenuItem
    template_name = "restaurants/confirm_delete.html"
    success_url = reverse_lazy("restaurants:manage_menu_items")
    cancel_url_name = "restaurants:manage_menu_items"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["item_label"] = "menu item"
        return context

    def form_valid(self, form):
        messages.success(self.request, "Menu item deleted.")
        return super().form_valid(form)
