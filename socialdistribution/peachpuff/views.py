from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib.contenttypes.models import ContentType
from django.db.utils import IntegrityError
from django.http import HttpResponse, JsonResponse, FileResponse
from .models import Author, Entry, Comment, Follow, Like
from .serializers import AuthorSerializer
from .github_activity import create_github_entries
from django.http import JsonResponse
from functools import wraps
from django.contrib.auth.models import User
from django.contrib import messages
from io import BytesIO
import base64

def login_required_401(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return HttpResponse("Unathorized", status=401)
        return view_func(request, *args, **kwargs)
    return wrapper

@login_required
def stream(request):
    author = get_object_or_404(Author, user=request.user)
    entries = Entry.get_entries(author)

    entries_with_likes = []
    for entry in entries:
        if entry.content_type.startswith("image") or entry.content_type.startswith("application"):
            content_type = "image"
        elif entry.content_type == "text/markdown":
            content_type = "markdown"
        else:
            content_type = "text"
        
        entries_with_likes.append({
            'entry': entry,
            'like_count': Like.objects.filter(object=entry.fqid).count(),
            'liked': author.has_liked_object(entry.fqid),
            'comment_count': entry.comment_set.count(),
            'content_type': content_type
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
        author = get_object_or_404(Author, user=request.user)
        request_content_type = request.POST["content-type"]
        if request_content_type == "text":
            content_type = "text/plain"
            content = request.POST['text-content']
        elif request_content_type == "markdown":
            content = request.POST['text-content']
            content_type = "text/markdown"
        elif request_content_type == "image":
            # https://docs.djangoproject.com/en/5.2/topics/http/file-uploads/ for file uploads (pictures)
            # and https://stackoverflow.com/questions/4853581/django-get-uploaded-file-type-mimetype
            # both accessed  october 18
            uploaded_file = request.FILES["image-content"]
            mime_type = uploaded_file.content_type
            content_type = mime_type
            if mime_type.endswith("jpeg") or mime_type.endswith("png"):
                content_type += ";base64"
            else:
                content_type = "application/base64"
            file_bytes = uploaded_file.read()
            content = base64.b64encode(file_bytes).decode("utf-8")

        else:
            raise ValueError("content type not valid")
        
        entry = Entry(
            author=author,
            title=request.POST['title'],
            description=request.POST['description'],
            content=content,
            content_type=content_type,
            visibility=request.POST['visibility'],
            deleted=False
        )
        entry.save(base_url=f'{request.scheme}://{request.get_host()}')
        
        return redirect('stream')
    
    
def profile(request, username: str):
    """Render the profile page for the given author."""
    # Fetch the given author, or return 404 if not found
    author = get_object_or_404(Author, user__username=username)

    # Poll for GitHub activity
    if author.github_url:
        create_github_entries(author, request)
    # Determine who is viewing the profile
    viewer = None
    follow_status = None
    if request.user.is_authenticated:
        viewer = Author.objects.get(user=request.user)
        # Check the follow status
        follow = Follow.objects.filter(
            follower=viewer, 
            following=author
        ).first()
        
        if follow:
            follow_status = follow.status
    
    entry_type = "stream"
    if viewer != None:
        if viewer == author:
            entry_type = "profile"

    entries = Entry.get_entries(viewer, author, True)
    # Calculate like counts and other metadata for each entry
    entries_with_metadata = []
    for entry in entries:
        if entry.content_type.startswith("image") or entry.content_type.startswith("application"):
            content_type = "image"
        elif entry.content_type == "text/markdown":
            content_type = "markdown"
        else:
            content_type = "text"
        
        # Check if the current user has liked this entry (if logged in)
        liked = False
        if request.user.is_authenticated:
            current_author = Author.objects.filter(user=request.user).first()
            if current_author:
                liked = current_author.has_liked_object(entry.fqid)
                
        # Count likes for this entry
        entry_content_type = ContentType.objects.get_for_model(Entry)
        like_count = Like.objects.filter(object_type=entry_content_type, object=entry.fqid).count()
        
        entries_with_metadata.append({
            'entry': entry,
            'like_count': like_count,
            'liked': liked,
            'comment_count': entry.comment_set.count(),
            'content_type': content_type
        })

    return render(request, "profile.html", {
        "author": author,
        "entry_type": entry_type,
        "entries": entries_with_metadata,
        "follow_status": follow_status,
    })
    
    
@login_required
def follow_author(request, author_serial: int):
    """Send a follow request to another author"""
    if request.method != 'POST':
        return HttpResponse(status=405)
    
    viewer = Author.objects.get(user=request.user)
    author_to_follow = get_object_or_404(Author, pk=author_serial)
    
    # Create or update the follow request
    follow, created = Follow.objects.get_or_create(
        follower=viewer,
        following=author_to_follow
    )
    
    if not created and follow.status == 'DECLINED':
        follow.status = 'REQUESTED'
        follow.save()
    
    return JsonResponse({
        'status': 'success',
        'follow_status': follow.status,  # Return the actual status
        'is_following': follow.status == 'ACCEPTED'
    })

@login_required
def unfollow_author(request, author_serial: int):
    """Unfollow an author"""
    if request.method != 'POST':
        return HttpResponse(status=405)
    
    viewer = Author.objects.get(user=request.user)
    author_to_unfollow = get_object_or_404(Author, pk=author_serial)
    
    follow = get_object_or_404(Follow, follower=viewer, following=author_to_unfollow)
    follow.status = 'DECLINED'
    follow.save()
    
    return JsonResponse({
        'status': 'success',
        'is_following': False
    })
    
    
def entry_view(request, author_serial: int, entry_serial: int):
    """View a single entry."""
    entry = get_object_or_404(Entry, pk=entry_serial, author__id=author_serial)
    
    # Check if entry is deleted
    if entry.visibility == 'DELETED':
        return HttpResponse(status=404)
    
    # Check visibility permissions
    if entry.visibility == 'FRIENDS':
        if not request.user.is_authenticated:
            return redirect('login')
        author = get_object_or_404(Author, user=request.user)
        if entry.author not in author.get_friends and entry.author != author:
            return HttpResponse(status=403)
    
    # Determine content type for rendering
    if entry.content_type.startswith("image") or entry.content_type.startswith("application"):
        content_type = "image"
    elif entry.content_type == "text/markdown":
        content_type = "markdown"
    else:
        content_type = "text"
    
    # Get current author if logged in
    liked = False
    if request.user.is_authenticated:
        author = Author.objects.filter(user=request.user).first()
        if author:
            liked = author.has_liked_object(entry.fqid)
    
    # Count likes for this entry
    entry_content_type = ContentType.objects.get_for_model(Entry)
    like_count = Like.objects.filter(object_type=entry_content_type, object=entry.fqid).count()
    
    item = {
        'entry': entry,
        'like_count': like_count,
        'liked': liked,
        'comment_count': entry.comment_set.count(),
        'content_type': content_type
    }
    
    return render(request, 'entry_view.html', {'item': item})

def entry_view_image(request, author_serial: int, entry_serial: int):
    """View a single entry."""
    entry = get_object_or_404(Entry, pk=entry_serial, author__id=author_serial)
    
    # Check if entry is deleted
    if entry.visibility == 'DELETED':
        return HttpResponse(status=404)
    
    # Check visibility permissions
    if entry.visibility == 'FRIENDS':
        if not request.user.is_authenticated:
            return redirect('login')
        author = get_object_or_404(Author, user=request.user)
        if entry.author not in author.get_friends and entry.author != author:
            return HttpResponse(status=403)
    
    if not (entry.content_type.startswith("image") or entry.content_type.startswith("application")):
        return HttpResponse(status=404)
    content_str = entry.content.strip()
    # ensure padding is good, it should be, but might as well check
    missing_padding = len(content_str) % 4
    if missing_padding:
        content_str += "=" * (4 - missing_padding)
    try:
        image_bytes = base64.b64decode(content_str)
        return FileResponse(BytesIO(image_bytes), content_type=entry.content_type)
    except Exception:
        return HttpResponse(status=500)

@login_required
def edit_profile(request, username: str):
    """Render and process the profile editing form for the given author."""
    # Fetch the given author, or return 404 if not found
    author = get_object_or_404(Author, user__username=username)

    # Handle form submissions for updating the author's profile fields
    if request.method == 'POST':
        author.display_name = request.POST.get("display_name")
        author.profile_image = request.POST.get("profile_image")

        old_github = author.github_url
        new_github = request.POST.get("github_url") or ""

        # Case 1: user linked their GitHub profile
        if not old_github and new_github:
            author.github_url = new_github
            author.link_github()

        # Case 2: user unlinked their GitHub profile
        elif old_github and not new_github:
            author.unlink_github()
            author.github_url = ""

        # Case 3: user changed their linked GitHub profile
        elif (old_github and new_github) and (old_github != new_github):
            author.unlink_github()
            author.github_url = new_github
            author.link_github()

        author.save()
        return redirect("profile", username=username)
    
    return render(request, "edit_profile.html", {
        "author": author,
    })

@login_required_401
def like_entry(request, fqid: str):
    if request.method != 'POST':
        return HttpResponse(status=405)

    entry = get_object_or_404(Entry, fqid=fqid)
    author = get_object_or_404(Author, user=request.user)
    action_like = request.POST.get('like') == 'true'
    if action_like:
        like = Like(author=author, object=entry.fqid, object_type=ContentType.objects.get_for_model(Entry))
        try:
            like.save(base_url=f'{request.scheme}://{request.get_host()}')
        except IntegrityError: # already liked
            return HttpResponse(status=409)
    else:
        Like.objects.filter(author=author, object=entry.fqid).delete()

    return JsonResponse({
        'like_count': Like.objects.filter(object=entry.fqid).count()
    }, status=200)

def get_comments_info(author, entry):
    comments = []
    for comment_obj in entry.comment_set.all().order_by('-published'):
        comments.append({
            'comment': comment_obj,
            'like_count': Like.objects.filter(object=comment_obj.fqid).count(),
            'liked': False if author is None else author.has_liked_object(comment_obj.fqid)
        })
    return comments

def entry_comments(request, fqid: str):
    if request.method != 'GET':
        return HttpResponse(status=405)
    
    entry = get_object_or_404(Entry, fqid=fqid)

    if not request.user.is_authenticated and entry.visibility != "PUBLIC":
        return HttpResponse(status=401)

    author = get_object_or_404(Author, user=request.user) if request.user.is_authenticated else None

    return render(request, 'comments.html', {
        'comments': get_comments_info(author, entry)
    })

@login_required_401
def comment_entry(request, fqid: str):
    if request.method != 'POST':
        return HttpResponse(status=405)
    entry = get_object_or_404(Entry, fqid=fqid)
    author = get_object_or_404(Author, user=request.user)

    comment = Comment(author=author, entry=entry, content_type=request.POST.get('content_type'), content=request.POST.get('content'))
    comment.save(base_url=f'{request.scheme}://{request.get_host()}')

    comments = get_comments_info(author, entry)
    return JsonResponse({
        'html': render(request, 'comments.html', { 'comments': comments }).content.decode('utf-8'),
        'comment_count': len(comments)
    }, status=200)
    

@login_required_401
def like_comment(request, fqid: str):
    if request.method != 'POST':
        return HttpResponse(status=405)

    comment = get_object_or_404(Comment, fqid=fqid)
    author = get_object_or_404(Author, user=request.user)
    action_like = request.POST.get('like') == 'true'
    if action_like:
        like = Like(author=author, object=comment.fqid, object_type=ContentType.objects.get_for_model(Comment))
        try:
            like.save(base_url=f'{request.scheme}://{request.get_host()}')
        except IntegrityError: # already liked
            return HttpResponse(status=409)
    else:
        Like.objects.filter(author=author, object=comment.fqid).delete()

    return JsonResponse({
        'like_count': Like.objects.filter(object=comment.fqid).count()
    }, status=200)

def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            try:
                author = Author.objects.get(user=user)
            except Author.DoesNotExist: # this should really never happen
                form.add_error(None, "No author profile found for this user.")
                return render(request, 'login.html', {'form': form})

            if not author.is_verified:
                form.add_error(None, "Your account is not verified. Please wait for approval.")
                return render(request, 'login.html', {'form': form})
            login(request, user)
            return redirect('stream')
    else:
        form = AuthenticationForm()
    return render(request, 'login.html', {'form': form})


def logout_view(request):
    return render(request, 'navbar.html')


def register(request):
    if request.method == 'POST':
        # check if username unique
        username = request.POST.get('username')
        password = request.POST.get('password')
        is_user = Author.objects.filter(user__username=username).exists()
        if (is_user):
            return JsonResponse({
                'response': 'invalid'
            },status=400)
        
        # create user
        user = User.objects.create_user(
                username=username,
                password=password,
            )
        author = Author(
            user=user,
            display_name=username,
            password=password,
        )
        author.save(base_url='http://127.0.0.1:8000')

        return JsonResponse({
            'response': 'valid'
        },status=200)

    return render(request, 'register.html')

def accept_request(request, request_id):
    # print(f"--- DEBUG: Inside accept_request view ---")
    # print('IS THIS AN AUTHOR OBJECT', request)
    # print(f"Logged-in user: {request.user}")
    # print(f"Request ID from URL: {request_id}")
   
    #Update the follow object
    follow_request = Follow.objects.get(id=request_id)
    follow_request.status = "ACCEPTED"
    follow_request.save() 

    author = Author.objects.get(user=request.user)

    # The following dictionary was written with completion assistance from Google, Gemini, 2025-10-18
    # inorder to help me create a new element in the hover box of followers
    # --- NEW ---
    # Get info about the follower who was just accepted
    new_follower_info = {
        'id': follow_request.follower.id,
        'name': follow_request.follower.user.username
    }
    # --- END NEW ---

    # User our getter methods we defined in models Author
    new_follower_count = author.follower_count()
    new_friend_count = author.friends_count()
    new_request_count = author.follow_requests_count()
    
    # Finally, we'll put these counts in the JsonResponse
    return JsonResponse({'status': 'success', 'follow_id_obj': request_id, 'follower_count':new_follower_count, 'new_follower': new_follower_info, 'friend_count':new_friend_count, 'request_count':new_request_count}) 

def reject_request(request, request_id):
    # print(f"--- DEBUG: Inside reject_request view ---")
    # print('IS THIS AN AUTHOR OBJECT', request)
    # print(f"Logged-in user: {request.user}")
    # print(f"Request ID from URL: {request_id}")

    #Update the follow object
    follow_request = Follow.objects.get(id=request_id)
    follow_request.status = "DECLINED"
    follow_request.save()

    author = Author.objects.get(user=request.user)
    new_request_count = author.follow_requests_count()
    # Finally, we'll put these counts in the JsonResponse
    return JsonResponse({'status': 'success', 'request_count':new_request_count}) 

def remove_follower(request, request_id):
    """Unfollow someone by changing the Follower status to DECLINED"""
    follow_request = Follow.objects.get(id=request_id)
    follow_request.status = "DECLINED"
    follow_request.save()

    author = Author.objects.get(user=request.user)
    new_follower_count = author.follower_count()
    new_friend_count = author.friends_count()
    new_following_count = author.following_count()
    return JsonResponse({'status': 'success', 'following_count': new_following_count, 'follower_count':new_follower_count, 'friend_count':new_friend_count}) 

def is_friend(request, author_id, asking_author_id):
    """
    Checks if a Author object is in the Author's mutual friends list.
    """ 
    author = get_object_or_404(Author, id=author_id)
    other_author = get_object_or_404(Author, id=asking_author_id)
    friends_list = author.get_friends

    #print(friends_list)

    is_friend_status = other_author in friends_list
    
    return JsonResponse({
        'author_id': author_id,
        'follower_id': asking_author_id,
        'is_friend': is_friend_status
    })

@login_required
def edit_entry(request, entry_id):
    """
    GET -> render edit form populated w/ entry fields
    POST -> update entry (only if request.user is entry author)
    """
    entry = get_object_or_404(Entry, id=entry_id, author__user=request.user)
    # make sure other authors can't edit an entry
    # GET:
    if request.method == "POST":
        # update other fields
        entry.title = request.POST.get("title", entry.title)
        entry.description = request.POST.get("description", entry.description)
        entry.visibility = request.POST.get("visibility", entry.visibility)
        
        content_type = request.POST.get("content-type")
        if content_type == "text":
            entry.content = request.POST.get("text-content", entry.content)
            entry.content_type = "text/plain"
        elif content_type == "markdown":
            entry.content = request.POST.get("text-content", entry.content)
            entry.content_type = "text/markdown"
        elif content_type == "image":
            uploaded_file = request.FILES.get("image-content")
            if uploaded_file:
                entry.content_type = content_type
                mime_type = uploaded_file.content_type or "application/octet-stream"
                if mime_type.startswith("image/"):
                    entry.content_type = f"{mime_type};base64"
                else:
                    entry.content_type = "application/base64"
                file_bytes = uploaded_file.read()
                entry.content = base64.b64encode(file_bytes).decode("utf-8")
            # if no file provided, leave existing image content as-is
        
        # updated_at entry attribute auto-updates on save because of auto_now=True
        entry.save()
        return redirect("profile", username=entry.author.user.username)
    
    return render(request, "edit_entry.html", {"entry": entry})


@login_required
def delete_entry(request, entry_id):
    """
    Sets deleted=True and visibility='DELETED')
    Only the entry author can delete. Accepts POST only
    """
    entry = get_object_or_404(Entry, pk=entry_id, author__user=request.user)
    if request.method != "POST":
        return redirect('stream')
    
    entry.deleted = True
    entry.visibility = "DELETED"
    entry.save()

    return redirect("profile", username=entry.author.user.username)
  
    
@login_required
def admin_panel(request):
    """Display admin management panel with list of all authors"""
    # Check if user is admin
    try:
        author = Author.objects.get(user=request.user)
        if not author.is_admin:
            return HttpResponse("Unauthorized - Admin access required", status=403)
    except Author.DoesNotExist:
        return HttpResponse("Unauthorized", status=403)
    
    # Get all authors
    authors = Author.objects.filter(is_verified=True).order_by('id')
    
    return render(request, 'admin_panel.html', {
        'authors': authors
    })


@login_required
def admin_create_author(request):
    """Create a new author"""
    # Check if user is admin
    try:
        admin_author = Author.objects.get(user=request.user)
        if not admin_author.is_admin:
            return HttpResponse("Unauthorized - Admin access required", status=403)
    except Author.DoesNotExist:
        return HttpResponse("Unauthorized", status=403)
    
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        display_name = request.POST.get('display_name')
        github_url = request.POST.get('github_url', '')
        is_admin = request.POST.get('is_admin') == 'on'
        
        # Validate required fields
        if not username or not password or not display_name:
            messages.error(request, 'Username, password, and display name are required.')
            return render(request, 'admin_create_author.html')
        
        # Check if username already exists
        if User.objects.filter(username=username).exists():
            messages.error(request, f'Username "{username}" already exists.')
            return render(request, 'admin_create_author.html')
        
        try:
            # Create User
            user = User.objects.create_user(username=username, password=password)
            user.is_staff = is_admin
            user.is_superuser = is_admin
            user.save()
            
            # Create Author
            author = Author(
                user=user,
                display_name=display_name,
                github_url=github_url,
                password=password,
                is_admin=is_admin,
                is_verified=True
            )
            author.save(base_url=f'{request.scheme}://{request.get_host()}')
            
            messages.success(request, f'Author "{username}" created successfully.')
            return redirect('admin_panel')
        except Exception as e:
            messages.error(request, f'Error creating author: {str(e)}')
            return render(request, 'admin_create_author.html')
    
    return render(request, 'admin_create_author.html')


@login_required
def admin_edit_author(request, username):
    """Edit an existing author"""
    # Check if user is admin
    try:
        admin_author = Author.objects.get(user=request.user)
        if not admin_author.is_admin:
            return HttpResponse("Unauthorized - Admin access required", status=403)
    except Author.DoesNotExist:
        return HttpResponse("Unauthorized", status=403)
    
    # Get the author to edit
    author = get_object_or_404(Author, user__username=username)
    
    if request.method == 'POST':
        author.display_name = request.POST.get('display_name', author.display_name)
        author.github_url = request.POST.get('github_url', author.github_url)
        author.profile_image = request.POST.get('profile_image', author.profile_image)
        author.is_admin = request.POST.get('is_admin') == 'on'
        author.user.is_staff = author.is_admin
        author.user.is_superuser = author.is_admin
        author.user.save()
        
        # Update password if provided
        new_password = request.POST.get('password')
        if new_password:
            author.user.set_password(new_password)
            author.user.save()
            author.password = new_password
        
        author.save()
        messages.success(request, f'Author "{author.user.username}" updated successfully.')
        return redirect('admin_panel')
    
    return render(request, 'admin_edit_author.html', {
        'author': author
    })


@login_required
def admin_delete_author(request, username):
    """Delete an author"""
    # Check if user is admin
    try:
        admin_author = Author.objects.get(user=request.user)
        if not admin_author.is_admin:
            return HttpResponse("Unauthorized - Admin access required", status=403)
    except Author.DoesNotExist:
        return HttpResponse("Unauthorized", status=403)
    
    if request.method != 'POST':
        return HttpResponse("Method not allowed", status=405)
    
    author = get_object_or_404(Author, user__username=username)
    
    # Prevent admin from deleting themselves
    if author.user.username == request.user.username:
        messages.error(request, 'You cannot delete your own account.')
        return redirect('admin_panel')
    
    author_username = author.user.username
    try:
        # Delete the associated User object (will cascade delete Author)
        author.user.delete()
        messages.success(request, f'Author "{author_username}" deleted successfully.')
    except Exception as e:
        messages.error(request, f'Error deleting author: {str(e)}')
    
    return redirect('admin_panel')


@login_required
def admin_verify_authors(request):
    try:
        admin_author = Author.objects.get(user=request.user)
        if not admin_author.is_admin:
            return HttpResponse("Unauthorized - Admin access required", status=403)
    except Author.DoesNotExist:
        return HttpResponse("Unauthorized", status=403)
 
    if request.method == 'POST':
        request_type = request.POST.get('type')
        username = request.POST.get('username')
        if not username or not request_type:
            return JsonResponse({'response': 'error'}, status=400);

        author = get_object_or_404(Author, user__username=username);
        if request_type == "reject":
            author.delete()
            return JsonResponse({'response': 'valid'}, status=200);
        elif request_type == "accept":
            author.is_verified = True
            author.save()
            return JsonResponse({'response': 'valid'}, status=200);
   
    authors = Author.objects.filter(is_verified=False).order_by('id')

    return render(request, 'admin_verify_authors.html', {
        'authors': authors
    })


