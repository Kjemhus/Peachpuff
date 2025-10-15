from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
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
    """Render the profile page for the given author."""
    # Fetch the given author and their entries, or return 404 if not found
    author = get_object_or_404(Author, id=username)
    entries = Entry.objects.filter(author=author, visibility="PUBLIC").order_by("-published")

    return render(request, "profile.html", {
        "author": author,
        "entries": entries,
    })

# @login_required
def edit_profile(request, username):
    """Render and process the profile editing form for the given author."""
    # Fetch the given author, or return 404 if not found
    author = get_object_or_404(Author, id=username)

    # Handle form submissions for updating the author's profile fields
    if request.method == 'POST':
        author.display_name = request.POST.get("display_name")
        author.github_url = request.POST.get("github_url")
        author.profile_image = request.POST.get("profile_image")
        author.save()
        return redirect("profile", username=username)
    
    return render(request, "edit_profile.html", {
        "author": author,
    })

def login_view(request):
    return render(request, 'navbar.html')

def logout_view(request):
    return render(request, 'navbar.html')

def register(request):
    return render(request, 'navbar.html')
