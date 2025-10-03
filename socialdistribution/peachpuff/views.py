from django.shortcuts import render

def stream(request):
    return render(request, 'navbar.html')

def create(request):
    return render(request, 'navbar.html')

def profile(request):
    return render(request, 'navbar.html')

def login_view(request):
    return render(request, 'navbar.html')

def logout_view(request):
    return render(request, 'navbar.html')

def register(request):
    return render(request, 'navbar.html')