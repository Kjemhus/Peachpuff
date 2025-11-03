from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from peachpuff.models import Entry, Comment, Like, Follow
from .helpers import make_author, get_test_base_url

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