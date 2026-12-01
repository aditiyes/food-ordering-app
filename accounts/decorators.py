from functools import wraps

from django.contrib.auth.decorators import user_passes_test

from .models import User


def is_admin(user):
    return user.is_authenticated and user.role == User.Role.ADMIN


def admin_required(view_func=None):
    decorator = user_passes_test(
        is_admin,
        login_url="accounts:login",
    )
    if view_func is None:
        return decorator
    return decorator(view_func)
