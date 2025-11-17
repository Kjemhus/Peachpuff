from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from peachpuff.models import Entry, Comment, Like, Follow
from .helpers import make_author, get_test_base_url
import json, time, base64
from urllib.parse import quote


# ---------------------
# Posting User Stories
# ---------------------

class PostingAPITests(APITestCase):
    def setUp(self):
        # Create author and another user
        self.user = User.objects.create_user(username="author", password="pw")
        self.author = make_author(self.user)

        self.other_user = User.objects.create_user(username="other", password="pw")
        self.other_author = make_author(self.other_user)

        self.follower = User.objects.create_user(username="follower", password="pw")
        self.follower_author = make_author(self.follower)

        base_url = get_test_base_url()
        # created follower -> author (accepted) relationship
        Follow.objects.create(follower=self.follower_author, following=self.author, status="ACCEPTED")

        # create image entry to be referenced by markdown/image tests
        # CITATION: the following payload & overall image entry testing logic in function was supported by prompt ("How should I test this user story for entry images") to OpenAI's ChatGPT GPT-5, https://chatgpt.com/?model=auto, accessed/downloaded 01/11/2025
        # create small PNG-like payload: PNG header + IHDR minimal bytes (not a full valid image but base64-decodable)
        png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        b64 = base64.b64encode(png_bytes).decode("ascii")
        self.image_entry = Entry(
            author=self.author,
            title="My picture",
            description="my image",
            content_type="image/png;base64",
            content=b64,
            visibility="PUBLIC",
        )
        self.image_entry.save(base_url=base_url)

        # create a (non-image) initial entry to test edit/delete
        self.entry = Entry(
            author=self.author,
            title="Initial",
            description="initial desc",
            content_type="text/plain",
            content="...",
            visibility="PUBLIC",
        )
        self.entry.save(base_url=base_url)

        # store og updated_at field for comparison
        self.entry.refresh_from_db()
        self.entry_original_updated = self.entry.updated_at

    # USER STORY 1:
    # 1) As an author, I want to make entries, so I can share my thoughts and pictures with other local authors.
    def test_create_entry_as_author_success(self):
        assert self.client.login(username="author", password="pw") # session auth
        payload = {
            "type": "entry",
            "title": "New Post",
            "description": "description",
            "contentType": "text/plain",
            "content": "Hello",
            "visibility": "PUBLIC",
        }
        resp = self.client.post(f'/api/authors/{self.author.id}/entries', data=json.dumps(payload), content_type="application/json")
        # print("DEBUG POST /entries/ status:", resp.status_code)
        # try:
            # print("DEBUG resp.data:", resp.data)
        # except Exception:
            # print("DEBUG resp.content:", resp.content.decode())
       
        self.assertEqual(resp.status_code, 201)
        data = resp.data
        # serializer returns id as fqid url
        self.assertIn("id", data)
        
        base_url = get_test_base_url()
        self.assertTrue(data["id"].startswith(f"{base_url}/api/authors/"))
        # entry exists in DB
        self.assertTrue(Entry.objects.filter(fqid=data["id"]).exists())
        self.client.logout()

    # USER STORY 9:
    # 9) As an author, other authors cannot modify my entries, so that I don't get impersonated.
    def test_create_entry_by_other_author_forbidden(self):
        assert self.client.login(username="other", password="pw")
        payload = {
            "type": "entry",
            "title": "forbidden post",
            "description": "x",
            "contentType": "text/plain",
            "content": "nope",
            "visibility": "PUBLIC",
        }
        resp = self.client.post(f'/api/authors/{self.author.id}/entries', data=json.dumps(payload), content_type="application/json")
        self.assertIn(resp.status_code, (403, 401))
        self.client.logout()

    # USER STORY 2:
    # 2) As an author, I want to edit my entries locally, so that I'm not stuck with a typo on a popular entry.
    # ...That is, authors should not have to delete and re-create an entry to change the content.
    def test_edit_entry_as_author_updates_content_and_timestamp(self):
        assert self.client.login(username="author", password="pw")

        # wait a small amount of time s.t. updated_at will be different
        time.sleep(0.01)
        new_payload = {
            "type": "entry",
            "contentType": "text/plain",
            "content": "Updated content",
            "title": "Initial (edited)",
        }
        url = f'/api/authors/{self.entry.author.id}/entries/{self.entry.id}'
        resp = self.client.put(url, data=json.dumps(new_payload), content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        # verify DB changed
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.content, "Updated content")
        self.assertEqual(self.entry.title, "Initial (edited)")
        self.assertGreater(self.entry.updated_at, self.entry_original_updated)
        self.client.logout()

    # USER STORY 9:
    # 9) As an author, other authors cannot modify my entries, so that I don't get impersonated.
    def test_edit_entry_by_non_owner_forbidden(self):
        assert self.client.login(username="other", password="pw")
        new_payload = {
            "type": "entry",
            "contentType": "text/plain",
            "content": "illegal edit",
        }
        url = f'/api/authors/{self.entry.author.id}/entries/{self.entry.id}'
        resp = self.client.put(url, data=json.dumps(new_payload), content_type="application/json")
        self.assertIn(resp.status_code, (403, 401))
        self.client.logout()

    # USER STORY 3 + 4:
    # 3) As an author, entries I make can be in CommonMark, so I can give my entries some basic formatting.
    # 4) As an author, entries I make can be in simple plain text, because I don't always want all the formatting features of CommonMark.
    def test_create_entry_commonmark_and_plain_text(self):
        assert self.client.login(username="author", password="pw")
        # CommonMark logic:
        cm_payload = {
            "type": "entry",
            "title": "Markdown",
            "description": "markdown desc",
            "contentType": "text/markdown",
            "content": "# Hello\n\n**bold**",
            "visibility": "PUBLIC",
        }
        resp_cm = self.client.post(f'/api/authors/{self.author.id}/entries', data=json.dumps(cm_payload), content_type="application/json")
        self.assertEqual(resp_cm.status_code, 201)
        self.assertEqual(resp_cm.data.get("contentType"), "text/markdown")

        # Plain text logic:
        pt_payload = {
            "type": "entry",
            "title": "Plain",
            "description": "plaintext desc",
            "contentType": "text/plain",
            "content": "plain text",
            "visibility": "PUBLIC",
        }
        resp_pt = self.client.post(f'/api/authors/{self.author.id}/entries', data=json.dumps(pt_payload), content_type="application/json")
        self.assertEqual(resp_pt.status_code, 201)
        self.assertEqual(resp_pt.data.get("contentType"), "text/plain")
        self.client.logout()

    # USER STORY 5:
    # 5) As an author, entries I create can be images, so that I can share pictures and drawings.
    def test_create_image_entry_and_get_image_endpoint(self):
        assert self.client.login(username="author", password="pw")
        png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        b64 = base64.b64encode(png_bytes).decode("ascii")
        payload = {
            "type": "entry",
            "title": "My pic",
            "description": "an image",
            "contentType": "image/png;base64",
            "content": b64,
            "visibility": "PUBLIC",
        }
        # create / POST image entry
        resp = self.client.post(f'/api/authors/{self.author.id}/entries', data=json.dumps(payload), content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        created_id = resp.data.get("id")
        # locate entry in DB by fqid
        created_entry = Entry.objects.get(fqid=created_id)

        # GET image endpoint (owner)
        image_url = f'/api/authors/{created_entry.author.id}/entries/{created_entry.id}/image'
        resp_img = self.client.get(image_url)
        self.assertEqual(resp_img.status_code, 200)
        # Content-Type should start with "image/"
        ct = resp_img.get("Content-Type", "")
        self.assertTrue(ct.startswith("image") or ct.startswith("application"))
        self.client.logout()

    def test_missing_required_fields_on_create_returns_400(self):
        # Edge case: POST w/ missing fields should return 400
        assert self.client.login(username="author", password="pw")
        # missing contentType & content
        payload = {"title": "bad title"}
        resp = self.client.post(f'/api/authors/{self.author.id}/entries', data=json.dumps(payload), content_type="application/json")
        self.assertEqual(resp.status_code, 400)
        self.client.logout()

    # USER STORY 6:
    # 6) As an author, entries I create that are in CommonMark can link to images, so that I can illustrate my entries.
    def test_markdown_entry_can_link_to_local_image_entry(self):
        """
        Create markdown entry whose text refereces author's image entry web URL
        Expecting: creation to succeed, the stored content containing the link unchanged
        """
        assert self.client.login(username="author", password="pw")

        # the web URL for the image entry (how front-end would reference it)
        image_web_url = self.image_entry.fqid.replace("/api", "/", 1) # take away the "/api/"
        md_content = f"![alt text]{image_web_url})\n\nSome caption"

        payload = {
            "type": "entry",
            "title": "Markdown including image",
            "description": "md with local image",
            "contentType": "text/markdown",
            "content": md_content,
            "visibility": "PUBLIC",
        }
        resp = self.client.post(f'/api/authors/{self.author.id}/entries', data=json.dumps(payload), content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        created = resp.data

        # GET the created entry detail by fqid & ensure content still contains the image_web_url link
        created_fqid = created.get("id")
        resp_get = self.client.get(f"/api/entries/{quote(created_fqid, safe='')}")
        self.assertEqual(resp_get.status_code, 200)
        self.assertIn(image_web_url, resp_get.data.get("content", ""))
        self.client.logout()

    # USER STORY 6 (edge case):
    # 6) As an author, entries I create that are in CommonMark can link to images, so that I can illustrate my entries.
    def test_markdown_entry_accepts_nonexistent_image_link(self):
        """
        Edge: if markdown links to non-existent image URL, server should still accept creation (since server doesn't validate external links)
        """
        assert self.client.login(username="author", password="pw")
        md_content = "![broken](/authors/author/entries/does-not-exist)\n\ntext"
        payload = {
            "type": "entry",
            "title": "MD broken link",
            "description": "broken link",
            "contentType": "text/markdown",
            "content": "md_content",
            "visibility": "PUBLIC"
        }
        resp = self.client.post(f'/api/authors/{self.author.id}/entries', data=json.dumps(payload), content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        self.client.logout()
    
    # USER STORY 7:
    # 7) As an author, I want to delete my own entries locally, so I can remove entries that are out of date or made by mistake.
    def test_owner_delete_sets_deleted_and_subsequent_get_returns_400(self):
        assert self.client.login(username="author", password="pw")
        url = f'/api/authors/{self.entry.author.id}/entries/{self.entry.id}'
        resp = self.client.delete(url)
        self.assertIn(resp.status_code, (204, 200))
        # entry in DB marked deleted

        self.entry.refresh_from_db()
        
        self.assertTrue(self.entry.deleted)
        # subsequent GET via fqid should return 400 

        resp_get = self.client.get(f"/api/entries/{quote(self.entry.fqid, safe='')}")
        self.assertEqual(resp_get.status_code, 404)
        self.client.logout()

    # USER STORY 7 (edge case):
    # 7) As an author, I want to delete my own entries locally, so I can remove entries that are out of date or made by mistake.
    def test_double_delete(self):
        """
        Edge: deleting twice should not crash; second delete remains successful (or does nothing)
        """
        assert self.client.login(username="author", password="pw")
        url = f'/api/authors/{self.entry.author.id}/entries/{self.entry.id}'
        resp1 = self.client.delete(url)
        self.assertIn(resp1.status_code, (204, 200))
        resp2 = self.client.delete(url)
        # TO-DO: CONFIRM WHAT MESSAGE SHOULD BE DISPLAYED (204/200?)
        self.entry.refresh_from_db()
        self.assertTrue(self.entry.deleted)
        self.client.logout()

    # USER STORY 7 + 9:
    # 7) As an author, I want to delete my own entries locally, so I can remove entries that are out of date or made by mistake.
    # 9) As an author, other authors cannot modify my entries, so that I don't get impersonated.
    def test_non_owner_cannot_delete_entry(self):
        assert self.client.login(username="other", password="pw")
        url = f'/api/authors/{self.entry.author.id}/entries/{self.entry.id}'
        resp = self.client.delete(url)
        self.assertIn(resp.status_code, (403, 401, 404))
        self.entry.refresh_from_db()
        self.assertFalse(self.entry.deleted)
        self.client.logout()