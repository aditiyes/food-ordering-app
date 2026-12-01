from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse_lazy
from django.views.generic import FormView, UpdateView

from .forms import ProfileForm, RegistrationForm, StyledAuthenticationForm
from .models import User


class RegisterView(FormView):
    template_name = "accounts/register.html"
    form_class = RegistrationForm
    success_url = reverse_lazy("accounts:profile")
    extra_context = {
        "view_title": "Create your account",
        "submit_label": "Create account",
        "view_name": "register",
    }

    def form_valid(self, form):
        user = form.save()
        login(self.request, user)
        messages.success(self.request, "Your account has been created.")
        return super().form_valid(form)


class FoodLoginView(LoginView):
    template_name = "accounts/login.html"
    form_class = StyledAuthenticationForm
    redirect_authenticated_user = True
    extra_context = {
        "view_title": "Welcome back",
        "submit_label": "Log in",
        "view_name": "login",
    }

    def form_valid(self, form):
        messages.success(self.request, "You are now signed in.")
        return super().form_valid(form)


class FoodLogoutView(LogoutView):
    def post(self, request, *args, **kwargs):
        messages.success(request, "You have been signed out.")
        return super().post(request, *args, **kwargs)


class ProfileView(LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    model = User
    form_class = ProfileForm
    template_name = "accounts/profile.html"
    success_url = reverse_lazy("accounts:profile")
    success_message = "Your profile has been updated."

    def get_object(self, queryset=None):
        return self.request.user
