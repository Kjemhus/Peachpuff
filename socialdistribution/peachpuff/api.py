from rest_framework.decorators import api_view
from rest_framework.request import Request

# Inbox
@api_view(["POST"])
def inbox(request: Request, author_serial: int):
    raise NotImplementedError()

# Comments
@api_view(["GET"])
def comments_serial(request: Request, author_serial: int, entry_serial: int):
    raise NotImplementedError()

@api_view(["GET"])
def comments_fqid(request: Request, entry_fqid: str):
    raise NotImplementedError()

@api_view(["GET"])
def comment(request: Request, author_serial: int, entry_serial: int, comment_fqid: str):
    raise NotImplementedError()

@api_view(["GET", "POST"])
def commented_author_serial(request: Request, author_serial: int):
    raise NotImplementedError()

@api_view(["GET"])
def commented_author_fqid(request: Request, author_fqid: str):
    raise NotImplementedError()

@api_view(["GET"])
def commented_serial(request: Request, author_serial: int, comment_serial: int):
    raise NotImplementedError()

@api_view(["GET"])
def commented_fqid(request: Request, comment_fqid: str):
    raise NotImplementedError()

@api_view(["GET"])
def likes_entry_serial(request: Request, author_serial: int, entry_serial: int):
    raise NotImplementedError()

@api_view(["GET"])
def likes_entry_fqid(request: Request, entry_fqid: str):
    raise NotImplementedError()

@api_view(["GET"])
def likes_comment(request: Request, author_serial: int, entry_serial: int, comment_fqid: str):
    raise NotImplementedError()

@api_view(["GET"])
def liked_author_serial(request: Request, author_serial: int):
    raise NotImplementedError()

@api_view(["GET"])
def liked_author_fqid(reuqest: Request, author_fqid: str):
    raise NotImplementedError()

@api_view(["GET"])
def like_serial(request: Request, author_serial: int, like_serial: int):
    raise NotImplementedError()

@api_view(["GET"])
def like_fqid(request: Request, like_fqid: str):
    raise NotImplementedError()