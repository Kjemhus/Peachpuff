from django.test import TestCase, RequestFactory
from rest_framework.test import APITestCase
from peachpuff.models import Author
from django.contrib.auth.models import User
from peachpuff.models import Entry, Comment, Like
from peachpuff.models import Follow
from django.contrib.contenttypes.models import ContentType
import urllib.parse


# ---------------------
# Setup Helpers
# ---------------------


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


# ---------------------
# Identity User Stories
# ---------------------


# User Story 1:
# As an author, I want a consistent identity per node, so that URLs to me/my entries are
# predictable and don't stop working.
class AuthorIdentityTest(APITestCase):
    def setUp(self):
        # Create a test author
        self.user = User.objects.create_user(username="eddard", password="WinterIsComing")
        self.author = make_author(self.user)

        # API endpoint
        self.url = f"/api/authors/{self.author.id}/"

    def test_author_urls(self):
        """
        GET/PUT: Author's URLs should remain unchanged after profile updates.
        """
        self.client.login(username="eddard", password="WinterIsComing")

        # Get initial author data before any updates
        response = self.client.get(self.url)
        data = response.json()

        # Edit authors public fields
        edit_request = {
            "displayName": "Ned Stark",
            "github": "https://github.com/stark",
            # TODO: Add profileImage edit
        }
        self.client.put(self.url, edit_request, format="json")

        # Get updated author data
        response_2 = self.client.get(self.url)
        data_2 = response_2.json()

        # Ensure the authors URLs did not change
        self.assertEqual(data["id"], data_2["id"])      # Format: "http://<node>/api/authors/<id>"
        self.assertEqual(data["host"], data_2["host"])  # Format: "http://<node>/api/"
        self.assertEqual(data["web"], data_2["web"])    # Format: "http://<node>/authors/<id>"


# User Story 2:
# As a node admin, I want to host multiple authors on my node, so I can have a friendly online community.
class NodeAuthorsTest(APITestCase):
    def setUp(self):
        # Create several test authors
        names = [
            "jon",
            "daenerys",
            "arya",
            "sansa",
            "joffrey",
            "cersei",
            "khal",
            "tyrion",
            "margaery",
            "hodor",
        ]
        for name in names:
            user = User.objects.create_user(username=name, password="supersecurepassword")
            make_author(user)

        # API endpoint
        self.url = f"/api/authors/"

    def test_profile_list_accessibility(self):
        """
        GET: Author list should only be accessible when logged in.
        """
        # Send GET request without authentication
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

        # Send GET request with authentication
        self.client.login(username="jon", password="supersecurepassword")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_author_list_pagination(self):
        """
        GET: Should return a paginated list of authors on this node.
        """
        self.client.login(username="jon", password="supersecurepassword")
        
        # Send GET request with page=1 and size=5
        response = self.client.get(f"{self.url}?page={1}&size={5}")
        self.assertEqual(response.status_code, 200)
        data = response.json()

        # Ensure the response structure matches the expected formatting
        self.assertEqual(data["type"], "authors")
        self.assertIn("src", data)
        self.assertTrue(len(data["src"]) <= 5)

        # Ensure that each author object contains all expected fields, and contains no additional fields
        expected_keys = {"type", "id", "host", "displayName", "github", "profileImage", "web"}
        for author in data["src"]:
            self.assertEqual(set(author.keys()), expected_keys)

    def test_author_list_invalid_params(self):
        """
        GET: Should return 404 for non-integer query params.
        """
        self.client.login(username="jon", password="supersecurepassword")
        
        # Send GET request with page=one and size=medium
        response = self.client.get(f"{self.url}?page=one&size=medium")
        self.assertEqual(response.status_code, 404)

    def test_author_list_page_range(self):
        """
        GET: Should return 404 if the requested page is out of range.
        """
        self.client.login(username="jon", password="supersecurepassword")

        # Send GET request with page=100 and size=5
        response = self.client.get(f"{self.url}?page={100}&size={5}")
        self.assertEqual(response.status_code, 404)

    def test_author_list_multiple_pages(self):
        """
        GET: Page 1 and page 2 should return different authors.
        """
        self.client.login(username="jon", password="supersecurepassword")

        # Send two GET requests: one with page=1, and another with page=2
        response_1 = self.client.get(f"{self.url}?page={1}&size={5}").json()
        response_2 = self.client.get(f"{self.url}?page={2}&size={5}").json()

        # Ensure the two pages display different authors
        page_1_ids = {a["id"] for a in response_1["src"]}
        page_2_ids = {a["id"] for a in response_2["src"]}
        self.assertTrue(page_1_ids.isdisjoint(page_2_ids))


# User Story 3:
# As an author, I want a public page with my profile information, so that I can link people to it.
class PublicProfileTest(APITestCase):
    def setUp(self):
        # Create a test author
        self.user = User.objects.create_user(username="jonsnow", password="KingInTheNorth")
        self.author = make_author(self.user)

        # API endpoint
        self.url = f"/api/authors/{self.author.id}/"

    def test_profile_accessibility(self):
        """
        GET: Author's public page should only be accessible when logged in.
        """
        # Send GET request without authentication
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

        # Send GET request with authentication
        self.client.login(username="jonsnow", password="KingInTheNorth")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_profile_json(self):
        """
        GET: Author's public page should only show their public fields.
        """
        self.client.login(username="jonsnow", password="KingInTheNorth")
        response = self.client.get(self.url)
        data = response.json()

        # Ensure the response contains all expected fields, and contains no additional fields
        expected_keys = {"type", "id", "host", "displayName", "github", "profileImage", "web"}
        self.assertEqual(set(data.keys()), expected_keys)

        # Ensure the public fields return their expected values
        self.assertEqual(data["type"], "author")
        self.assertIn(self.author.id, data["id"])
        self.assertEqual(data["displayName"], self.author.display_name)
        self.assertEqual(data["github"], self.author.github_url)


# User Story 6:
# As an author, I want to be able to edit my profile: name, description, picture, and GitHub.
class EditProfileTest(APITestCase):
    def setUp(self):
        # Create a test author to be edited
        self.user = User.objects.create_user(username="tyrion", password="HandOfTheKing")
        self.author = make_author(self.user)

        # Create another test author for unauthorized test
        self.user_2 = User.objects.create_user(username="arya", password="NeedleWielder")
        self.author_2 = make_author(self.user_2)

        # API endpoint
        self.url = f"/api/authors/{self.author.id}/"

    def test_author_edit_own_profile(self):
        """
        PUT: Authenticated author can edit their own profile fields.
        """
        self.client.login(username="tyrion", password="HandOfTheKing")

        edit_request = {
            "displayName": "Lord of Casterly Rock",
            "github": "https://github.com/theimp",
            # TODO: Add profileImage edit
        }

        # Send PUT request
        response = self.client.put(self.url, edit_request, format="json")
        self.assertEqual(response.status_code, 200)

        # Verify the author's profile was updated
        updated_author = Author.objects.get(id="tyrion")
        self.assertEqual(updated_author.display_name, "Lord of Casterly Rock")
        self.assertEqual(updated_author.github_url, "https://github.com/theimp")

    def test_author_edit_protected_fields(self):
        """
        PUT: Author cannot edit read-only fields (id, user, is_admin).
        """
        self.client.login(username="tyrion", password="HandOfTheKing")

        edit_request = {
            "id": "lannister",
            "user": "lannister",
            "is_admin": "True",
        }

        # Send PUT request
        response = self.client.put(self.url, edit_request, format="json")
        self.assertEqual(response.status_code, 400)

        # Verify the author's read-only fields are unchanged
        updated_author = Author.objects.get(id="tyrion")
        self.assertEqual(updated_author.id, "tyrion")
        self.assertEqual(updated_author.user.username, "tyrion")
        self.assertEqual(updated_author.is_admin, False)

    def test_author_edit_other_profile(self):
        """
        PUT: An author cannot edit another author's profile.
        """
        self.client.login(username="arya", password="NeedleWielder")

        edit_request = {
            "displayName": "Not Tyrion",
        }

        # Send PUT request
        response = self.client.put(self.url, edit_request, format="json")
        self.assertEqual(response.status_code, 403)

        # Verify the author's profile was not updated
        updated_author = Author.objects.get(id="tyrion")
        self.assertEqual(updated_author.display_name, "Tyrion")


# ---------------------
# The following tests were primarily generated by GitHub Copilot on Oct 20, 2025
# Note: VSCode Copilot chat does not have functionality to share a chat publicly
# ---------------------


class CommentsAPITest(APITestCase):
    def setUp(self):
        # Create author and entry
        self.user = User.objects.create_user(username="bronn", password=" sellsword")
        self.author = make_author(self.user)

        base_url = get_test_base_url()
        self.entry = Entry(
            author=self.author,
            title="Test Entry",
            description="desc",
            content_type="text/plain",
            content="hello",
        )
        self.entry.save(base_url=base_url)

        self.comment_url_base = f"/api/authors/{self.author.id}/commented"
        self.commented_serial_base = f"/api/authors/{self.author.id}/commented"
        self.commented_fqid_base = f"/api/commented"

    def test_post_comment_missing_fields(self):
        self.client.login(username="bronn", password=" sellsword")
        # Missing required fields
        response = self.client.post(self.comment_url_base, {}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_post_comment_success(self):
        self.client.login(username="bronn", password=" sellsword")
        data = {
            "comment": "Nice post",
            "contentType": "text/plain",
            "entry": self.entry.fqid,
        }
        response = self.client.post(self.comment_url_base, data, format="json")
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body.get("type"), "comment")
        self.assertEqual(body.get("comment"), "Nice post")

    def test_get_commented_list(self):
        # create a couple comments
        base_url = get_test_base_url()
        c1 = Comment(author=self.author, entry=self.entry, content_type="text/plain", content="one")
        c1.save(base_url=base_url)
        c2 = Comment(author=self.author, entry=self.entry, content_type="text/plain", content="two")
        c2.save(base_url=base_url)

        self.client.login(username="bronn", password=" sellsword")
        response = self.client.get(self.comment_url_base)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "comments")
        self.assertIn("src", data)
        self.assertTrue(len(data["src"]) >= 2)

    def test_get_commented_serial_and_fqid(self):
        base_url = get_test_base_url()
        comment = Comment(author=self.author, entry=self.entry, content_type="text/plain", content="serialtest")
        comment.save(base_url=base_url)

        self.client.login(username="bronn", password=" sellsword")
        # by serial
        resp = self.client.get(f"{self.commented_serial_base}/{comment.id}")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("type"), "comment")

        # by fqid
        resp2 = self.client.get(f"{self.commented_fqid_base}/{comment.fqid}")
        self.assertEqual(resp2.status_code, 200)
        data2 = resp2.json()
        self.assertEqual(data2.get("type"), "comment")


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



class FollowersAPITest(APITestCase):
    def setUp(self):
        # Create an author and a follower
        self.user = User.objects.create_user(username="stannis", password="stormborn")
        self.author = make_author(self.user)

        self.follower_user = User.objects.create_user(username="davos", password="onionknight")
        self.follower = make_author(self.follower_user)

        # create accepted follow
        Follow.objects.create(follower=self.follower, following=self.author, status='ACCEPTED')

    def test_follower_list_public(self):
        # follower list is public
        resp = self.client.get(f"/api/authors/{self.author.id}/followers/")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("type"), "followers")
        self.assertTrue(any(f.get("id") and self.follower.id in f.get("id") for f in data.get("followers", [])))

    def test_specific_follower_get_put_delete(self):
        fq = urllib.parse.quote(self.follower.fqid, safe='')

        # GET requires auth
        resp_unauth = self.client.get(f"/api/authors/{self.author.id}/followers/{fq}")
        self.assertEqual(resp_unauth.status_code, 403)

        # login as author and GET
        self.client.login(username="stannis", password="stormborn")
        resp = self.client.get(f"/api/authors/{self.author.id}/followers/{fq}")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("type"), "author")

        # Test PUT to add another follower
        new_user = User.objects.create_user(username="mel", password="shadow")
        new_author = make_author(new_user)
        fq2 = urllib.parse.quote(new_author.fqid, safe='')
        resp_put = self.client.put(f"/api/authors/{self.author.id}/followers/{fq2}")
        self.assertEqual(resp_put.status_code, 204)
        self.assertTrue(Follow.objects.filter(follower=new_author, following=self.author, status='ACCEPTED').exists())

        # Test DELETE to remove follower
        resp_del = self.client.delete(f"/api/authors/{self.author.id}/followers/{fq}")
        self.assertEqual(resp_del.status_code, 204)
        self.assertFalse(Follow.objects.filter(follower=self.follower, following=self.author).exists())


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

    def test_handle_entry_get_by_fqid_requires_auth(self):
        # unauthenticated should be forbidden
        resp = self.client.get(f"/api/entries/{urllib.parse.quote(self.entry.fqid, safe='')}")
        self.assertEqual(resp.status_code, 403)

        # authenticated should succeed
        self.client.login(username="bran", password="threeeyes")
        resp2 = self.client.get(f"/api/entries/{urllib.parse.quote(self.entry.fqid, safe='')}")
        self.assertEqual(resp2.status_code, 200)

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
        resp = self.client.get(f"/api/authors/{self.author.id}/entries/")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("type"), "entries")
        self.assertIn("src", data)
