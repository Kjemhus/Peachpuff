import base64
from io import BytesIO

from django.contrib.auth.decorators import login_required
from django.contrib.contenttypes.models import ContentType
from django.db.utils import IntegrityError
from django.http import HttpResponse, JsonResponse, FileResponse
from django.shortcuts import render, redirect, get_object_or_404
from rest_framework.request import Request

from ..apis.utils import send_entry_to_remote_followers
from ..models import Author, Entry, Comment, Like
from ..serializers import EntrySerializer
from .utils import login_required_401


@login_required
def create(request):
    if request.method == "GET":
        return render(request, "create.html")
    if request.method == "POST":
        author = get_object_or_404(Author, user=request.user)
        request_content_type = request.POST["content-type"]
        if request_content_type == "text":
            content_type = "text/plain"
            content = request.POST["text-content"]
        elif request_content_type == "markdown":
            content = request.POST["text-content"]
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
            title=request.POST["title"],
            description=request.POST["description"],
            content=content,
            content_type=content_type,
            visibility=request.POST["visibility"],
            deleted=False,
        )
        entry.save(base_url=f"{request.scheme}://{request.get_host()}")

        # Send entry to inbox of all remote followers
        drf_request = Request(request) # Convert Django request to DRF request so serializer pagination works
        payload = EntrySerializer(entry, context={"request": drf_request}).data
        send_entry_to_remote_followers(author, entry, payload)

        return redirect("stream")


def entry_view(request, author_serial: int, entry_serial: int):
    """View a single entry."""
    entry = get_object_or_404(Entry, pk=entry_serial, author__id=author_serial)

    # Check if entry is deleted
    if entry.visibility == "DELETED":
        return HttpResponse(status=404)

    # Check visibility permissions
    if entry.visibility == "FRIENDS":
        if not request.user.is_authenticated:
            return redirect("login")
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
        "entry": entry,
        "like_count": like_count,
        "liked": liked,
        "comment_count": entry.comment_set.count(),
        "content_type": content_type,
    }

    return render(request, "entry_view.html", {"item": item})


def entry_view_image(request, author_serial: int, entry_serial: int):
    """View a single entry."""
    entry = get_object_or_404(Entry, pk=entry_serial, author__id=author_serial)

    # Check if entry is deleted
    if entry.visibility == "DELETED":
        return HttpResponse(status=404)

    # Check visibility permissions
    if entry.visibility == "FRIENDS":
        if not request.user.is_authenticated:
            return redirect("login")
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

        # Send updated entry to inbox of all remote followers
        drf_request = Request(request) # Convert Django request to DRF request so serializer pagination works
        payload = EntrySerializer(entry, context={"request": drf_request}).data
        send_entry_to_remote_followers(entry.author, entry, payload, is_update=True)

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
        return redirect("stream")

    entry.deleted = True
    entry.visibility = "DELETED"
    entry.save()
    
    # Send deleted entry update to inbox of all remote followers
    drf_request = Request(request) # Convert Django request to DRF request so serializer pagination works
    payload = EntrySerializer(entry, context={"request": drf_request}).data
    send_entry_to_remote_followers(entry.author, entry, payload, is_update=True)

    return redirect("profile", username=entry.author.user.username)


@login_required_401
def like_entry(request, fqid: str):
    if request.method != "POST":
        return HttpResponse(status=405)

    entry = get_object_or_404(Entry, fqid=fqid)
    author = get_object_or_404(Author, user=request.user)
    action_like = request.POST.get("like") == "true"
    if action_like:
        like = Like(
            author=author, object=entry.fqid, object_type=ContentType.objects.get_for_model(Entry)
        )
        try:
            like.save(base_url=f"{request.scheme}://{request.get_host()}")
        except IntegrityError:  # already liked
            return HttpResponse(status=409)
    else:
        Like.objects.filter(author=author, object=entry.fqid).delete()

    return JsonResponse({"like_count": Like.objects.filter(object=entry.fqid).count()}, status=200)


def get_comments_info(author, entry):
    comments = []
    for comment_obj in entry.comment_set.all().order_by("-published"):
        comments.append(
            {
                "comment": comment_obj,
                "like_count": Like.objects.filter(object=comment_obj.fqid).count(),
                "liked": False if author is None else author.has_liked_object(comment_obj.fqid),
            }
        )
    return comments


def entry_comments(request, fqid: str):
    if request.method != "GET":
        return HttpResponse(status=405)

    entry = get_object_or_404(Entry, fqid=fqid)

    if not request.user.is_authenticated and entry.visibility != "PUBLIC":
        return HttpResponse(status=401)

    author = get_object_or_404(Author, user=request.user) if request.user.is_authenticated else None

    return render(request, "comments.html", {"comments": get_comments_info(author, entry)})


@login_required_401
def comment_entry(request, fqid: str):
    if request.method != "POST":
        return HttpResponse(status=405)
    entry = get_object_or_404(Entry, fqid=fqid)
    author = get_object_or_404(Author, user=request.user)

    comment = Comment(
        author=author,
        entry=entry,
        content_type=request.POST.get("content_type"),
        content=request.POST.get("content"),
    )
    comment.save(base_url=f"{request.scheme}://{request.get_host()}")

    comments = get_comments_info(author, entry)
    return JsonResponse(
        {
            "html": render(request, "comments.html", {"comments": comments}).content.decode(
                "utf-8"
            ),
            "comment_count": len(comments),
        },
        status=200,
    )


@login_required_401
def like_comment(request, fqid: str):
    if request.method != "POST":
        return HttpResponse(status=405)

    comment = get_object_or_404(Comment, fqid=fqid)
    author = get_object_or_404(Author, user=request.user)
    action_like = request.POST.get("like") == "true"
    if action_like:
        like = Like(
            author=author,
            object=comment.fqid,
            object_type=ContentType.objects.get_for_model(Comment),
        )
        try:
            like.save(base_url=f"{request.scheme}://{request.get_host()}")
        except IntegrityError:  # already liked
            return HttpResponse(status=409)
    else:
        Like.objects.filter(author=author, object=comment.fqid).delete()

    return JsonResponse(
        {"like_count": Like.objects.filter(object=comment.fqid).count()}, status=200
    )
