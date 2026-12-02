from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def role_required(*roles):
    """Only users with one of these roles may open the view. Others get 403 Forbidden."""
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(request, *args, **kwargs):
            if request.user.role not in roles:
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return wrapper
    return decorator


def module_required(code):
    """The farmer must have selected this farming activity, e.g. 'CROPS'."""
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.has_activity(code):
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return wrapper
    return decorator