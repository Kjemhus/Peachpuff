from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from rest_framework import viewsets
from .models import Author, Entry
from .serializers import AuthorSerializer

class AuthorViewSet(viewsets.ModelViewSet):
    queryset = Author.objects.all()
    serializer_class = AuthorSerializer


def stream(request):
    # TODO: auth logic for logged in user here:
    author = Author.objects.first()
    # entries & visibility logic:
    # citation/source for the .filter(Q()...) part to allow any entries matching the different visibility filters to be shown in stream:
    # https://stackoverflow.com/questions/5783588/django-filter-on-same-option-with-multiple-possibilities 
    following = author.following.all()
    author_friends = author.friends  # mutual friends: if user follows another user who follows them back, this is a friend-relationship
    
    entries = Entry.objects.filter(
        Q(visibility='PUBLIC') |
        Q(visibility='FRIENDS', author__in=author_friends, deleted=False) |
        Q(visibility='UNLISTED', author__in=following, deleted=False), 
    ).select_related('author').prefetch_related('entrylike_set').order_by('-updated_at') # order by attribute "updated_at" to see most recent edited version!
    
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

@login_required
def create(request):
    if request.method == 'GET':
        return render(request, 'create.html')
    if request.method == 'POST':
        author = Author.objects.get(user=request.user)
        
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
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('stream')
    else:
        form = AuthenticationForm()
    return render(request, 'login.html', {'form': form})


def logout_view(request):
    return render(request, 'navbar.html')


def register(request):
    return render(request, 'navbar.html')
