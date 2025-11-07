from django.http import HttpResponse
from functools import wraps

def login_required_401(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return HttpResponse("Unauthorized", status=401)
        return view_func(request, *args, **kwargs)
    return wrapper