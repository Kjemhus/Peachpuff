from django.contrib.auth.models import User
from .BaseAPITestCase import BaseAPITestCase
from peachpuff.models import Entry, Comment, Like, Follow
from .helpers import make_author, get_test_base_url
from django.contrib.contenttypes.models import ContentType
from urllib.parse import quote


def get_entry_likes_url(author_serial, entry_serial):
    return f"/api/authors/{author_serial}/entries/{entry_serial}/likes"

def get_entry_likes_fqid_url(fqid):
    return f"/api/entries/{fqid}/likes"

def get_comment_likes_url(author_serial, entry_serial, comment_fqid):
    return f"/api/authors/{author_serial}/entries/{entry_serial}/comments/{comment_fqid}/likes"

def get_liked_author_serial_url(author_serial):
    return f"/api/authors/{author_serial}/liked"

def get_liked_author_fqid_url(fqid):
    return f"/api/authors/{fqid}/liked"

def get_like_serial_url(author_serial, like_serial):
    return f"/api/authors/{author_serial}/liked/{like_serial}"

def get_like_fqid_url(fqid):
    return f"/api/liked/{fqid}"

# User Stories 2-4:
# As an author, I want to like entries that I can access, so I can show my appreciation.
# As an author, I want to like comments that I can access, so I can show my appreciation.
# As an author, when someone sends me a public entry I want to see the likes, so I can tell if it's good or not.
#
# The following tests were written with assistance from GitHub Copilot based off human-written comments tests, November 3, 2025
class LikesAPITest(BaseAPITestCase):
    def setUp(self):
        # setup users and authors
        self.user = User.objects.create_user(username="bronn", password="sellsword")
        self.author = make_author(self.user)

        self.liker_user = User.objects.create_user(username="liker", password="password")
        self.liker_author = make_author(self.liker_user)

        self.friend_user = User.objects.create_user(username="friend", password="password")
        self.friend_author = make_author(self.friend_user)

        # make them friends
        Follow.objects.create(follower=self.friend_author, following=self.author, status='ACCEPTED')
        Follow.objects.create(follower=self.author, following=self.friend_author, status='ACCEPTED')

        base_url = get_test_base_url() + ".test"
        # entries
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
            visibility="UNLISTED",
        )
        self.unlisted_entry.save(base_url=base_url)

        self.friends_entry = Entry(
            author=self.author,
            title="Test Friends Entry",
            description="desc",
            content_type="text/plain",
            content="hello",
            visibility="FRIENDS",
        )
        self.friends_entry.save(base_url=base_url)

        self.deleted_entry = Entry(
            author=self.author,
            title="Test Deleted Entry",
            description="desc",
            content_type="text/plain",
            content="deleted",
            visibility="DELETED",
            deleted=True,
        )
        self.deleted_entry.save(base_url=base_url)

    def verify_obj(self, obj, expected_like):
        # LikeSerializer fields: type, author, published, id, object
        self.assertEqual(obj["type"], "like")
        self.assertEqual(obj["id"], expected_like.fqid)
        self.assertEqual(obj["object"], expected_like.object)
        # author serialized id should match
        self.assertEqual(obj["author"]["id"], expected_like.author.fqid)

    def test_entry_likes_nonexistent_ids(self):
        self.client.login(username="bronn", password="sellsword")

        # non existent author and entry
        resp = self.client.get(get_entry_likes_url(99999, 99999))
        self.assertEqual(resp.status_code, 404)

        # non existent entry
        resp = self.client.get(get_entry_likes_url(self.author.id, 99999))
        self.assertEqual(resp.status_code, 404)

        # non existent author
        resp = self.client.get(get_entry_likes_url(99999, self.public_entry.id))
        self.assertEqual(resp.status_code, 404)

        # fqid-based
        resp = self.client.get(get_entry_likes_fqid_url("somefqid"))
        self.assertEqual(resp.status_code, 404)

        # deleted entries' likes should also 404
        resp = self.client.get(get_entry_likes_url(self.author.id, self.deleted_entry.id))
        self.assertEqual(resp.status_code, 404)
        resp = self.client.get(get_entry_likes_fqid_url(self.deleted_entry.fqid))
        self.assertEqual(resp.status_code, 404)

    def test_single_nonexistent_like_and_bad_content(self):
        base_url = get_test_base_url() + ".test"
        # create a like for public entry
        l1 = Like(author=self.liker_author, object_type=ContentType.objects.get_for_model(Entry), object=self.public_entry.fqid)
        l1.save(base_url=base_url)

        # create a like that points to a non-existent object (bad content_object)
        l_bad = Like(author=self.liker_author, object_type=ContentType.objects.get_for_model(Entry), object=f"{base_url}/api/authors/99999/entries/99999")
        l_bad.save(base_url=base_url)

        # non existent like by serial
        resp = self.client.get(get_like_serial_url(99999, 99999))
        self.assertEqual(resp.status_code, 404)

        # existing like but wrong author
        resp = self.client.get(get_like_serial_url(self.author.id, l1.id))
        self.assertEqual(resp.status_code, 404)

        # fqid lookups
        resp = self.client.get(get_like_fqid_url("somefqid"))
        self.assertEqual(resp.status_code, 404)

        # a like that exists but its content_object does not -> 404
        resp = self.client.get(get_like_serial_url(self.liker_author.id, l_bad.id))
        self.assertEqual(resp.status_code, 404)

        resp = self.client.get(get_like_fqid_url(l_bad.fqid))
        self.assertEqual(resp.status_code, 404)

    def test_invalid_pagination(self):
        resp = self.client.get(get_entry_likes_url(self.author.id, self.public_entry.id) + "?page=9999")
        self.assertEqual(resp.status_code, 404)

        resp = self.client.get(get_entry_likes_fqid_url(self.public_entry.fqid) + "?page=lkasda")
        self.assertEqual(resp.status_code, 404)

        resp = self.client.get(get_liked_author_serial_url(self.liker_author.id) + "?page=9999")
        self.assertEqual(resp.status_code, 404)

        resp = self.client.get(get_liked_author_fqid_url(self.liker_author.fqid) + "?page=lkasda")
        self.assertEqual(resp.status_code, 404)

    def test_entry_likes_forbidden(self):
        base_url = get_test_base_url() + ".test"
        # create likes on friends and unlisted entries
        l1 = Like(author=self.liker_author, object_type=ContentType.objects.get_for_model(Comment), object=self.public_entry.fqid)
        l1.save(base_url=base_url)

        l_friends = Like(author=self.liker_author, object_type=ContentType.objects.get_for_model(Entry), object=self.friends_entry.fqid)
        l_friends.save(base_url=base_url)

        l_unlisted = Like(author=self.liker_author, object_type=ContentType.objects.get_for_model(Entry), object=self.unlisted_entry.fqid)
        l_unlisted.save(base_url=base_url)

        # no auth shouldn't be able to get friends-only entry likes
        resp = self.client.get(get_entry_likes_url(self.author.id, self.friends_entry.id))
        self.assertEqual(resp.status_code, 403)

        resp = self.client.get(get_entry_likes_fqid_url(self.friends_entry.fqid))
        self.assertEqual(resp.status_code, 403)

        # unlisted requires knowledge of entry URL; unauthenticated can't access via other endpoints
        resp = self.client.get(get_like_serial_url(self.liker_author.id, l_unlisted.id))
        self.assertEqual(resp.status_code, 403)
        
        resp = self.client.get(get_like_fqid_url(l_unlisted.fqid))
        self.assertEqual(resp.status_code, 403)

    def test_entry_likes_valid_and_pagination(self):
        base_url = get_test_base_url() + ".test"

        public_entry_likes = []
        for i in range(67):
            u = User.objects.create_user(username=f"liker_bulk_{i}", password="password")
            a = make_author(u)
            l = Like(author=a, object_type=ContentType.objects.get_for_model(Entry), object=self.public_entry.fqid)
            l.save(base_url=base_url)
            public_entry_likes.append(l)

        unlisted_entry_likes = []
        friends_entry_likes = []
        for i in range(3):
            u = User.objects.create_user(username=f"liker_unlisted_{i}", password="password")
            a = make_author(u)
            l = Like(author=a, object_type=ContentType.objects.get_for_model(Entry), object=self.unlisted_entry.fqid)
            l.save(base_url=base_url)
            unlisted_entry_likes.append(l)

        for i in range(3):
            u = User.objects.create_user(username=f"liker_friends_{i}", password="password")
            a = make_author(u)
            l = Like(author=a, object_type=ContentType.objects.get_for_model(Entry), object=self.friends_entry.fqid)
            l.save(base_url=base_url)
            friends_entry_likes.append(l)

        public_entry_likes.reverse()
        unlisted_entry_likes.reverse()
        friends_entry_likes.reverse()

        def run_test(public_entry_url, unlisted_entry_url, friends_entry_url):
            # PUBLIC - by serial (no auth required)
            resp = self.client.get(public_entry_url)
            self.assertEqual(resp.status_code, 200)
            self.verify_paginated_object_helper(resp.json(), "likes", 67, 50, 1, 50, public_entry_likes[:50])

            # PUBLIC - second page should contain remaining likes
            resp2 = self.client.get(public_entry_url + "?page=2")
            self.assertEqual(resp2.status_code, 200)
            self.verify_paginated_object_helper(resp2.json(), "likes", 67, 50, 2, 17, public_entry_likes[50:])

            # PUBLIC - size=10
            resp_size10 = self.client.get(public_entry_url + "?size=10")
            self.assertEqual(resp_size10.status_code, 200)
            self.verify_paginated_object_helper(resp_size10.json(), "likes", 67, 10, 1, 10, public_entry_likes[:10])

            # PUBLIC - last page size=10 page=7
            resp_size10_p7 = self.client.get(public_entry_url + "?size=10&page=7")
            self.assertEqual(resp_size10_p7.status_code, 200)
            self.verify_paginated_object_helper(resp_size10_p7.json(), "likes", 67, 10, 7, 7, public_entry_likes[60:])

            # PUBLIC - size=100 should return all
            resp_size100 = self.client.get(public_entry_url + "?size=100")
            self.assertEqual(resp_size100.status_code, 200)
            self.verify_paginated_object_helper(resp_size100.json(), "likes", 67, 100, 1, 67, public_entry_likes)

            # UNLISTED - accessible without auth since you must know URL
            resp_un = self.client.get(unlisted_entry_url)
            self.assertEqual(resp_un.status_code, 200)
            self.verify_paginated_object_helper(resp_un.json(), "likes", 3, 50, 1, 3, unlisted_entry_likes)

            # FRIENDS - must authenticate as friend
            self.client.login(username="friend", password="password")
            resp_f = self.client.get(friends_entry_url)
            self.verify_paginated_object_helper(resp_f.json(), "likes", 3, 50, 1, 3, friends_entry_likes)

            # FRIENDS - owner can access
            self.client.login(username="bronn", password="sellsword")
            resp_f = self.client.get(friends_entry_url)
            self.verify_paginated_object_helper(resp_f.json(), "likes", 3, 50, 1, 3, friends_entry_likes)

        run_test(get_entry_likes_url(self.author.id, self.public_entry.id), get_entry_likes_url(self.author.id, self.unlisted_entry.id), get_entry_likes_url(self.author.id, self.friends_entry.id))
        run_test(get_entry_likes_fqid_url(self.public_entry.fqid), get_entry_likes_fqid_url(self.unlisted_entry.fqid), get_entry_likes_fqid_url(self.friends_entry.fqid))

    def test_like_serial_and_fqid_valid(self):
        base_url = get_test_base_url() + ".test"

        # like on entry
        l_entry = Like(author=self.liker_author, object_type=ContentType.objects.get_for_model(Entry), object=self.public_entry.fqid)
        l_entry.save(base_url=base_url)

        # comment and like on comment
        c = Comment(author=self.liker_author, entry=self.public_entry, content_type="text/plain", content="a comment")
        c.save(base_url=base_url)
        l_comment = Like(author=self.liker_author, object_type=ContentType.objects.get_for_model(Comment), object=c.fqid)
        l_comment.save(base_url=base_url)

        # public access to like on entry
        resp = self.client.get(get_like_serial_url(self.liker_author.id, l_entry.id))
        self.assertEqual(resp.status_code, 200)
        self.verify_obj(resp.json(), l_entry)

        resp = self.client.get(get_like_fqid_url(l_entry.fqid))
        self.assertEqual(resp.status_code, 200)
        self.verify_obj(resp.json(), l_entry)

        # like on comment: entry access rules apply
        resp = self.client.get(get_like_serial_url(self.liker_author.id, l_comment.id))
        self.assertEqual(resp.status_code, 200)
        self.verify_obj(resp.json(), l_comment)

        resp = self.client.get(get_like_fqid_url(l_comment.fqid))
        self.assertEqual(resp.status_code, 200)
        self.verify_obj(resp.json(), l_comment)

    def test_liked_author(self):
        base_url = get_test_base_url() + ".test"

        # create various likes by liker_author
        l_pub = Like(author=self.liker_author, object_type=ContentType.objects.get_for_model(Entry), object=self.public_entry.fqid)
        l_pub.save(base_url=base_url)

        l_unl = Like(author=self.liker_author, object_type=ContentType.objects.get_for_model(Entry), object=self.unlisted_entry.fqid)
        l_unl.save(base_url=base_url)

        c_fr = Comment(author=self.friend_author, entry=self.friends_entry, content_type="text/plain", content="friends comment")
        c_fr.save(base_url=base_url)
        l_fr_comment = Like(author=self.liker_author, object_type=ContentType.objects.get_for_model(Comment), object=c_fr.fqid)
        l_fr_comment.save(base_url=base_url)

        l_fr = Like(author=self.friend_author, object_type=ContentType.objects.get_for_model(Entry), object=self.friends_entry.fqid)
        l_fr.save(base_url=base_url)

        l_del = Like(author=self.liker_author, object_type=ContentType.objects.get_for_model(Entry), object=self.deleted_entry.fqid)
        l_del.save(base_url=base_url)

        visible_to_owner = [l_fr_comment, l_unl, l_pub]
        visible_to_friend = [l_fr_comment, l_unl, l_pub]
        visible_to_liker = [l_fr_comment, l_unl, l_pub]
        visible_to_stranger = [l_pub]

        def check_for_viewer(viewer_login, expected_list, url_serial, url_fqid):
            if viewer_login:
                self.client.login(username=viewer_login[0], password=viewer_login[1])
            else:
                self.client.logout()

            resp = self.client.get(url_serial)
            self.assertEqual(resp.status_code, 200)
            self.verify_paginated_object_helper(resp.json(), "likes", len(expected_list), 50, 1, len(expected_list), expected_list)

            resp2 = self.client.get(url_fqid)

            self.assertEqual(resp2.status_code, 200)
            self.verify_paginated_object_helper(resp2.json(), "likes", len(expected_list), 50, 1, len(expected_list), expected_list)

            if viewer_login:
                self.client.logout()

        serial_url = get_liked_author_serial_url(self.liker_author.id)
        fqid_url = get_liked_author_fqid_url(quote(self.liker_author.fqid, safe=""))


        check_for_viewer(("bronn", "sellsword"), visible_to_owner, serial_url, fqid_url)
        check_for_viewer(("bronn", "sellsword"), [l_fr], get_liked_author_serial_url(self.friend_author.id), get_liked_author_fqid_url(quote(self.friend_author.fqid, safe="")))

        check_for_viewer(("friend", "password"), visible_to_friend, serial_url, fqid_url)
        check_for_viewer(("friend", "password"), [l_fr], get_liked_author_serial_url(self.friend_author.id), get_liked_author_fqid_url(quote(self.friend_author.fqid, safe="")))

        check_for_viewer(("liker", "password"), visible_to_liker, serial_url, fqid_url)

        check_for_viewer(("stranger", "pw"), visible_to_stranger, serial_url, fqid_url)

    def test_post_like(self):
        url_for_liked = get_liked_author_serial_url(self.liker_author.id)
        base_url = get_test_base_url() + ".test"

        # payload for liking an entry
        good_payload_entry = {
            "type": "like",
            "object": self.public_entry.fqid,
        }

        # payload for liking a comment
        c = Comment(author=self.liker_author, entry=self.public_entry, content_type="text/plain", content="a comment")
        c.save(base_url=base_url)
        good_payload_comment = {
            "type": "like",
            "object": c.fqid,
        }

        # Unauthorized (not logged in) -> 403
        resp = self.client.post(url_for_liked, good_payload_entry, format="json")
        self.assertEqual(resp.status_code, 403)

        # Login as liker_author
        self.client.login(username="liker", password="password")

        # Bad request (missing fields) -> 400
        resp = self.client.post(url_for_liked, {}, format="json")
        self.assertEqual(resp.status_code, 400)

        # Non-existent entry -> 404
        bad_payload = good_payload_entry.copy()
        bad_payload["object"] = f"{base_url}/api/authors/99999/entries/99999"
        resp = self.client.post(url_for_liked, bad_payload, format="json")
        self.assertEqual(resp.status_code, 404)

        # Posting as another author -> 403
        self.client.login(username="bronn", password="sellsword")
        resp = self.client.post(url_for_liked, good_payload_entry, format="json")
        self.assertEqual(resp.status_code, 403)

        # Posting to deleted entry -> 404
        self.client.login(username="liker", password="password")
        payload_deleted = good_payload_entry.copy()
        payload_deleted["object"] = self.deleted_entry.fqid
        resp = self.client.post(url_for_liked, payload_deleted, format="json")
        self.assertEqual(resp.status_code, 404)

        # Successful post for entry
        resp = self.client.post(url_for_liked, good_payload_entry, format="json")
        self.assertEqual(resp.status_code, 201)
        body = resp.json()
        created_like = Like.objects.filter(author=self.liker_author, object=self.public_entry.fqid).first()
        self.assertIsNotNone(created_like)
        self.verify_obj(body, created_like)

        # Successful post for comment
        resp = self.client.post(url_for_liked, good_payload_comment, format="json")
        self.assertEqual(resp.status_code, 201)
        body = resp.json()
        created_like_comment = Like.objects.filter(author=self.liker_author, object=c.fqid).first()
        self.assertIsNotNone(created_like_comment)
        self.verify_obj(body, created_like_comment)
