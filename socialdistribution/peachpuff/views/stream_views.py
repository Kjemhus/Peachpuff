from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404

from ..models import Author, Entry, Like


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
        
        node = entry.author_id
        split_id = node.split("://")
        if len(split_id) > 1:
            host = split_id[1]
            node = host.split("/")[0]

        entries_with_likes.append(
            {
                "entry": entry,
                "node": node,
                "like_count": Like.objects.filter(object=entry.fqid).count(),
                "liked": author.has_liked_object(entry.fqid),
                "comment_count": entry.comment_set.count(),
                "content_type": content_type,
            }
        )

    context = {"entries": entries_with_likes}
    
    return render(request, "stream.html", context)
