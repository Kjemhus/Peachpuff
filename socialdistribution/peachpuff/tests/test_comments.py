from django.contrib.auth.models import User
from peachpuff.models import Entry, Comment, Follow
from .helpers import make_author, get_test_base_url
from urllib.parse import quote
from .BaseAPITestCase import BaseAPITestCase


# some helpers
def get_comments_serial_url(author_serial, entry_serial):
    return f"/api/authors/{author_serial}/entries/{entry_serial}/comments"

def get_entry_comment_url(author_serial, entry_serial, comment_fqid):
    return f"/api/authors/{author_serial}/entries/{entry_serial}/comment/{comment_fqid}"

def get_comment_serial_url(author_serial, comment_serial):
    return f"/api/authors/{author_serial}/commented/{comment_serial}"

def get_comment_fqid_url(fqid):
    return f"/api/commented/{fqid}"

def get_comments_fqid_url(fqid):
    return f"/api/entries/{fqid}/comments"

def get_author_commented_serial_url(author_serial):
    return f"/api/authors/{author_serial}/commented"

def get_author_commented_fqid_url(fqid):
    return f"/api/authors/{fqid}/commented"


# User Story 1 + User Story 5:
# As an author, I want to comment on entries that I can access, so I can make a witty reply.
# As an author, comments on my friends-only entries are visible only to my friends and the comment's author.
class CommentsAPITest(BaseAPITestCase):
    def setUp(self):
        # set up test users
        self.user = User.objects.create_user(username="bronn", password="sellsword")
        self.author = make_author(self.user)

        self.commenter_user = User.objects.create_user(username="commenter", password="password")
        self.commenter_author = make_author(self.commenter_user)

        self.friend_user = User.objects.create_user(username="friend", password="password")
        self.friend_author = make_author(self.friend_user)

        # make them friends
        Follow.objects.create(follower=self.friend_author, following=self.author, status='ACCEPTED')
        Follow.objects.create(follower=self.author, following=self.friend_author, status='ACCEPTED')

        base_url = get_test_base_url()
        self.public_entry = Entry(
            author=self.author,
            title="Test Public Entry",
            description="desc",
            content_type="text/plain",
            content="hello",
        )
        self.public_entry.save(base_url=base_url)

        self.unlisted_entry = Entry(
            author=self.author,
            title="Test Unlisted Entry",
            description="desc",
            content_type="text/plain",
            content="hello",
            visibility="UNLISTED"
        )
        self.unlisted_entry.save(base_url=base_url)

        self.friends_entry = Entry(
            author=self.author,
            title="Test Friends Entry",
            description="desc",
            content_type="text/plain",
            content="hello",
            visibility="FRIENDS"
        )
        self.friends_entry.save(base_url=base_url)

        self.deleted_entry = Entry(
            author=self.author,
            title="Test Friends Entry",
            description="desc",
            content_type="text/plain",
            content="deleted",
            visibility="DELETED",
            deleted=True
        )
        self.deleted_entry.save(base_url=base_url)

    def verify_obj(self, obj, expected_obj):
        self.assertEqual(obj["comment"], expected_obj.content)
        self.assertEqual(obj["id"], expected_obj.fqid)
        self.assertEqual(obj["type"], "comment")
        self.assertEqual(obj["contentType"], expected_obj.content_type)
        self.assertEqual(obj["entry"], expected_obj.entry.fqid)

    def test_entry_comments_nonexistent_ids(self):
        self.client.login(username="bronn", password="sellsword")

        # non existent author and entry
        resp = self.client.get(get_comments_serial_url(99999, 99999))
        self.assertEqual(resp.status_code, 404)
        # non existent entry
        resp = self.client.get(get_comments_serial_url(self.author.id, 99999))
        self.assertEqual(resp.status_code, 404)
        # non existent author
        resp = self.client.get(get_comments_serial_url(99999, self.public_entry.id))
        self.assertEqual(resp.status_code, 404)

        resp = self.client.get(get_comments_fqid_url("somefqid"))
        self.assertEqual(resp.status_code, 404)

        # deleted entries' comments should also 404
        resp = self.client.get(get_comments_serial_url(self.author.id, self.deleted_entry.id))
        self.assertEqual(resp.status_code, 404)
        resp = self.client.get(get_comments_fqid_url(self.deleted_entry.fqid))
        self.assertEqual(resp.status_code, 404)

    def test_single_nonexistent_comment(self):
        c1 = Comment(author=self.commenter_author, entry=self.public_entry, content_type="text/plain", content="test comment")
        c1.save(base_url=get_test_base_url())

        c2 = Comment(author=self.commenter_author, entry=self.deleted_entry, content_type="text/plain", content="test comment")
        c2.save(base_url=get_test_base_url())

        resp = self.client.get(get_entry_comment_url(99999, 99999, "somefqid"))
        self.assertEqual(resp.status_code, 404)
        
        resp = self.client.get(get_entry_comment_url(self.author.id, 99999, "somefqid"))
        self.assertEqual(resp.status_code, 404)
        
        resp = self.client.get(get_entry_comment_url(self.author.id, self.public_entry.id, "somefqid"))
        self.assertEqual(resp.status_code, 404)

        resp = self.client.get(get_entry_comment_url(99999, self.public_entry.id, "somefqid"))
        self.assertEqual(resp.status_code, 404)

        resp = self.client.get(get_comment_serial_url(99999, 99999))
        self.assertEqual(resp.status_code, 404)

        resp = self.client.get(get_comment_serial_url(self.author.id, 99999))
        self.assertEqual(resp.status_code, 404)

        # different author
        resp = self.client.get(get_comment_serial_url(self.author.id, c1.id))
        self.assertEqual(resp.status_code, 404)

        resp = self.client.get(get_comment_serial_url(99999, c1.id))
        self.assertEqual(resp.status_code, 404)

        resp = self.client.get(get_comment_fqid_url("somefqid"))
        self.assertEqual(resp.status_code, 404)

        # test a comment on a deleted entry, should 404 since entry doesn't exist anymore
        resp = self.client.get(get_entry_comment_url(self.author.id, self.deleted_entry.id, c2.fqid))
        self.assertEqual(resp.status_code, 404)

        resp = self.client.get(get_comment_serial_url(self.commenter_author.id, c2.id))
        self.assertEqual(resp.status_code, 404)

        resp = self.client.get(get_comment_fqid_url(c2.fqid))
        self.assertEqual(resp.status_code, 404)

    def test_invalid_author_commented(self):
        resp = self.client.get(get_author_commented_serial_url(99999))
        self.assertEqual(resp.status_code, 404)

        resp = self.client.get(get_author_commented_fqid_url("somefqid"))
        self.assertEqual(resp.status_code, 404)

    def test_invalid_pagination(self):
        resp = self.client.get(get_comments_serial_url(self.author.id, self.public_entry.id) + "?page=9999")
        self.assertEqual(resp.status_code, 404)

        resp = self.client.get(get_comments_fqid_url(self.public_entry.fqid) + "?page=lkasda")
        self.assertEqual(resp.status_code, 404)

        resp = self.client.get(get_author_commented_serial_url(self.author.id) + "?page=9999")
        self.assertEqual(resp.status_code, 404)

        resp = self.client.get(get_author_commented_fqid_url(self.author.fqid) + "?page=lkasda")
        self.assertEqual(resp.status_code, 404)

    def test_entry_comments_forbidden(self):
        c1 = Comment(author=self.commenter_author, entry=self.friends_entry, content_type="text/plain", content="test comment")
        c1.save(base_url=get_test_base_url())
        
        c2 = Comment(author=self.commenter_author, entry=self.unlisted_entry, content_type="text/plain", content="test comment")
        c2.save(base_url=get_test_base_url())
        # no auth shouldn't be able to get friends-only entry comments
        resp = self.client.get(get_comments_serial_url(self.author.id, self.friends_entry.id))
        self.assertEqual(resp.status_code, 403)

        resp = self.client.get(get_comments_fqid_url(self.friends_entry.fqid))
        self.assertEqual(resp.status_code, 403)

        resp = self.client.get(get_entry_comment_url(self.author.id, self.friends_entry.id, c1.fqid))
        self.assertEqual(resp.status_code, 403)

        resp = self.client.get(get_comment_fqid_url(c1.fqid))
        self.assertEqual(resp.status_code, 403)

        resp = self.client.get(get_comment_serial_url(self.commenter_author.id, c1.id))
        self.assertEqual(resp.status_code, 403)

        # since for this request the user doesn't have to know the url of the unlisted entry and they're not authenticated, should be 403
        resp = self.client.get(get_comment_fqid_url(c2.fqid))
        self.assertEqual(resp.status_code, 403)

        resp = self.client.get(get_comment_serial_url(self.commenter_author.id, c2.id))
        self.assertEqual(resp.status_code, 403)

    def test_entry_comments_valid(self):
        base_url = get_test_base_url()

        public_entry_comments = []
        # add many comments to public entry (2 already created in setUp)
        for i in range(67):
            c = Comment(author=self.commenter_author, entry=self.public_entry, content_type="text/plain", content=f"bulk public {i}")
            c.save(base_url=base_url)
            public_entry_comments.append(c)

        unlisted_entry_comments = []
        friends_entry_comments = []
        # add a few comments to unlisted and friends entries
        for i in range(3):
            c = Comment(author=self.commenter_author, entry=self.unlisted_entry, content_type="text/plain", content=f"unlisted {i}")
            c.save(base_url=base_url)
            unlisted_entry_comments.append(c)

        for i in range(3):
            c = Comment(author=self.friend_author, entry=self.friends_entry, content_type="text/plain", content=f"friends {i}")
            c.save(base_url=base_url)
            friends_entry_comments.append(c)

        public_entry_comments.reverse()
        unlisted_entry_comments.reverse()
        friends_entry_comments.reverse()

        def run_test(public_entry_url, unlisted_entry_url, friends_entry_url):
            # PUBLIC - by serial (no auth required)
            resp = self.client.get(public_entry_url)
            self.assertEqual(resp.status_code, 200)
            self.verify_paginated_object_helper(resp.json(), "comments", 67, 50, 1, 50, public_entry_comments[:50])
            
            # PUBLIC - second page should contain remaining comments
            resp2 = self.client.get(public_entry_url + "?page=2")
            self.assertEqual(resp2.status_code, 200)
            self.verify_paginated_object_helper(resp2.json(), "comments", 67, 50, 2, 17, public_entry_comments[50:])
            
            # PUBLIC - request with explicit size=10 (should return 10 per page)
            resp_size10 = self.client.get(public_entry_url + "?size=10")
            self.assertEqual(resp_size10.status_code, 200)
            self.verify_paginated_object_helper(resp_size10.json(), "comments", 67, 10, 1, 10, public_entry_comments[:10])
            
            # PUBLIC - last page with size=10 should be page 7 and contain remaining 7 items
            resp_size10_p7 = self.client.get(public_entry_url + "?size=10&page=7")
            self.assertEqual(resp_size10_p7.status_code, 200)
            self.verify_paginated_object_helper(resp_size10_p7.json(), "comments", 67, 10, 7, 7, public_entry_comments[60:])

            # PUBLIC - request with very large size (100) should return all comments in one page
            resp_size100 = self.client.get(public_entry_url + "?size=100")
            self.assertEqual(resp_size100.status_code, 200)
            self.verify_paginated_object_helper(resp_size100.json(), "comments", 67, 100, 1, 67, public_entry_comments)
            
            # UNLISTED - accessible without auth since you already have to know about that entry to make the request in the first place
            resp_un = self.client.get(unlisted_entry_url)
            self.assertEqual(resp_un.status_code, 200)
            self.verify_paginated_object_helper(resp_un.json(), "comments", 3, 50, 1, 3, unlisted_entry_comments)

            # FRIENDS - must authenticate as a friend
            self.client.login(username="friend", password="password")
            resp_f = self.client.get(friends_entry_url)
            self.verify_paginated_object_helper(resp_f.json(), "comments", 3, 50, 1, 3, friends_entry_comments)
            
            # FRIENDS - should be able to access your own friends-only entries
            self.client.login(username="bronn", password="sellsword")
            resp_f = self.client.get(friends_entry_url)
            self.verify_paginated_object_helper(resp_f.json(), "comments", 3, 50, 1, 3, friends_entry_comments)

        run_test(get_comments_serial_url(self.author.id, self.public_entry.id), get_comments_serial_url(self.author.id, self.unlisted_entry.id), get_comments_serial_url(self.author.id, self.friends_entry.id))
        run_test(get_comments_fqid_url(self.public_entry.fqid), get_comments_fqid_url(self.unlisted_entry.fqid), get_comments_fqid_url(self.friends_entry.fqid))

    def test_get_single_comment_valid(self):
        base_url = get_test_base_url()

        # create one comment for each entry type
        c_pub = Comment(author=self.commenter_author, entry=self.public_entry, content_type="text/plain", content="public single")
        c_pub.save(base_url=base_url)

        c_unl = Comment(author=self.commenter_author, entry=self.unlisted_entry, content_type="text/plain", content="unlisted single")
        c_unl.save(base_url=base_url)

        c_fr = Comment(author=self.friend_author, entry=self.friends_entry, content_type="text/plain", content="friends single")
        c_fr.save(base_url=base_url)

        # Create a comment by a non-friend in order to test that comment's author can still access it even though they can't access the entry itself, according to the user story
        c_fr2 = Comment(author=self.commenter_author, entry=self.friends_entry, content_type="text/plain", content="friends single")
        c_fr2.save(base_url=base_url)

        # PUBLIC: get by entry comment URL (no auth required)
        resp = self.client.get(get_entry_comment_url(self.author.id, self.public_entry.id, quote(c_pub.fqid, safe='')))
        self.assertEqual(resp.status_code, 200)
        self.verify_obj(resp.json(), c_pub)

        # PUBLIC: get by comment serial and fqid
        resp = self.client.get(get_comment_serial_url(self.commenter_author.id, c_pub.id))
        self.assertEqual(resp.status_code, 200)
        self.verify_obj(resp.json(), c_pub)

        resp = self.client.get(get_comment_fqid_url(quote(c_pub.fqid, safe='')))
        self.assertEqual(resp.status_code, 200)
        self.verify_obj(resp.json(), c_pub)
        self.client.logout()

        # UNLISTED: get by entry comment URL (should be accessible without auth)
        resp = self.client.get(get_entry_comment_url(self.author.id, self.unlisted_entry.id, quote(c_unl.fqid, safe='')))
        self.assertEqual(resp.status_code, 200)
        self.verify_obj(resp.json(), c_unl)

        # UNLISTED: by serial and fqid (requires auth)
        self.client.login(username="commenter", password="password")
        resp = self.client.get(get_comment_serial_url(self.commenter_author.id, c_unl.id))
        self.assertEqual(resp.status_code, 200)
        self.verify_obj(resp.json(), c_unl)

        resp = self.client.get(get_comment_fqid_url(quote(c_unl.fqid, safe='')))
        self.assertEqual(resp.status_code, 200)
        self.verify_obj(resp.json(), c_unl)
        self.client.logout()

        # FRIENDS: getting via entry requires being a friend (or the author)
        self.client.login(username="friend", password="password")
        resp = self.client.get(get_entry_comment_url(self.author.id, self.friends_entry.id, quote(c_fr.fqid, safe='')))
        self.assertEqual(resp.status_code, 200)
        self.verify_obj(resp.json(), c_fr)

        # FRIENDS: by serial and fqid (authenticated as comment author)
        self.client.login(username="commenter", password="password")
        resp = self.client.get(get_comment_serial_url(self.commenter_author.id, c_fr2.id))
        self.assertEqual(resp.status_code, 200)
        self.verify_obj(resp.json(), c_fr2)

        resp = self.client.get(get_comment_fqid_url(quote(c_fr2.fqid, safe='')))
        self.assertEqual(resp.status_code, 200)
        self.verify_obj(resp.json(), c_fr2)

    def test_post_comment(self):
        url_for_commented = get_author_commented_serial_url(self.commenter_author.id)
        base_url = get_test_base_url()

        good_payload = {
            "type": "comment",
            "comment": "Nice post",
            "contentType": "text/plain",
            "entry": self.public_entry.fqid,
        }

        # Unauthorized (not logged in) -> 403
        resp = self.client.post(url_for_commented, good_payload, format="json")
        self.assertEqual(resp.status_code, 403)

        # Bad request (missing fields) -> 400
        self.client.login(username="commenter", password="password")
        resp = self.client.post(url_for_commented, {}, format="json")
        self.assertEqual(resp.status_code, 400)
        
        # Invalid content type -> 400
        bad_payload = good_payload.copy()
        bad_payload["contentType"] = "image/png"
        resp = self.client.post(url_for_commented, bad_payload, format="json")
        self.assertEqual(resp.status_code, 400)

        # Non-existent entry -> 404
        bad_payload = good_payload.copy()
        bad_payload["entry"] = f"{base_url}/api/authors/99999/entries/99999"
        resp = self.client.post(url_for_commented, bad_payload, format="json")
        self.assertEqual(resp.status_code, 404)

        # Posting as a different authenticated user -> 403
        self.client.login(username="bronn", password="sellsword")
        resp = self.client.post(url_for_commented, good_payload, format="json")
        self.assertEqual(resp.status_code, 403)

        # Posting to deleted entry -> 404
        self.client.login(username="commenter", password="password")
        payload_deleted = good_payload.copy()
        payload_deleted["entry"] = self.deleted_entry.fqid
        resp = self.client.post(url_for_commented, payload_deleted, format="json")
        self.assertEqual(resp.status_code, 404)

        # Successful post
        resp = self.client.post(url_for_commented, good_payload, format="json")
        self.assertEqual(resp.status_code, 201)
        body = resp.json()

        created = Comment.objects.filter(entry=self.public_entry, content=good_payload["comment"]).first()
        self.assertIsNotNone(created)
        self.assertEqual(created.author, self.commenter_author)
        self.verify_obj(body, created)

    def test_author_commented(self):
        base_url = get_test_base_url()

        # create comments by commenter_author on different entries
        c_pub = Comment(author=self.commenter_author, entry=self.public_entry, content_type="text/plain", content="author commented public")
        c_pub.save(base_url=base_url)

        c_unl = Comment(author=self.commenter_author, entry=self.unlisted_entry, content_type="text/plain", content="author commented unlisted")
        c_unl.save(base_url=base_url)

        c_fr = Comment(author=self.commenter_author, entry=self.friends_entry, content_type="text/plain", content="author commented friends")
        c_fr.save(base_url=base_url)

        c_fr2 = Comment(author=self.friend_author, entry=self.friends_entry, content_type="text/plain", content="author commented friends 2")
        c_fr2.save(base_url=base_url)

        c_del = Comment(author=self.commenter_author, entry=self.deleted_entry, content_type="text/plain", content="author commented deleted")
        c_del.save(base_url=base_url)

        visible_to_owner = [c_fr, c_unl, c_pub]
        visible_to_friend = [c_fr, c_unl, c_pub]
        visible_to_commenter = [c_fr, c_unl, c_pub]
        visible_to_stranger = [c_pub]

        def check_for_viewer(viewer_login, expected_list, url_serial, url_fqid):
            # login as viewer if provided
            if viewer_login:
                self.client.login(username=viewer_login[0], password=viewer_login[1])
            else:
                self.client.logout()

            # by serial
            resp = self.client.get(url_serial)
            self.assertEqual(resp.status_code, 200)
            self.verify_paginated_object_helper(resp.json(), "comments", len(expected_list), 50, 1, len(expected_list), expected_list)

            # by fqid
            resp2 = self.client.get(url_fqid)
            self.assertEqual(resp2.status_code, 200)
            self.verify_paginated_object_helper(resp2.json(), "comments", len(expected_list), 50, 1, len(expected_list), expected_list)

            if viewer_login:
                self.client.logout()

        serial_url = get_author_commented_serial_url(self.commenter_author.id)
        fqid_url = get_author_commented_fqid_url(quote(self.commenter_author.fqid, safe=''))

        # owner of entries (bronn) should see comments on their entries (but not deleted)
        check_for_viewer(("bronn", "sellsword"), visible_to_owner, serial_url, fqid_url)
        check_for_viewer(("bronn", "sellsword"), [c_fr2], get_author_commented_serial_url(self.friend_author.id), get_author_commented_fqid_url(quote(self.friend_author.fqid, safe='')))

        # friend should see friends/unlisted/public
        check_for_viewer(("friend", "password"), visible_to_friend, serial_url, fqid_url)
        check_for_viewer(("friend", "password"), [c_fr2], get_author_commented_serial_url(self.friend_author.id), get_author_commented_fqid_url(quote(self.friend_author.fqid, safe='')))

        # commenter themselves should see their comments (except deleted)
        check_for_viewer(("commenter", "password"), visible_to_commenter, serial_url, fqid_url)

        # stranger should only see public comments
        check_for_viewer(("stranger", "pw"), visible_to_stranger, serial_url, fqid_url)

