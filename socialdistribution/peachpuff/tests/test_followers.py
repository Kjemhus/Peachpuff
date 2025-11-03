from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from peachpuff.models import Entry, Comment, Like, Follow
from .helpers import make_author, get_test_base_url
import urllib.parse
from urllib.parse import quote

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
        # print(data)
        # self.assertTrue(any(f.get("id") and str(self.follower.id) in str(f.get("id")) for f in data.get("followers", [])))
        self.assertTrue(any(
            f.get("id") and self.follower.user.username in f.get("id")
            for f in data.get("followers", [])
        ))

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

    #hello