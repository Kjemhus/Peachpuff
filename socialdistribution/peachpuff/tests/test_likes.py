from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from peachpuff.models import Entry, Comment, Like, Follow
from .helpers import make_author, get_test_base_url
from django.contrib.contenttypes.models import ContentType

class LikesAPITest(APITestCase):
    def setUp(self):
        # Create author, entry and comment
        self.user = User.objects.create_user(username="samwell", password="readmorebooks")
        self.author = make_author(self.user)

        base_url = get_test_base_url()
        self.entry = Entry(
            author=self.author,
            title="Entry for likes",
            description="desc",
            content_type="text/plain",
            content="content",
        )
        self.entry.save(base_url=base_url)

        self.comment = Comment(author=self.author, entry=self.entry, content_type="text/plain", content="c")
        self.comment.save(base_url=base_url)

        # create likes
        ct_entry = ContentType.objects.get_for_model(Entry)
        ct_comment = ContentType.objects.get_for_model(Comment)

        self.like_entry = Like(author=self.author, object=self.entry.fqid, object_type=ct_entry)
        self.like_entry.save(base_url=base_url)

        self.like_comment = Like(author=self.author, object=self.comment.fqid, object_type=ct_comment)
        self.like_comment.save(base_url=base_url)

    def test_likes_entry_fqid_and_serial(self):
        self.client.login(username="samwell", password="readmorebooks")

        # by fqid
        resp = self.client.get(f"/api/entries/{self.entry.fqid}/likes")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("type"), "likes")
        self.assertTrue(any(l.get("object") == self.entry.fqid for l in data.get("src", [])))

        # by serial (author + entry id)
        resp2 = self.client.get(f"/api/authors/{self.author.id}/entries/{self.entry.id}/likes")
        self.assertEqual(resp2.status_code, 200)
        data2 = resp2.json()
        self.assertEqual(data2.get("type"), "likes")

    def test_likes_comment(self):
        self.client.login(username="samwell", password="readmorebooks")
        resp = self.client.get(f"/api/authors/{self.author.id}/entries/{self.entry.id}/comments/{self.comment.fqid}/likes")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("type"), "likes")

    def test_liked_author_serial_and_fqid_and_like_endpoints(self):
        self.client.login(username="samwell", password="readmorebooks")

        # liked by author serial
        resp = self.client.get(f"/api/authors/{self.author.id}/liked")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("type"), "likes")

        # liked by author fqid
        resp2 = self.client.get(f"/api/authors/{self.author.fqid}/liked")
        self.assertEqual(resp2.status_code, 200)
        data2 = resp2.json()
        self.assertEqual(data2.get("type"), "likes")

        # like by serial
        resp3 = self.client.get(f"/api/authors/{self.author.id}/liked/{self.like_entry.id}")
        self.assertEqual(resp3.status_code, 200)
        like_data = resp3.json()
        self.assertEqual(like_data.get("type"), "like")

        # like by fqid
        resp4 = self.client.get(f"/api/liked/{self.like_entry.fqid}")
        self.assertEqual(resp4.status_code, 200)
        like_data2 = resp4.json()
        self.assertEqual(like_data2.get("type"), "like")