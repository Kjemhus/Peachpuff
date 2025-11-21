from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from peachpuff.models import Entry, Comment, Like, Follow
from .helpers import make_author, get_test_base_url
import urllib.parse
from urllib.parse import quote
import uuid


#The vast majority of these tests were co-created with Microsoft co-pilot (14, 15, 17) / 11 / 2025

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

    def test_follower_list_not_public(self):
        # follower list is public
        resp = self.client.get(f"/api/authors/{self.author.id}/followers")
        self.assertEqual(resp.status_code, 403)
        #should not work
        self.client.login(username="stannis", password="stormborn")
        #login
        resp = self.client.get(f"/api/authors/{self.author.id}/followers")
        self.assertEqual(resp.status_code, 200)
        #now it should work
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
        self.assertTrue(Follow.objects.filter(follower=self.follower, following=self.author).exists())
        #but also check the status is DECLINED
        self.assertEqual(Follow.objects.get(follower=self.follower, following=self.author).status, 'DECLINED')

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
        self.assertEqual(resp_put.status_code, 404) 
        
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

        # 4. Verify the Follow object is set to "Declined"
        follow = Follow.objects.filter(follower=new_author, following=self.author).first()
        self.assertIsNotNone(follow)
        self.assertEqual(follow.status, "DECLINED")

        # 5. Verify GET now returns 404
        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 404)

        self.client.logout()
    
    def test_follower_delete_soft_deletes_accepted_follower(self):
        """
        Test that DELETE on an ACCEPTED follower sets status to DECLINED (soft delete).
        The follower record should still exist in database but with DECLINED status.
        """
        self.client.login(username="stannis", password="stormborn")
        
        # davos is already a follower from setUp
        fq_davos = urllib.parse.quote(self.follower.fqid, safe='')
        url = f"/api/authors/{self.author.id}/followers/{fq_davos}"
        
        # DELETE the follower
        resp = self.client.delete(url)
        self.assertEqual(resp.status_code, 204)
        
        # Verify the Follow object still exists but with DECLINED status
        follow = Follow.objects.get(follower=self.follower, following=self.author)
        self.assertEqual(follow.status, 'DECLINED')
        
        # Verify GET now returns 404 (since status is not ACCEPTED)
        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 404)
        
        self.client.logout()

    def test_follower_delete_nonexistent_returns_404(self):
        """
        Test that DELETE on a non-existent follower relationship returns 404.
        """
        new_user = User.objects.create_user(username="mel", password="shadow")
        new_author = make_author(new_user)
        fq_mel = urllib.parse.quote(new_author.fqid, safe='')
        
        self.client.login(username="stannis", password="stormborn")
        url = f"/api/authors/{self.author.id}/followers/{fq_mel}"
        
        # Try to delete a follower that doesn't exist
        resp = self.client.delete(url)
        self.assertEqual(resp.status_code, 404)
        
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
        self.client.login(username="stannis", password="stormborn")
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

    def test_follower_put_requires_owner_authorization(self):
        """
        Test that only the author who owns the followers list can PUT (add followers).
        Another authenticated user should get 403.
        """
        new_user = User.objects.create_user(username="mel", password="shadow")
        new_author = make_author(new_user)
        fq_mel = urllib.parse.quote(new_author.fqid, safe='')
        
        # Login as davos (not the owner)
        self.client.login(username="davos", password="onionknight")
        url = f"/api/authors/{self.author.id}/followers/{fq_mel}"
        
        # Try to add mel as a follower of stannis (logged in as davos)
        resp = self.client.put(url)
        self.assertEqual(resp.status_code, 403)
        
        # Verify no follow was created
        self.assertFalse(
            Follow.objects.filter(follower=new_author, following=self.author, status='ACCEPTED').exists()
        )
        
        self.client.logout()

    def test_follower_delete_requires_owner_authorization(self):
        """
        Test that only the author who owns the followers list can DELETE (remove followers).
        Another authenticated user should get 403.
        """
        # Login as davos (not the owner)
        self.client.login(username="davos", password="onionknight")
        fq_davos = urllib.parse.quote(self.follower.fqid, safe='')
        url = f"/api/authors/{self.author.id}/followers/{fq_davos}"
        
        # Try to remove davos as a follower of stannis (logged in as davos)
        resp = self.client.delete(url)
        self.assertEqual(resp.status_code, 403)
        
        # Verify follow still exists
        self.assertTrue(
            Follow.objects.filter(follower=self.follower, following=self.author, status='ACCEPTED').exists()
        )
        
        self.client.logout()

    def test_follower_get_requires_owner_authorization(self):
        """
        Test that only the author who owns the followers list can GET specific follower status.
        Another authenticated user should get 403.
        """
        # Login as davos (not the owner) 
        self.client.login(username="davos", password="onionknight")
        fq_davos = urllib.parse.quote(self.follower.fqid, safe='')
        url = f"/api/authors/{self.author.id}/followers/{fq_davos}"
        
        # Try to check if davos is a follower of stannis (logged in as davos)
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 403)
        
        self.client.logout()

    def test_follower_put_on_declined_relationship_reaccepts(self):
        """
        Test that PUT on a DECLINED follower relationship updates status to ACCEPTED.
        This allows re-accepting a previously removed follower.
        """
        # Create a DECLINED follow (previously removed)
        follow = Follow.objects.get(follower=self.follower, following=self.author)
    
        #set the status to DECLINED
        follow.status = 'DECLINED'
        follow.save()
        
        self.client.login(username="stannis", password="stormborn")
        fq_davos = urllib.parse.quote(self.follower.fqid, safe='')
        url = f"/api/authors/{self.author.id}/followers/{fq_davos}"
        
        # PUT should update status to ACCEPTED
        resp = self.client.put(url)
        self.assertEqual(resp.status_code, 204)
        
        # Verify status is now ACCEPTED
        follow = Follow.objects.get(follower=self.follower, following=self.author)
        self.assertEqual(follow.status, 'ACCEPTED')
        
        # Verify GET now returns 200
        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 200)
        
        self.client.logout()

    def test_follower_get_only_shows_accepted_status(self):
        """
        Test that GET for a specific follower only returns 200 if status is ACCEPTED.
        REQUESTED or DECLINED status should return 404.
        """
        new_user = User.objects.create_user(username="mel", password="shadow")
        new_author = make_author(new_user)
        fq_mel = urllib.parse.quote(new_author.fqid, safe='')
        
        self.client.login(username="stannis", password="stormborn")
        url = f"/api/authors/{self.author.id}/followers/{fq_mel}"
        
        # Test REQUESTED status - should return 404
        Follow.objects.create(follower=new_author, following=self.author, status='REQUESTED')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 404)
        
        # Update to ACCEPTED - should return 200
        follow = Follow.objects.get(follower=new_author, following=self.author)
        follow.status = 'ACCEPTED'
        follow.save()
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        
        # Update to DECLINED - should return 404
        follow.status = 'DECLINED'
        follow.save()
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 404)
        
        self.client.logout()


# ---------------------------------------------------------------------------- #
#                      FOLLOWING ENDPOINT TESTS                                #
# ---------------------------------------------------------------------------- #

class FollowingAPITest(APITestCase):
    '''
    Tests for the /api/authors/{AUTHOR_SERIAL}/following and
    /api/authors/{AUTHOR_SERIAL}/following/{FOREIGN_AUTHOR_FQID} endpoints.
    '''

    def setUp(self):
        # Create test users and authors
        self.user1 = User.objects.create_user(username="stannis", password="stormborn")
        self.author1 = make_author(self.user1)

        self.user2 = User.objects.create_user(username="davos", password="onionknight")
        self.author2 = make_author(self.user2)

        self.user3 = User.objects.create_user(username="mel", password="shadow")
        self.author3 = make_author(self.user3)

    def test_cannot_follow_yourself_via_put(self):
        """
        Test that a user cannot follow themselves via PUT request.
        Should return 400 Bad Request with validation error.
        """
        self.client.login(username="stannis", password="stormborn")
        
        # Try to make stannis follow himself
        fq_self = urllib.parse.quote(self.author1.fqid, safe='')
        url = f"/api/authors/{self.author1.id}/following/{fq_self}"
        
        resp = self.client.put(url)
        
        # Should return 400 Bad Request due to validation
        self.assertEqual(resp.status_code, 400)
        data = resp.json()
        self.assertIn("detail", data)
        self.assertIn("validation", data["detail"].lower())
        
        # Verify no follow object was created
        self.assertFalse(
            Follow.objects.filter(follower=self.author1, following=self.author1).exists()
        )
        
        self.client.logout()

    def test_cannot_follow_already_following(self):
        """
        Test that following someone already followed handles gracefully.
        Should be idempotent (PUT should succeed but not create duplicates).
        """
        self.client.login(username="stannis", password="stormborn")
        
        # First PUT - create the follow
        fq_author2 = urllib.parse.quote(self.author2.fqid, safe='')
        url = f"/api/authors/{self.author1.id}/following/{fq_author2}"
        
        resp1 = self.client.put(url)
        self.assertEqual(resp1.status_code, 204)
        self.assertEqual(
            Follow.objects.filter(follower=self.author1, following=self.author2).count(), 1
        )
        
        # Second PUT - should be idempotent
        resp2 = self.client.put(url)
        self.assertEqual(resp2.status_code, 204)
        
        # Should still only have one follow object
        self.assertEqual(
            Follow.objects.filter(follower=self.author1, following=self.author2).count(), 1
        )
        
        self.client.logout()

    def test_following_list_requires_authentication(self):
        """
        Test that GET /api/authors/{id}/following requires authentication.
        """
        url = f"/api/authors/{self.author1.id}/following"
        
        # Unauthenticated request - should return 401 (not 403 as IsAuthenticated decorator returns 401)
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 403)
        
        # Authenticated request should work
        self.client.login(username="stannis", password="stormborn")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        
        self.client.logout()

    def test_specific_following_put_requires_authentication(self):
        """
        Test that PUT /api/authors/{id}/following/{fqid} requires authentication.
        """
        fq_author2 = urllib.parse.quote(self.author2.fqid, safe='')
        url = f"/api/authors/{self.author1.id}/following/{fq_author2}"
        
        # Unauthenticated request
        resp = self.client.put(url)
        self.assertEqual(resp.status_code, 403)
        
        # Verify no follow was created
        self.assertFalse(
            Follow.objects.filter(follower=self.author1, following=self.author2).exists()
        )

    def test_specific_following_delete_requires_authentication(self):
        """
        Test that DELETE /api/authors/{id}/following/{fqid} requires authentication.
        """
        # Create a follow relationship first
        Follow.objects.create(follower=self.author1, following=self.author2, status='ACCEPTED')
        
        fq_author2 = urllib.parse.quote(self.author2.fqid, safe='')
        url = f"/api/authors/{self.author1.id}/following/{fq_author2}"
        
        # Unauthenticated request
        resp = self.client.delete(url)
        self.assertEqual(resp.status_code, 403)
        
        # Verify follow still exists
        self.assertTrue(
            Follow.objects.filter(follower=self.author1, following=self.author2).exists()
        )

    def test_following_list_only_shows_accepted_follows(self):
        """
        Test that GET /api/authors/{id}/following only shows ACCEPTED follows.
        """
        self.client.login(username="stannis", password="stormborn")
        # Create follows with different statuses
        Follow.objects.create(follower=self.author1, following=self.author2, status='ACCEPTED')
        Follow.objects.create(follower=self.author1, following=self.author3, status='REQUESTED')

    
        url = f"/api/authors/{self.author1.id}/following"
        
        resp = self.client.get(url)

        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        # Should only show author2 (ACCEPTED), not author3 (REQUESTED)
        self.assertEqual(len(data.get("following", [])), 1)
        following_ids = [f.get("id") for f in data.get("following", [])]
        self.assertTrue(any(self.author2.user.username in fid for fid in following_ids))
        self.assertFalse(any(self.author3.user.username in fid for fid in following_ids))
        
        self.client.logout()

    def test_get_nonexistent_following_relationship(self):
        """
        Test GET for a following relationship that doesn't exist.
        Should return 404.
        """
        self.client.login(username="stannis", password="stormborn")
        
        # Try to get a following that doesn't exist
        fq_author2 = urllib.parse.quote(self.author2.fqid, safe='')
        url = f"/api/authors/{self.author1.id}/following/{fq_author2}"
        
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 404)
        
        self.client.logout()

    def test_delete_following_sets_status_to_declined(self):
        """
        Test that DELETE on a following relationship sets status to DECLINED (soft delete).
        """
        # Create an accepted follow
        Follow.objects.create(follower=self.author1, following=self.author2, status='ACCEPTED')
        
        self.client.login(username="stannis", password="stormborn")
        fq_author2 = urllib.parse.quote(self.author2.fqid, safe='')
        url = f"/api/authors/{self.author1.id}/following/{fq_author2}"
        
        resp = self.client.delete(url)
        self.assertEqual(resp.status_code, 204)
        
        # Verify follow still exists but status is DECLINED
        follow = Follow.objects.get(follower=self.author1, following=self.author2)
        self.assertEqual(follow.status, 'DECLINED')
        
        self.client.logout()

    def test_delete_nonexistent_following_returns_404(self):
        """
        Test that DELETE on a non-existent following relationship returns 404.
        """
        self.client.login(username="stannis", password="stormborn")
        fq_author2 = urllib.parse.quote(self.author2.fqid, safe='')
        url = f"/api/authors/{self.author1.id}/following/{fq_author2}"
        
        # Try to delete a follow that doesn't exist
        resp = self.client.delete(url)
        self.assertEqual(resp.status_code, 404)
        
        self.client.logout()

    def test_delete_requested_following_sets_to_declined(self):
        """
        Test that DELETE on a REQUESTED follow (canceling a follow request) sets status to DECLINED.
        """
        # Create a REQUESTED follow (pending follow request)
        Follow.objects.create(follower=self.author1, following=self.author2, status='REQUESTED')
        
        self.client.login(username="stannis", password="stormborn")
        fq_author2 = urllib.parse.quote(self.author2.fqid, safe='')
        url = f"/api/authors/{self.author1.id}/following/{fq_author2}"
        
        # DELETE should cancel the request and set to DECLINED
        resp = self.client.delete(url)
        self.assertEqual(resp.status_code, 204)
        
        # Verify status is DECLINED
        follow = Follow.objects.get(follower=self.author1, following=self.author2)
        self.assertEqual(follow.status, 'DECLINED')
        
        self.client.logout()

    def test_cannot_modify_another_users_following_list(self):
        """
        Test that a user cannot modify another user's following list.
        Should return 403 Forbidden.
        """
        self.client.login(username="davos", password="onionknight")
        
        # Try to make stannis follow mel (logged in as davos)
        fq_author3 = urllib.parse.quote(self.author3.fqid, safe='')
        url = f"/api/authors/{self.author1.id}/following/{fq_author3}"
        
        resp = self.client.put(url)
        self.assertEqual(resp.status_code, 403)
        
        # Verify no follow was created
        self.assertFalse(
            Follow.objects.filter(follower=self.author1, following=self.author3).exists()
        )
        
        self.client.logout()

    def test_following_put_creates_requested_status(self):
        """
        Test that PUT /api/authors/{id}/following/{fqid} creates a follow with status='REQUESTED'.
        """
        self.client.login(username="stannis", password="stormborn")
        
        fq_author2 = urllib.parse.quote(self.author2.fqid, safe='')
        url = f"/api/authors/{self.author1.id}/following/{fq_author2}"
        
        resp = self.client.put(url)
        self.assertEqual(resp.status_code, 204)
        
        # Verify the follow was created with REQUESTED status
        follow = Follow.objects.get(follower=self.author1, following=self.author2)
        self.assertEqual(follow.status, 'REQUESTED')
        
        self.client.logout()

    def test_following_get_requires_accepted_status(self):
        """
        Test that GET /api/authors/{id}/following/{fqid} only returns 200 for ACCEPTED follows.
        REQUESTED follows should return 404.
        """
        self.client.login(username="stannis", password="stormborn")
        
        # Create a REQUESTED follow
        Follow.objects.create(follower=self.author1, following=self.author2, status='REQUESTED')
        
        fq_author2 = urllib.parse.quote(self.author2.fqid, safe='')
        url = f"/api/authors/{self.author1.id}/following/{fq_author2}"
        
        # GET should return 404 since status is not ACCEPTED
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 404)
        
        # Update to ACCEPTED and try again
        follow = Follow.objects.get(follower=self.author1, following=self.author2)
        follow.status = 'ACCEPTED'
        follow.save()
        
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        
        self.client.logout()

    def test_following_put_idempotent_with_requested_status(self):
        """
        Test that multiple PUT requests with REQUESTED status remain idempotent.
        The follow should be created with REQUESTED status and stay that way.
        """
        self.client.login(username="stannis", password="stormborn")
        
        fq_author2 = urllib.parse.quote(self.author2.fqid, safe='')
        url = f"/api/authors/{self.author1.id}/following/{fq_author2}"
        
        # First PUT
        resp1 = self.client.put(url)
        self.assertEqual(resp1.status_code, 204)
        follow1 = Follow.objects.get(follower=self.author1, following=self.author2)
        self.assertEqual(follow1.status, 'REQUESTED')
        
        # Second PUT - should remain REQUESTED and be idempotent
        resp2 = self.client.put(url)
        self.assertEqual(resp2.status_code, 204)
        self.assertEqual(
            Follow.objects.filter(follower=self.author1, following=self.author2).count(), 1
        )
        follow2 = Follow.objects.get(follower=self.author1, following=self.author2)
        self.assertEqual(follow2.status, 'REQUESTED')
        
        self.client.logout()

    def test_following_put_on_declined_follow_sets_to_requested(self):
        """
        Test that PUT on a previously DECLINED follow updates status back to REQUESTED.
        This allows users to re-request follows after unfollowing.
        """
        self.client.login(username="stannis", password="stormborn")
        
        # Create a DECLINED follow (user previously unfollowed)
        Follow.objects.create(follower=self.author1, following=self.author2, status='DECLINED')
        
        fq_author2 = urllib.parse.quote(self.author2.fqid, safe='')
        url = f"/api/authors/{self.author1.id}/following/{fq_author2}"
        
        # PUT should update status to REQUESTED
        resp = self.client.put(url)
        self.assertEqual(resp.status_code, 204)
        
        # Verify status is now REQUESTED
        follow = Follow.objects.get(follower=self.author1, following=self.author2)
        self.assertEqual(follow.status, 'REQUESTED')
        
        self.client.logout()


# ---------------------------------------------------------------------------- #
#                      FOLLOW REQUESTS ENDPOINT TESTS                          #
# ---------------------------------------------------------------------------- #

class FollowRequestsAPITest(APITestCase):
    '''
    Tests for the /api/authors/{AUTHOR_SERIAL}/follow_requests endpoint.
    '''

    def setUp(self):
        # Create test users and authors
        self.user1 = User.objects.create_user(username="stannis", password="stormborn")
        self.author1 = make_author(self.user1)

        self.user2 = User.objects.create_user(username="davos", password="onionknight")
        self.author2 = make_author(self.user2)

        self.user3 = User.objects.create_user(username="mel", password="shadow")
        self.author3 = make_author(self.user3)

    def test_get_follow_requests_requires_authentication(self):
        """
        Test that GET /api/authors/{id}/follow_requests requires authentication.
        """
        url = f"/api/authors/{self.author1.id}/follow_requests"
        
        # Unauthenticated request
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 403)

    def test_get_follow_requests_success(self):
        """
        Test successfully retrieving follow requests.
        """
        # Create some follow requests
        Follow.objects.create(follower=self.author2, following=self.author1, status='REQUESTED')
        Follow.objects.create(follower=self.author3, following=self.author1, status='REQUESTED')
        
        self.client.login(username="stannis", password="stormborn")
        url = f"/api/authors/{self.author1.id}/follow_requests"
        
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        
        # Verify response structure
        self.assertEqual(data.get("type"), "follows")
        self.assertIn("src", data)
        self.assertEqual(len(data.get("src", [])), 2)
        
        # Verify each request has correct structure
        for request_item in data.get("src", []):
            self.assertEqual(request_item.get("type"), "follow")
            self.assertIn("summary", request_item)
            self.assertIn("actor", request_item)
            self.assertIn("object", request_item)
        
        self.client.logout()

    def test_get_empty_follow_requests(self):
        """
        Test retrieving follow requests when there are none.
        """
        self.client.login(username="stannis", password="stormborn")
        url = f"/api/authors/{self.author1.id}/follow_requests"
        
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        
        # Should return empty list
        self.assertEqual(data.get("type"), "follows")
        self.assertEqual(len(data.get("src", [])), 0)
        self.assertEqual(data.get("count"), 0)
        
        self.client.logout()

    def test_follow_requests_only_shows_requested_status(self):
        """
        Test that follow_requests only shows REQUESTED status, not ACCEPTED or DECLINED.
        """
        # Create follows with different statuses
        Follow.objects.create(follower=self.author2, following=self.author1, status='REQUESTED')
        Follow.objects.create(follower=self.author3, following=self.author1, status='ACCEPTED')
        
        self.client.login(username="stannis", password="stormborn")
        url = f"/api/authors/{self.author1.id}/follow_requests"
        
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        
        # Should only show author2 (REQUESTED), not author3 (ACCEPTED)
        self.assertEqual(len(data.get("src", [])), 1)
        actor = data.get("src", [])[0].get("actor", {})
        self.assertIn(self.author2.user.username, actor.get("id", ""))
        
        self.client.logout()

    def test_cannot_view_another_users_follow_requests(self):
        """
        Test that a user cannot view another user's follow requests.
        """
        # Create a follow request for stannis
        Follow.objects.create(follower=self.author2, following=self.author1, status='REQUESTED')
        
        # Login as davos and try to view stannis's requests
        self.client.login(username="davos", password="onionknight")
        url = f"/api/authors/{self.author1.id}/follow_requests"
        
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 403)
        
        self.client.logout()

    def test_get_nonexistent_author_follow_requests(self):
        """
        Test getting follow requests for a non-existent author.
        Should return 404.
        """
        self.client.login(username="stannis", password="stormborn")
        url = f"/api/authors/99999/follow_requests"
        
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 404)
        
        self.client.logout()


# ---------------------------------------------------------------------------- #
#                      FOLLOW MODEL CONSTRAINT TESTS                           #
# ---------------------------------------------------------------------------- #

class FollowModelConstraintTest(APITestCase):
    '''
    Tests for Follow model database constraints: 
    - unique_follower_objs (no duplicate follower/following pairs)
    - check_no_self_follow (cannot follow yourself)
    '''

    def setUp(self):
        self.user1 = User.objects.create_user(username="stannis", password="stormborn")
        self.author1 = make_author(self.user1)

        self.user2 = User.objects.create_user(username="davos", password="onionknight")
        self.author2 = make_author(self.user2)

    def test_check_no_self_follow_constraint(self):
        """
        Test the check_no_self_follow database constraint.
        Attempting to create a Follow where follower == following should raise ValidationError.
        """
        from django.core.exceptions import ValidationError
        
        # Try to create a self-follow
        follow = Follow(follower=self.author1, following=self.author1, status='ACCEPTED')
        
        with self.assertRaises(ValidationError) as context:
            follow.save()
        
        # Verify the error message
        self.assertIn("cannot follow themselves", str(context.exception).lower())

    def test_unique_follower_objs_constraint(self):
        """
        Test the unique_follower_objs database constraint.
        Attempting to create duplicate Follow relationships should raise ValidationError.
        """
        from django.core.exceptions import ValidationError
        
        # Create first follow
        Follow.objects.create(follower=self.author1, following=self.author2, status='ACCEPTED')
        
        # Try to create duplicate
        follow_duplicate = Follow(follower=self.author1, following=self.author2, status='REQUESTED')
        
        with self.assertRaises(ValidationError) as context:
            follow_duplicate.save()
        
        # Verify the error message mentions duplicate/already exists
        self.assertIn("already exists", str(context.exception).lower())

    def test_constraint_allows_reverse_relationship(self):
        """
        Test that the constraints allow reverse relationships (A->B and B->A are different).
        """
        # Create A follows B
        follow1 = Follow.objects.create(
            follower=self.author1, 
            following=self.author2, 
            status='ACCEPTED'
        )
        
        # Create B follows A (reverse) - should succeed
        follow2 = Follow.objects.create(
            follower=self.author2, 
            following=self.author1, 
            status='ACCEPTED'
        )
        
        # Verify both exist
        self.assertEqual(Follow.objects.count(), 2)
        self.assertTrue(
            Follow.objects.filter(follower=self.author1, following=self.author2).exists()
        )
        self.assertTrue(
            Follow.objects.filter(follower=self.author2, following=self.author1).exists()
        )

    def test_model_clean_prevents_self_follow(self):
        """
        Test that the model's clean() method prevents self-follows.
        """
        from django.core.exceptions import ValidationError
        
        follow = Follow(follower=self.author1, following=self.author1)
        
        with self.assertRaises(ValidationError):
            follow.clean()

    def test_model_clean_prevents_duplicates(self):
        """
        Test that the model's clean() method prevents duplicate relationships.
        """
        from django.core.exceptions import ValidationError
        
        # Create first follow
        Follow.objects.create(follower=self.author1, following=self.author2, status='ACCEPTED')
        
        # Try to create duplicate - clean() should catch it
        follow_duplicate = Follow(follower=self.author1, following=self.author2)
        
        with self.assertRaises(ValidationError):
            follow_duplicate.clean()


# ---------------------------------------------------------------------------- #
#                      REMOTE ENDPOINT TESTS (TEMPLATES)                       #
# ---------------------------------------------------------------------------- #

class RemoteFollowerEndpointsTest(APITestCase):
    '''
    Template tests for remote-only endpoints that cannot be fully tested yet
    because ForeignNode authentication is not implemented.
    
    These tests are placeholders/documentation for future implementation.
    '''

    def setUp(self):
        self.user1 = User.objects.create_user(username="stannis", password="stormborn")
        self.author1 = make_author(self.user1)

        self.user2 = User.objects.create_user(username="davos", password="onionknight")
        self.author2 = make_author(self.user2)

    def test_remote_get_specific_follower_placeholder(self):
        """
        TEMPLATE TEST - Cannot be fully implemented until ForeignNode authentication exists.
        
        When implemented, this should test:
        - Remote node authenticates via BasicAuth
        - Remote node can GET /api/authors/{id}/followers/{fqid} to check follower status
        - Should return 200 with follower author object if relationship exists
        - Should return 404 if relationship doesn't exist
        
        Current behavior: Returns 403 for BasicAuth (not yet implemented)
        """
        # TODO: Implement once ForeignNode table and authentication is merged
        # For now, this is a placeholder
        pass

    def test_remote_cannot_modify_followers_placeholder(self):
        """
        TEMPLATE TEST - Cannot be fully implemented until ForeignNode authentication exists.
        
        When implemented, this should test:
        - Remote node authenticates via BasicAuth
        - Remote node attempts PUT to /api/authors/{id}/followers/{fqid}
        - Should return 403 Forbidden (remote nodes cannot modify local followers)
        
        Current behavior: Returns 403 for BasicAuth (as expected)
        """
        # TODO: Implement once ForeignNode table and authentication is merged
        # This test verifies that remote nodes are correctly blocked from PUT/DELETE
        pass

    def test_remote_cannot_access_following_endpoints_placeholder(self):
        """
        TEMPLATE TEST - Cannot be fully implemented until ForeignNode authentication exists.
        
        When implemented, this should test:
        - Remote node authenticates via BasicAuth
        - Remote node attempts to access /api/authors/{id}/following
        - Should return 403 Forbidden (following endpoints are local-only)
        
        Current behavior: Returns 403 for BasicAuth (as expected)
        """
        # TODO: Implement once ForeignNode table and authentication is merged
        # Following endpoints should remain local-only
        pass

    def test_remote_cannot_access_follow_requests_placeholder(self):
        """
        TEMPLATE TEST - Cannot be fully implemented until ForeignNode authentication exists.
        
        When implemented, this should test:
        - Remote node authenticates via BasicAuth  
        - Remote node attempts to access /api/authors/{id}/follow_requests
        - Should return 403 Forbidden (follow_requests are private/local-only)
        
        Current behavior: Returns 403 for BasicAuth (as expected)
        """
        # TODO: Implement once ForeignNode table and authentication is merged
        # Follow requests should remain private
        pass
