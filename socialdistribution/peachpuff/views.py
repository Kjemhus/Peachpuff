from django.shortcuts import render, redirect, get_object_or_404
from rest_framework import viewsets
from .models import Author, Entry
from .serializers import AuthorSerializer

class AuthorViewSet(viewsets.ModelViewSet):
    queryset = Author.objects.all()
    serializer_class = AuthorSerializer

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

def profile(request, username):
    """Render the given author's profile page."""
    # Fetch author with the given username, or return 404 if not found
    author = get_object_or_404(Author, id=username)

    # Get all entries from this author, sorting by most recent
    entries = Entry.objects.filter(author=author, visibility="PUBLIC").order_by("-published")

    return render(request, "profile.html", {
        "author": author,
        "entries": entries,
    })

# def entry(request, entryID):
#     """Render the given entry page."""
#     # Fetch question with the given entryID, or return 404 if not found
#     # entry = get_object_or_404(Entry, id=entryID)

#     return render(request, "entry.html", {
#         "entry": entry,
#         # "comments": comments, TODO: do I send this here or access through entry object in entry.html?
#     })

def login_view(request):
    return render(request, 'navbar.html')

def logout_view(request):
    return render(request, 'navbar.html')

def register(request):
    return render(request, 'navbar.html')