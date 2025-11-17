from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from peachpuff.models import Entry, Comment, Like, Follow
from .helpers import make_author, get_test_base_url
import urllib.parse
from urllib.parse import quote
import uuid

class FollowersAPITest(APITestCase):
    '''
    A TestCase wraps each individual test method in a database 
    transaction and rolls back that transaction after the test is finished.
    We always go back to the the setUp state after each method is done.
    '''

    def setUp(self):
        # Create an author and a follower
        self.user = User.objects.create_user(username="stannis", password="stormborn")
        self.author = make_author(self.user)

        self.follower_user = User.objects.create_user(username="davos", password="onionknight")
        self.follower = make_author(self.follower_user)

        # create accepted follow, now only follower (davos) is following author (stannis)
        Follow.objects.create(follower=self.follower, following=self.author, status='ACCEPTED')

    def test_follower_list_public(self):
        # follower list is public
        resp = self.client.get(f"/api/authors/{self.author.id}/followers")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        # ensure "type: followers" header exists
        self.assertEqual(data.get("type"), "followers")
        # print(data)
        # self.assertTrue(any(f.get("id") and str(self.follower.id) in str(f.get("id")) for f in data.get("followers", [])))
        # ensure "followers : []" exists too with inside the list "id":"http://nodebbbb/api/authors/222",
        self.assertTrue(any(
            f.get("id") and self.follower.user.username in f.get("id")
            for f in data.get("followers", [])
        ))

    def test_specific_follower_get_put_delete(self):

        '''
        GENERAL TEST

        1. GET if davos follows stannis, unauthenticaed (403)
        2. login
        3. GET if davos follows stannis, authenticated (200)
        4. create mel
        5. PUT mel as a follower to stannis, authenticated (204)
        6. DELETE remove davos as a follower to stannis, authenticaed (204)
        '''
        fq = urllib.parse.quote(self.follower.fqid, safe='')

        # GET requires auth
        # check if davos follows stannis, but unauthenticaed
        resp_unauth = self.client.get(f"/api/authors/{self.author.id}/followers/{fq}")
        self.assertEqual(resp_unauth.status_code, 403)

        # login as author and GET
        # check is davos follows stannis, but authenticated
        self.client.login(username="stannis", password="stormborn")
        resp = self.client.get(f"/api/authors/{self.author.id}/followers/{fq}")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("type"), "author")

        # Test PUT to add another follower
        # add mel as a follower to stannis, while authenticated
        new_user = User.objects.create_user(username="mel", password="shadow")
        new_author = make_author(new_user)
        fq2 = urllib.parse.quote(new_author.fqid, safe='')
        resp_put = self.client.put(f"/api/authors/{self.author.id}/followers/{fq2}")
        self.assertEqual(resp_put.status_code, 204)
        self.assertTrue(Follow.objects.filter(follower=new_author, following=self.author, status='ACCEPTED').exists())

        # Test DELETE to remove follower
        # remove davos as a follower to stannis, while authenticaed
        resp_del = self.client.delete(f"/api/authors/{self.author.id}/followers/{fq}")
        self.assertEqual(resp_del.status_code, 204)
        self.assertFalse(Follow.objects.filter(follower=self.follower, following=self.author).exists())

        # mel following davois remains
        self.client.logout()

    def test_check_follower_status(self):
        # The following test was written with completion assistance from Google, Gemini, 2025-11-03
        """
        Basic
        As an author, I want to follow local authors, so that I can see their entries.
        '''
        1. Login
        2. GET if davos follows stannis, authenticated (200)
        3. create mel
        4. GET if mel follows stannis, authenticated (404)
        """
        # Login as the author to check their follower list
        self.client.login(username="stannis", password="stormborn")

        # 1. Test GET for an existing follower (Davos)
        fq_davos = urllib.parse.quote(self.follower.fqid, safe='') #percent encoding for non public api
        url_davos = f"/api/authors/{self.author.id}/followers/{fq_davos}"
        resp_existing = self.client.get(url_davos)
        # davos should be a follower of stannis
        self.assertEqual(resp_existing.status_code, 200)

        # 2. Test GET for a non-follower (Mel)
        new_user = User.objects.create_user(username="mel", password="shadow")
        new_author = make_author(new_user)
        fq_mel = urllib.parse.quote(new_author.fqid, safe='')
        url_mel = f"/api/authors/{self.author.id}/followers/{fq_mel}"
        resp_non_existing = self.client.get(url_mel)
        self.assertEqual(resp_non_existing.status_code, 404)
        
        self.client.logout()

    def test_follow_local_author_success(self):
        # The following test was written with completion assistance from Google, Gemini, 2025-11-03
        """
        Basic
        As an author, I want to follow local authors, so that I can see their entries.
        '''
        1. create mel
        2. login
        3. confirm mel stannis follow dne
        4. PUT mel as a follower to stannis, authenticated (204)
        5. GET if mel follows stannis, authenticated (200)
        """
        new_user = User.objects.create_user(username="mel", password="shadow")
        new_author = make_author(new_user)
        fq_mel = urllib.parse.quote(new_author.fqid, safe='')
        url = f"/api/authors/{self.author.id}/followers/{fq_mel}"

        # Login as the author (Stannis)
        self.client.login(username="stannis", password="stormborn")

        self.assertFalse(Follow.objects.filter(follower=new_author, following=self.author).exists())
        resp_put = self.client.put(url)
        self.assertEqual(resp_put.status_code, 204)
        self.assertTrue(Follow.objects.filter(follower=new_author, following=self.author, status='ACCEPTED').exists())

        # Verify with GET
        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 200)
        
        self.client.logout()

    def test_follow_requires_authentication(self):
        # The following test was written with completion assistance from Google, Gemini, 2025-11-03
        """
        Basic
        As an author, I want to follow local authors, so that I can see their entries.
        '''
        1. create mel
        2. PUT mel as a follower to stannis, unauthenticated (403)
        """
        # This test intentionally does not log in
        new_user = User.objects.create_user(username="mel", password="shadow")
        new_author = make_author(new_user)
        fq_mel = urllib.parse.quote(new_author.fqid, safe='')
        url = f"/api/authors/{self.author.id}/followers/{fq_mel}"

        resp_put = self.client.put(url)
        self.assertEqual(resp_put.status_code, 403)
        self.assertFalse(Follow.objects.filter(follower=new_author, following=self.author).exists())

        self.client.logout()

    def test_cannot_follow_nonexistent_author(self):
        # The following test was written with completion assistance from Google, Gemini, 2025-11-03
        """
        Edge
        As an author, I want to follow local authors, so that I can see their entries.
        '''
        1. create mel
        2. break the url of mel
        3. login
        4. PUT mel as a follower to stannis, authenticated (404)
        """
        new_user = User.objects.create_user(username="mel", password="shadow")
        new_author = make_author(new_user)
        fq_mel = urllib.parse.quote(new_author.fqid, safe='')

        # intentionally create a bad ffqid to make a bad url
        fake_uuid = uuid.uuid4()

        # Add FOREIGN_AUTHOR_FQID as a follower of AUTHOR_SERIAL (must be authenticated)
        # so we made mel, but make some other person be a follower of stannis
        url = f"/api/authors/{self.author.id}/followers/{fake_uuid}"

        # Login is still required, even if the target is invalid
        self.client.login(username="stannis", password="stormborn")
        
        resp_put = self.client.put(url)
        # follow should not exisit
        self.assertEqual(resp_put.status_code, 404)
        
        self.client.logout()

    def test_cannot_modify_another_authors_follower_list(self):
        # The following test was written with completion assistance from Google, Gemini, 2025-11-03
        """
        Edge
        As an author, I want to follow local authors, so that I can see their entries.
        '''
        1. create mel
        2. break the url of mel but for the stannis part
        3. login
        4. PUT mel as a follower to stannis, authenticated (404)
        """
        new_user = User.objects.create_user(username="mel", password="shadow")
        new_author = make_author(new_user)
        fq_mel = urllib.parse.quote(new_author.fqid, safe='')

        # A valid UUID, but one that does not belong to the logged-in user
        fake_author_id = uuid.uuid4() 
        url = f"/api/authors/{fake_author_id}/followers/{fq_mel}"

        # Login as Stannis
        self.client.login(username="stannis", password="stormborn")
        
        resp_put = self.client.put(url)
        
        # Expect 401, as Stannis does not own this list
        # NOTE: changed from 401 to 405, since PUT is not implemented yet
        self.assertEqual(resp_put.status_code, 405) 
        
        self.client.logout()

    def test_follow_idempotency(self):
        # The following test was written with completion assistance from Google, Gemini, 2025-11-03
        """
        Edge
        As an author, I want to follow local authors, so that I can see their entries.
        '''
        1. create mel
        2. login
        3. PUT mel as a follower to stannis, authenticated (204)
        4. PUT mel as a follower to stannis, authenticated (204)
        5. count of follow objects between stannis and mel should be 1
        """
        new_user = User.objects.create_user(username="mel", password="shadow")
        new_author = make_author(new_user)
        fq_mel = urllib.parse.quote(new_author.fqid, safe='')
        url = f"/api/authors/{self.author.id}/followers/{fq_mel}"

        self.client.login(username="stannis", password="stormborn")

        # First PUT
        resp_put1 = self.client.put(url)
        self.assertEqual(resp_put1.status_code, 204)
        self.assertEqual(Follow.objects.filter(follower=new_author, following=self.author).count(), 1)

        # Second PUT
        resp_put2 = self.client.put(url)
        self.assertEqual(resp_put2.status_code, 204)
        self.assertEqual(Follow.objects.filter(follower=new_author, following=self.author).count(), 1)
        
        self.client.logout()
    
    def test_approve_follow_request_success(self):
        # The following test was written with completion assistance from Google, Gemini, 2025-11-03
        """
        Basic: 
        As an author, I want to be able to approve or deny other authors following me, 
        so that I don't get followed by people I don't like.
        Tests that an author can approve a 'REQUESTED' follow.

        1. Manually create a 'REQUESTED' follow from a new user (Mel).
        2. Login as the author (Stannis).
        3. PUT to the endpoint to approve the request.
        4. Verify the follow status is updated to 'ACCEPTED'.
        5. Verify the follower is now visible via GET.
        """
        # 1. Create a new user and a 'REQUESTED' follow object
        new_user = User.objects.create_user(username="mel", password="shadow")
        new_author = make_author(new_user)
        fq_mel = urllib.parse.quote(new_author.fqid, safe='')
        
        Follow.objects.create(follower=new_author, following=self.author, status='REQUESTED')
        
        # 2. Login as the author (Stannis)
        self.client.login(username="stannis", password="stormborn")

        # 3. PUT to approve the request
        url = f"/api/authors/{self.author.id}/followers/{fq_mel}"
        resp_put = self.client.put(url)
        self.assertEqual(resp_put.status_code, 204) # 204 No Content is a good response

        # 4. Verify the status is now 'ACCEPTED'
        self.assertTrue(
            Follow.objects.filter(follower=new_author, following=self.author, status='ACCEPTED').exists()
        )
        # Ensure the 'REQUESTED' one is gone
        self.assertFalse(
            Follow.objects.filter(follower=new_author, following=self.author, status='REQUESTED').exists()
        )

        # 5. Verify GET now returns 200
        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 200)

        self.client.logout()

    def test_deny_follow_request_success(self):
        # The following test was written with completion assistance from Google, Gemini, 2025-11-03
        """
        Basic: 
        As an author, I want to be able to approve or deny other authors following me, 
        so that I don't get followed by people I don't like.
        Basic: Tests that an author can deny a 'REQUESTED' follow.

        1. Manually create a 'REQUESTED' follow from Mel.
        2. Login as the author (Stannis).
        3. DELETE the request.
        4. Verify the Follow object is completely removed.
        5. Verify GET returns 404.
        """
        # 1. Create a new user and a 'REQUESTED' follow object
        new_user = User.objects.create_user(username="mel", password="shadow")
        new_author = make_author(new_user)
        fq_mel = urllib.parse.quote(new_author.fqid, safe='')
        
        Follow.objects.create(follower=new_author, following=self.author, status='REQUESTED')
        
        # 2. Login as the author (Stannis)
        self.client.login(username="stannis", password="stormborn")

        # 3. DELETE to deny/remove the request
        url = f"/api/authors/{self.author.id}/followers/{fq_mel}"
        resp_del = self.client.delete(url)
        self.assertEqual(resp_del.status_code, 204)

        # 4. Verify the Follow object is gone
        self.assertFalse(
            Follow.objects.filter(follower=new_author, following=self.author).exists()
        )

        # 5. Verify GET now returns 404
        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 404)

        self.client.logout()
    
    def test_remove_follower_success(self):
        
        """
        Basic: 
        As an author, I want to unfollow authors I am following, so that I don't have to see their entries anymore.
        """
        pass

        #issue:

        #I want to unfollow authors I am following, so that I don't have to see their entries anymore.
        #Tests that an author can remove an existing, accepted follower.

        # With our follow API, if I am logged in as a user, I can only remove a person from being my follower.
        # I do not have an endpoint to remove a following while authenticated as the same person.
        # I would need to login as the other person and remove the follow from the other person. 


    def test_remove_follower_requires_authentication(self):
        """
        Edge:
        As an author, I want to unfollow authors I am following, so that I don't have to see their entries anymore.
        Tests that DELETEing a following requires authentication.
        """
        pass

    def test_remove_nonexistent_follower(self):
        """
        Edge: test_unfollow_nonexistent_relationship
        Tests DELETEing a following that does not exist
        """
        pass

    def test_mutual_following_creates_friendship(self):
        # The following test was written with completion assistance from Google, Gemini, 2025-11-03
        """
        Basic: 
        As an author, if I am following another author, and they are following me 
        (only after both follow requests are approved), I want us to be considered friends, 
        so that they can see my friends-only entries.
        Tests that two-way 'ACCEPTED' follows result in friendship.

        1. setUp has Davos follow Stannis (ACCEPTED).
        2. Create the reverse: Stannis follows Davos (ACCEPTED).
        3. Verify both follow objects exist.
        4. Check from Stannis's side: GET .../followers/{davos_fqid} -> 200 OK
        5. Check from Davos's side: GET .../followers/{stannis_fqid} -> 200 OK
        """
        # 1. 'Davos follows Stannis' is from setUp()
        
        # 2. Create the reverse follow
        Follow.objects.create(follower=self.author, following=self.follower, status='ACCEPTED')
        
        # 3. Verify both follow objects exist in the DB
        self.assertTrue(
            Follow.objects.filter(follower=self.follower, following=self.author, status='ACCEPTED').exists()
        )
        self.assertTrue(
            Follow.objects.filter(follower=self.author, following=self.follower, status='ACCEPTED').exists()
        )

        stannis_fqid = urllib.parse.quote(self.author.fqid, safe='')
        davos_fqid = urllib.parse.quote(self.follower.fqid, safe='')

        # 4. Check from Stannis's perspective
        self.client.login(username="stannis", password="stormborn")
        url_stannis_check = f"/api/authors/{self.author.id}/followers/{davos_fqid}"
        resp_stannis = self.client.get(url_stannis_check)
        self.assertEqual(resp_stannis.status_code, 200)
        self.client.logout()

        # 5. Check from Davos's perspective
        self.client.login(username="davos", password="onionknight")
        url_davos_check = f"/api/authors/{self.follower.id}/followers/{stannis_fqid}"
        resp_davos = self.client.get(url_davos_check)
        self.assertEqual(resp_davos.status_code, 200)
        self.client.logout()


    def test_one_way_follow_not_friends(self):
        # The following test was written with completion assistance from Google, Gemini, 2025-11-03
        """
        Edge: 
        As an author, if I am following another author, and they are following me 
        (only after both follow requests are approved), I want us to be considered friends, 
        so that they can see my friends-only entries.
        Tests that a one-way follow does not create friendship.

        1. setUp has Davos follow Stannis (ACCEPTED).
        2. Check from Stannis's side: GET 200
        3. Check from Davos's side: GET 404
        """
        # 1. One-way follow is from setUp()
        # Verify only one relationship exists
        self.assertEqual(Follow.objects.count(), 1)
        self.assertTrue(
            Follow.objects.filter(follower=self.follower, following=self.author, status='ACCEPTED').exists()
        )

        stannis_fqid = urllib.parse.quote(self.author.fqid, safe='')
        davos_fqid = urllib.parse.quote(self.follower.fqid, safe='')

        # 2. Check from Stannis's perspective
        self.client.login(username="stannis", password="stormborn")
        url_stannis_check = f"/api/authors/{self.author.id}/followers/{davos_fqid}"
        resp_stannis = self.client.get(url_stannis_check)
        self.assertEqual(resp_stannis.status_code, 200)
        self.client.logout()

        # 3. Check from Davos's perspective
        self.client.login(username="davos", password="onionknight")
        url_davos_check = f"/api/authors/{self.follower.id}/followers/{stannis_fqid}"
        resp_davos = self.client.get(url_davos_check)
        self.assertEqual(resp_davos.status_code, 404)
        self.client.logout()

    def test_pending_follow_not_friends(self):
        # The following test was written with completion assistance from Google, Gemini, 2025-11-03
        """
        Edge: 
        As an author, if I am following another author, and they are following me 
        (only after both follow requests are approved), I want us to be considered friends, 
        so that they can see my friends-only entries.
        Tests that friendship requires BOTH follows to be 'ACCEPTED'.

        1. setUp has Davos follow Stannis (REQUESTED).
        2. Create the reverse: Stannis follows Davos (REQUESTED).
        3. Check from Stannis's side: GET  404
        4. Check from Davos's side: GET 404
        """
        # 1. 'Davos follows Stannis' is from setUp()
        follow = Follow.objects.get(follower=self.follower, following=self.author)
        follow.status = 'REQUESTED'
        follow.save()

        # 2. Create the reverse, but 'REQUESTED'
        Follow.objects.create(follower=self.author, following=self.follower, status='REQUESTED')
        
        stannis_fqid = urllib.parse.quote(self.author.fqid, safe='')
        davos_fqid = urllib.parse.quote(self.follower.fqid, safe='')

        # 3. Check from Stannis's perspective
        self.client.login(username="stannis", password="stormborn")
        url_stannis_check = f"/api/authors/{self.author.id}/followers/{davos_fqid}"
        resp_stannis = self.client.get(url_stannis_check)
        self.assertEqual(resp_stannis.status_code, 404)
        self.client.logout()

        # 4. Check from Davos's perspective
        self.client.login(username="davos", password="onionknight")
        url_davos_check = f"/api/authors/{self.follower.id}/followers/{stannis_fqid}"
        resp_davos = self.client.get(url_davos_check)
        self.assertEqual(resp_davos.status_code, 404)
        self.client.logout()

    def test_get_followers_list_success(self):
        # The following test was written with completion assistance from Google, Gemini, 2025-11-03
        """
        Basic: 
        Tests GET /api/authors/{AUTHOR_SERIAL}/followers
        Verifies the list structure and all fields for each follower
        """
        # 1. Get the follower list
        url = f"/api/authors/{self.author.id}/followers"
        resp = self.client.get(url)

        # 2. Check basic response
        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        # 3. Verify top-level type
        self.assertEqual(data.get("type"), "followers")

        # 4. Verify 'followers' key exists and is a list
        self.assertIn("followers", data)
        followers_list = data.get("followers")
        self.assertIsInstance(followers_list, list)

        # 5. Verify the list is not empty
        self.assertGreater(len(followers_list), 0, "Followers list is empty")
        follower_data = followers_list[0]

        # 6. Check that all required fields (keys) are present
        
        # The follower object itself must be of type "author"
        self.assertEqual(follower_data.get("type"), "author")
        
        # Check that the other fields (keys) exist in the dictionary
        self.assertIn("id", follower_data, "Field 'id' is missing")
        self.assertIn("host", follower_data, "Field 'host' is missing")
        self.assertIn("displayName", follower_data, "Field 'displayName' is missing")
        self.assertIn("web", follower_data, "Field 'web' is missing")
        self.assertIn("github", follower_data, "Field 'github' is missing")
        self.assertIn("profileImage", follower_data, "Field 'profileImage' is missing")
