from django.shortcuts import render, redirect
from django.db.models import Q
from .models import Entry, Author



def stream(request):
    # TODO: auth logic for logged in user here:
    author = Author.objects.first()
    # entries & visibility logic:
    # citation/source for the .filter(Q()...) part to allow any entries matching the different visibility filters to be shown in stream:
    # https://stackoverflow.com/questions/5783588/django-filter-on-same-option-with-multiple-possibilities 
    following = author.follows.all()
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