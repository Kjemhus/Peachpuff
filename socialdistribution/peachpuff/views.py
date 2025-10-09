from django.shortcuts import render
from .models import Entry

def stream(request):
    entries = Entry.objects.filter(
        visibility='PUBLIC',
        deleted=False
    ).select_related('author').prefetch_related('entrylike_set').order_by('-published')
    
    entries_with_likes = []
    for entry in entries:
        entries_with_likes.append({
            'entry': entry,
            'like_count': entry.entrylike_set.count()
        })
    
    context = {
        'entries': entries_with_likes
    }
    
    return render(request, 'stream.html', context)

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