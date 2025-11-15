from django.contrib.auth import login
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.shortcuts import render, redirect

from ..models import Author


def register(request):
    if request.method == "POST":
        # check if username unique
        username = request.POST.get("username")
        password = request.POST.get("password")
        is_user = Author.objects.filter(user__username=username).exists()
        if is_user:
            return JsonResponse({"response": "invalid"}, status=400)

        # create user
        user = User.objects.create_user(
            username=username,
            password=password,
        )
        base_url = f"{request.scheme}://{request.get_host()}"
        author = Author(
            user=user,
            display_name=username,
            host=f"{base_url}/api/"
        )
        author.save(base_url=base_url)

        return JsonResponse({"response": "valid"}, status=200)

    return render(request, "register.html")


def login_view(request):
    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            try:
                author = Author.objects.get(user=user)
            except Author.DoesNotExist:  # this should really never happen
                form.add_error(None, "No author profile found for this user.")
                return render(request, "login.html", {"form": form})

            if not author.is_verified:
                form.add_error(None, "Your account is not verified. Please wait for approval.")
                return render(request, "login.html", {"form": form})
            login(request, user)
            return redirect("stream")
    else:
        form = AuthenticationForm()
    return render(request, "login.html", {"form": form})


def logout_view(request):
    return render(request, "navbar.html")
