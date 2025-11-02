# peachpuff/tests/helpers.py
from django.test import RequestFactory
from peachpuff.models import Author

def get_test_base_url():
    """
    Build a valid base URL for tests.
    """
    rf = RequestFactory()
    req = rf.get("/")
    return req.build_absolute_uri("/").rstrip("/")


def make_author(user):
    """
    Create an Author with a valid FQID for tests.
    """
    base_url = get_test_base_url()
    author = Author(
        user=user,
        id=user.username,
        display_name=user.username.capitalize(),
        github_url=f"https://github.com/{user.username}",
    )
    author.fqid = f"{base_url}/api/authors/{author.id}"
    author.save()
    return author