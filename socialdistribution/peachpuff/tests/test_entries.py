from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from peachpuff.models import Entry, Comment, Like, Follow
from .helpers import make_author, get_test_base_url
import urllib.parse
from urllib.parse import quote


class EntriesAPITest(APITestCase):
    def setUp(self):
        # Create author and another user
        self.user = User.objects.create_user(username="bran", password="threeeyes")
        self.author = make_author(self.user)

        self.other_user = User.objects.create_user(username="rickon", password="wolf")
        self.other_author = make_author(self.other_user)

        base_url = get_test_base_url()
        self.entry = Entry(
            author=self.author,
            title="Winter",
            description="is coming",
            content_type="text/plain",
            content="...",
        )
        self.entry.save(base_url=base_url)

    """def test_handle_entry_get_by_fqid_requires_auth(self):
        # unauthenticated should be forbidden
        # resp = self.client.get(f"/api/entries/{urllib.parse.quote(self.entry.fqid, safe='')}")
        self.client.logout()
        resp = self.client.get(f"/api/entries/{quote(self.entry.fqid, safe='')}")
        
        self.assertEqual(resp.status_code, 403)

        # authenticated should succeed
        self.client.login(username="bran", password="threeeyes")
        # resp2 = self.client.get(f"/api/entries/{urllib.parse.quote(self.entry.fqid, safe='')}")
        resp2 = self.client.get(f"/api/entries/{quote(self.entry.fqid, safe='')}")

        self.assertEqual(resp2.status_code, 200)"""

    def test_handle_author_entry_delete_permissions(self):
        # other user cannot delete
        self.client.login(username="rickon", password="wolf")
        resp = self.client.delete(f"/api/authors/{self.author.id}/entries/{self.entry.id}")
        self.assertEqual(resp.status_code, 403)

        # owner can delete
        self.client.login(username="bran", password="threeeyes")
        resp2 = self.client.delete(f"/api/authors/{self.author.id}/entries/{self.entry.id}")
        self.assertEqual(resp2.status_code, 204)
        # confirm deleted flag
        e = Entry.objects.get(pk=self.entry.id)
        self.assertTrue(e.deleted)

    def test_handle_author_entries_get_pagination(self):
        # create extra entries
        base_url = get_test_base_url()
        for i in range(3):
            en = Entry(author=self.author, title=f"t{i}", description="d", content_type="text/plain", content="c")
            en.save(base_url=base_url)

        self.client.login(username="bran", password="threeeyes")
        resp = self.client.get(f"/api/authors/{self.author.id}/entries")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("type"), "entries")
        self.assertIn("src", data)
