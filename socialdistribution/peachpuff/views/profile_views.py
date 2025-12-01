from django.contrib.auth.decorators import login_required
from django.contrib.contenttypes.models import ContentType
from django.http import Http404
from django.shortcuts import render, redirect, get_object_or_404
from urllib.parse import unquote

from ..github_activity import create_github_entries
from ..models import Author, Entry, Follow, Like
from ..apis.utils import fetch_remote_author_by_fqid


def profile(request, username: str):
    """Render the profile page for the given author."""
    # Decode the username parameter (it might be a percent-encoded FQID)
    decoded_param = unquote(username)

    # Check if this is an FQID (contains ://) or a regular username
    if '://' in decoded_param:
        # This is an FQID - fetch remote author
        decoded_param = decoded_param.strip().rstrip("/")
        result = fetch_remote_author_by_fqid(decoded_param)
        print(result)

        if result['error']:
            # Raise 404 with the error message
            raise Http404(f"Unable to load profile: {result['error']}")

        author = result['author']
        print(author)
    else:
        # This is a regular username - use existing logic
        author = get_object_or_404(Author, user__username=decoded_param)

    # Poll for GitHub activity
    if author.github_url:
        create_github_entries(author, request)
    # Determine who is viewing the profile
    viewer = None
    follow_status = None
    if request.user.is_authenticated:
        viewer = Author.objects.get(user=request.user)
        # Check the follow status
        follow = Follow.objects.filter(follower=viewer, following=author).first()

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

        node = entry.author_id
        split_id = node.split("://")
        if len(split_id) > 1:
            host = split_id[1]
            node = host.split("/")[0]

        entries_with_metadata.append(
            {
                "entry": entry,
                "node": node,
                "like_count": like_count,
                "liked": liked,
                "comment_count": entry.comment_set.count(),
                "content_type": content_type,
            }
        )

    return render(
        request,
        "profile.html",
        {
            "author": author,
            "entry_type": entry_type,
            "entries": entries_with_metadata,
            "follow_status": follow_status,
        },
    )


@login_required
def edit_profile(request, username: str):
    """Render and process the profile editing form for the given author."""
    # Fetch the given author, or return 404 if not found
    author = get_object_or_404(Author, user__username=username)

    # Handle form submissions for updating the author's profile fields
    if request.method == "POST":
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

    return render(
        request,
        "edit_profile.html",
        {
            "author": author,
        },
    )

