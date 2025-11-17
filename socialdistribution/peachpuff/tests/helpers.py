# peachpuff/tests/helpers.py
import base64

from django.test import RequestFactory
from peachpuff.models import Author, ForeignNode
from django.contrib.auth.models import User


def get_test_base_url():
    """
    Build a valid base URL for tests.
    """
    rf = RequestFactory()
    req = rf.get("/")
    return req.build_absolute_uri("/").rstrip("/")


def make_author(user, display_name=None, github_url=None):
    """
    Create an Author with a valid FQID for tests.
    """
    base_url = get_test_base_url()
    author = Author(
        user=user,
        display_name=(display_name if display_name is not None else user.username.capitalize()),
        github_url=(github_url if github_url is not None else f"https://github.com/{user.username}"),
    )
    author.fqid = f"{base_url}/api/authors/{user.username}"
    author.save()
    return author

def make_foreign_node(url='http://remote-node-1', username='nodeuser1', password='pw'):
    """
    Create ForeignNode with an associated User (ForeignNode.user required by your model).
    Returns the ForeignNode instance.
    """
    user = User.objects.create_user(username=username, password=password)
    node = ForeignNode.objects.create(url=url, user=user, username=username, password=password)
    return node


def basic_auth(username, password):
    """
    
    """
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    return {"HTTP_AUTHORIZATION": f"Basic {token}"}
