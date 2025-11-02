from django.test import RequestFactory
from rest_framework.test import APITestCase, APIClient
from peachpuff.models import Author
from django.contrib.auth.models import User
from peachpuff.models import Entry, Comment, Like, Follow
from django.contrib.contenttypes.models import ContentType
import urllib.parse
from urllib.parse import quote
import json, time, base64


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
        self.url = f"/api/authors/{self.author.id}"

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
        self.url = f"/api/authors"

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
        self.url = f"/api/authors/{self.author.id}"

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
        self.url = f"/api/authors/{self.author.id}"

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
        resp = self.client.get(f"/api/authors/{self.author.id}/followers")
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
        resp = self.client.get(f"/api/authors/{self.author.id}/entries")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("type"), "entries")
        self.assertIn("src", data)


# ---------------------
# Visibility User Stories
# ---------------------

class VisibilityAPITests(APITestCase):
    def setUp(self):
        # create users / authors
        base_url = get_test_base_url()

        self.user_1 = User.objects.create_user(username='1', password='password1')
        self.author_1 = make_author(self.user_1)
        
        self.user_2 = User.objects.create_user(username='2', password='password2')
        self.author_2 = make_author(self.user_2)
        
        self.user_3 = User.objects.create_user(username='3', password='password3')
        self.author_3 = make_author(self.user_3)

        # create follower relationship: 2 follows 1 (after that request was ACCEPTED)
        Follow.objects.create(follower=self.author_2, following=self.author_1, status='ACCEPTED')
        Follow.objects.create(follower=self.author_1, following=self.author_2, status='ACCEPTED')

        # create entries for author 1
        self.entry_public = Entry(
            author=self.author_1,
            title='public entry',
            description='description public',
            content='public content',
            content_type='text/plain',
            visibility='PUBLIC',
        )
        self.entry_public.save(base_url=base_url)
        
        self.entry_unlisted = Entry(
            author=self.author_1,
            title='unlisted entry',
            description='description unlisted',
            content='unlisted content',
            content_type='text/plain',
            visibility='UNLISTED',
        )
        self.entry_unlisted.save(base_url=base_url)

        self.entry_friends = Entry(
            author=self.author_1,
            title='friends entry',
            description='friends description',
            content='friends content',
            content_type='text/plain',
            visibility='FRIENDS',
        )
        self.entry_friends.save(base_url=base_url)

        self.entry_deleted = Entry(
            author=self.author_1,
            title='deleted entry',
            description='deleted description',
            content='deleted content',
            content_type='text/plain',
            visibility='DELETED',
            deleted=True
        )
        self.entry_deleted.save(base_url=base_url)

    # USER STORY 9 + 10:
    # 9) As an author, I don't want anyone except the node admin to see my deleted entries.
    # 10) As an author, entries I create should always be visible to me until they are deleted, so I can find them to edit them or review them or get the link or whatever I want to do with them.
    def test_author_sees_all_non_deleted_entries_in_listing(self):
        """
        Author should see PUBLIC, UNLISTED, FRIENDS, but NOT DELETED entries in their own listing.
        """
        # login as author
        assert self.client.login(username='1', password='password1')
        resp = self.client.get(f'/api/authors/{self.author_1.id}/entries')
        self.assertEqual(resp.status_code, 200)
        
        payload_resp = resp.data
        if isinstance(payload_resp, dict) and 'src' in payload_resp:
            payload = payload_resp['src']
        elif isinstance(payload_resp, list):
            payload = payload_resp
        else:
            payload = [payload_resp]
        entries = payload
        ids = [entry.get('id') for entry in entries]
        self.assertIn(self.entry_public.fqid, ids)
        self.assertIn(self.entry_unlisted.fqid, ids)
        self.assertIn(self.entry_friends.fqid, ids)
        self.assertNotIn(self.entry_deleted.fqid, ids)
        self.client.logout()

    # USER STORY 2 + 5 + 8:
    # 2) As an author, I want to be able to make my entries "unlisted," so that my followers see them, and anyone with the link can also see them.
    # 5) As an author, I want anyone following me to see my unlisted and public entries in their stream.
    # 8) As an author, I don't want anyone who isn't a friend to be able to see my friends-only entries and images, so I can feel safe about writing.
    def test_nonfollower_listing_excludes_unlisted_and_friends(self):
        """
        A non-follower should only see PUBLIC entries in the author's listing
        """
        # login as author
        assert self.client.login(username='3', password='password3')
        resp = self.client.get(f'/api/authors/{self.author_1.id}/entries')
        self.assertEqual(resp.status_code, 200)


        payload_resp = resp.data
        if isinstance(payload_resp, dict) and 'src' in payload_resp:
            payload = payload_resp['src']
        elif isinstance(payload_resp, list):
            payload = payload_resp
        else:
            payload = [payload_resp]
        entries = payload
        ids = [entry.get('id') for entry in entries]
        # friend should see public, unlisted, & friends entries
        self.assertIn(self.entry_public.fqid, ids)
        self.assertNotIn(self.entry_unlisted.fqid, ids)
        self.assertNotIn(self.entry_friends.fqid, ids)
        self.client.logout()
    
    # USER STORY 2:
    # 2) As an author, I want to be able to make my entries "unlisted," so that my followers see them, and anyone with the link can also see them.
    def test_friend_can_get_single_unlisted_entry(self):
        """
        A mutual friend should be able to GET the unlisted entry detail
        """
        # login as author
        assert self.client.login(username='2', password='password2')
        resp = self.client.get(f"/api/authors/{self.author_1.id}/entries/{self.entry_unlisted.id}")
        
        self.assertEqual(resp.status_code, 200)
        entry_data = resp.data
        self.assertEqual(entry_data.get('id'), self.entry_unlisted.fqid)        
        self.client.logout()

    def test_nonfollower_cannot_get_friends_only_entry(self):
        """
        Ensure non-followers are denied access to FRIENDS-only entries (403/404)
        """
        assert self.client.login(username='3', password='password3')
        friends_detail_url = f'/api/authors/{self.author_1.id}/entries/{self.entry_friends.id}'
        resp = self.client.get(friends_detail_url)
        self.assertIn(resp.status_code, (403, 404))

        self.client.logout()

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
        self.follower_author = make_author(self.other_user)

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
        self.entry.refresh_from_db
        self.entry_original_updated = self.entry.updated_at

    # USER STORY 1:
    # 1) As an author, I want to make entries, so I can share my thoughts and pictures with other local authors.
    def test_create_entry_as_author_success(self):
        assert self.client.login(username="author", password="pw") # session auth
        payload = {
            "title": "New Post",
            "description": "description",
            "contentType": "text/plain",
            "content": "Hello",
            "visibility": "PUBLIC",
        }
        resp = self.client.post(f'/api/authors/{self.author.id}/entries', data=json.dumps(payload), content_type="application/json")
        print("DEBUG POST /entries/ status:", resp.status_code)
        try:
            print("DEBUG resp.data:", resp.data)
        except Exception:
            print("DEBUG resp.content:", resp.content.decode())
        self.assertEqual(resp.status_code, 201)
        data = resp.data
        # serializer returns id as fqid url
        self.assertIn("id", data)
        self.assertTrue(data["id"].startswith("{base_url}/api/authors/"))
        # entry exists in DB
        self.assertTrue(Entry.objects.filter(fqid=data["id"]).exists())
        self.client.logout()

    # USER STORY 9:
    # 9) As an author, other authors cannot modify my entries, so that I don't get impersonated.
    def test_create_entry_by_other_author_forbidden(self):
        assert self.client.login(username="other_author", password="pw")
        payload = {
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
            "contentType": "text/plain",
            "content": "Updated content",
            "title": "Initial (edited)",
        }
        url = f'/api/author/{self.entry.author.id}/entries/{self.entry.id}'
        resp = self.client.put(url, data=json.dumps(new_payload), content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        # verify DB changed
        self.etry.refresh_from_db()
        self.assertEqual(self.entry.content, "Updated content")
        self.assertEqual(self.entry.title, "Initial (edited)")
        self.assertGreater(self.entry.updated_at, self.entry_original_updated)
        self.client.logout()

    # USER STORY 9:
    # 9) As an author, other authors cannot modify my entries, so that I don't get impersonated.
    def test_edit_entry_by_non_owner_forbidden(self):
        assert self.client.login(username="other_author", password="pw")
        new_payload = {
            "contentType": "text/plain",
            "content": "illegal edit",
        }
        url = f'/api/author/{self.entry.author.id}/entries/{self.entry.id}'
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
        image_url = f'/authors/{created_entry.author.id}/entries/{created_entry.id}/image'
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
        md_content = f"![alt text]{image_web_url})\n]\nSome caption"

        payload = {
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
        url = f'/api/authors/{self.entry.author.id}/entries/{self.entry.fqid}'
        resp = self.client.delete(url)
        self.assertIn(resp.status_code, (204, 200))
        # entry in DB marked deleted
        self.entry.refresh_from_db()
        self.assertTrue(self.entry.deleted)
        # subsequent GET via fqid should return 400 
        resp_get = self.client.get(f'/api/entries/{quote(self.entry.fqid, safe='')}')
        self.assertEqual(resp_get.status_code, 400)
        self.client.logout()

    # USER STORY 7 (edge case):
    # 7) As an author, I want to delete my own entries locally, so I can remove entries that are out of date or made by mistake.
    def test_double_delete(self):
        """
        Edge: deleting twice should not crash; second delete remains successful (or does nothing)
        """
        assert self.client.login(username="author", password="pw")
        url = f'/api/authors/{self.entry.author.id}/entries/{self.entry.fqid}'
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
        url = f'/api/authors/{self.entry.author.id}/entries/{self.entry.fqid}'
        resp = self.client.delete(url)
        self.assertIn(resp.status_code, (403, 401, 404))
        self.entry.refresh_from_db()
        self.assertFalse(self.entry.deleted)
        self.client.logout()