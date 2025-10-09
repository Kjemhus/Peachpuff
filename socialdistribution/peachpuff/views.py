from django.shortcuts import render, redirect
from .models import Entry, Author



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
    if request.method == 'POST':
        author = Author.objects.first()
        
        Entry.objects.create(
            author=author,
            title=request.POST['title'],
            description=request.POST['description'],
            content=request.POST['content'],
            content_type=request.POST['content_type'],
            visibility=request.POST['visibility'],
            deleted=False
        )
        
        return redirect('stream')
    
    return render(request, 'create.html')

def profile(request):
    author = Author.objects.first()
    
    context = {
        'author': author
    }
    
    return render(request, 'profile.html', context)

def login_view(request):
    return render(request, 'navbar.html')

def logout_view(request):
    return render(request, 'navbar.html')

def register(request):
    return render(request, 'navbar.html')