from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from peachpuff.models import Author, Entry
from .helpers import make_author, get_test_base_url


class AuthorAPITests(APITestCase):
    """
    API endpoints:
        GET /api/authors/{author_id}
        PUT /api/authors/{author_id}
    """
    def setUp(self):
        # Create primary author
        self.user1 = User.objects.create_user(username="eddard", password="WinterIsComing")
        self.author1 = make_author(self.user1)

        # Create secondary author
        self.user2 = User.objects.create_user(username="jonsnow", password="KingInTheNorth")
        self.author2 = make_author(self.user2)

        base_url = get_test_base_url()

        # Create an entry from the primary author
        self.entry = Entry(
            author=self.author1,
            title="Dear Winterfell",
            description="A message from the Hand of the King",
            content_type="text/plain",
            content="Greetings from King's Landing!",
        )
        self.entry.save(base_url=base_url)

        self.url = f"/api/authors/{self.author1.id}"
        self.entry_url = f"/api/authors/{self.author1.id}/entries/{self.entry.id}"

    def test_author_consistent(self):
        """
        Identity User Story 1:
            As an author, I want a consistent identity per node, so that URLs to me/my entries are
            predictable and don't stop working.

        API endpoints:
            GET /api/authors/{author_id}
            PUT /api/authors/{author_id}
    
        Expectation:
            200 - author and entry URLs do not change after profile edits.
        """
        self.client.login(username="eddard", password="WinterIsComing")

        # Get initial author data before any updates
        original_author = self.client.get(self.url).json()
        original_entry = self.client.get(self.entry_url).json()

        # Edit authors public fields
        edit_request = {
            "type": "author",
            "displayName": "Ned Stark",
            "github": "https://github.com/stark",
        }
        self.client.put(self.url, edit_request, format="json")

        # Get updated author data
        updated_author = self.client.get(self.url).json()
        updated_entry = self.client.get(self.entry_url).json()

        # Ensure the authors URLs did not change
        self.assertEqual(original_author["id"], updated_author["id"])      # Format: "http://<node>/api/authors/<author_id>"
        self.assertEqual(original_author["host"], updated_author["host"])  # Format: "http://<node>/api/"
        self.assertEqual(original_author["web"], updated_author["web"])    # Format: "http://<node>/authors/<author_id>"

        # Ensure the URL to the author's existing entry did not change
        self.assertEqual(original_entry["id"], updated_entry["id"])        # Format: "http://<node>/api/authors/<author_id>/entries/entry_id>"
        self.assertEqual(original_entry["web"], updated_entry["web"])      # Format: "http://<node>/authors/<author_id>/entries/<entry_id>"

    def test_author_not_found(self):
        """
        Identity User Story 1:
            As an author, I want a consistent identity per node, so that URLs to me/my entries are
            predictable and don't stop working.

        API endpoints:
            GET /api/authors/{author_id}
    
        Expectation:
            404 - when requesting a profile that does not exist
        """
        self.client.login(username="eddard", password="WinterIsComing")

        invalid_author_url = "/api/authors/999999"

        response = self.client.get(invalid_author_url)
        self.assertEqual(response.status_code, 404)

    def test_profile_accessibility(self):
        """
        Identity User Story 3:
            As an author, I want a public page with my profile information, so that I can link
            people to it.

        API endpoints:
            GET /api/authors/{author_id}
    
        Expectation:
            200 - for authenticated user
        """

        # NOTE: We don't require authentication for GET /api/authors/{author_id} anymore
        # # Send GET request without authentication
        # response = self.client.get(self.url)
        # self.assertEqual(response.status_code, 403)

        # Send GET request with authentication
        self.client.login(username="eddard", password="WinterIsComing")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_profile_json(self):
        """
        Identity User Story 3:
            As an author, I want a public page with my profile information, so that I can link
            people to it.

        API endpoints:
            GET /api/authors/{author_id}
    
        Expectation:
            200 - returns only public profile fields with their correct values
        """

        # NOTE: We don't require authentication for GET /api/authors/{author_id} anymore
        # # Send GET request without authentication
        # response = self.client.get(self.url)
        # self.assertEqual(response.status_code, 403)

        # Send GET request with authentication
        self.client.login(username="eddard", password="WinterIsComing")
        response = self.client.get(self.url)
        data = response.json()

        # Ensure the response contains all expected fields, and contains no additional fields
        expected_keys = {"type", "id", "host", "displayName", "github", "profileImage", "web"}
        self.assertEqual(set(data.keys()), expected_keys)

        # Ensure the public fields return their expected values
        self.assertEqual(data["type"], "author")
        self.assertIn(self.user1.username, data["id"])
        self.assertEqual(data["displayName"], self.author1.display_name)
        self.assertEqual(data["github"], self.author1.github_url)

    def test_author_edit_own_profile(self):
        """
        Identity User Story 6:
            As an author, I want to be able to edit my profile: name, description, picture, and GitHub.

        API endpoints:
            PUT /api/authors/{author_id}
    
        Expectation:
            200 - authenticated user can edit their own profile fields
        """
        self.client.login(username="eddard", password="WinterIsComing")

        edit_request = {
            "type": "author",
            "displayName": "Warden of the North",
            "github": "https://github.com/bytewalker",
        }

        # Send PUT request
        response = self.client.put(self.url, edit_request, format="json")
        self.assertEqual(response.status_code, 200)

        # Verify the author's profile was updated
        updated_author = Author.objects.get(user__username="eddard")
        self.assertEqual(updated_author.display_name, "Warden of the North")
        self.assertEqual(updated_author.github_url, "https://github.com/bytewalker")

    def test_author_edit_protected_fields(self):
        """
        Identity User Story 6:
            As an author, I want to be able to edit my profile: name, description, picture, and GitHub.

        API endpoints:
            PUT /api/authors/{author_id}
    
        Expectation:
            400 - authenticated user cannot edit read-only fields (id, user, is_admin)
        """
        self.client.login(username="eddard", password="WinterIsComing")

        edit_request = {
            "type": "author",
            "id": "lannister",
            "user": "lannister",
            "is_admin": "True",
        }

        # Send PUT request
        response = self.client.put(self.url, edit_request, format="json")
        self.assertEqual(response.status_code, 400)

        # Verify the author's read-only fields are unchanged
        updated_author = Author.objects.get(user__username="eddard")
        self.assertEqual(updated_author.user.username, "eddard")
        self.assertEqual(updated_author.is_admin, False)

    def test_author_edit_other_profile(self):
        """
        Identity User Story 6:
            As an author, I want to be able to edit my profile: name, description, picture, and GitHub.

        API endpoints:
            PUT /api/authors/{author_id}
    
        Expectation:
            403 - an author cannot edit another author's profile
        """
        self.client.login(username="jonsnow", password="KingInTheNorth")

        original_display_name = Author.objects.get(user__username="eddard").display_name

        edit_request = {
            "type": "author",
            "displayName": "Not Ned",
        }

        # Send PUT request
        response = self.client.put(self.url, edit_request, format="json")
        self.assertEqual(response.status_code, 403)

        # Verify the author's profile was not updated
        updated_author = Author.objects.get(user__username="eddard")
        self.assertEqual(updated_author.display_name, original_display_name)

class AuthorListAPITests(APITestCase):
    """
    API endpoint:
        GET /api/authors/
    """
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

        self.url = f"/api/authors"

    def test_profile_list_accessibility(self):
        """
        Identity User Story 2:
            As a node admin, I want to host multiple authors on my node, so I can have a friendly
            online community.

        API endpoint:
            GET api/authors/

        Expectation:
            200 - for authenticated user
            403 - for unauthenticated user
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
        Identity User Story 2:
            As a node admin, I want to host multiple authors on my node, so I can have a friendly
            online community.

        API endpoint:
            GET api/authors/?page=5&size=5

        Expectation:
            200 - returns paginated author list
        """
        self.client.login(username="jon", password="supersecurepassword")
        
        # Send GET request with page=1 and size=5
        response = self.client.get(f"{self.url}?page={1}&size={5}")
        self.assertEqual(response.status_code, 200)
        data = response.json()

        # Ensure the response structure matches the expected formatting
        self.assertEqual(data["type"], "authors")
        self.assertIn("authors", data)
        self.assertTrue(len(data["authors"]) <= 5)

        # Ensure that each author object contains all expected fields, and contains no additional fields
        expected_keys = {"type", "id", "host", "displayName", "github", "profileImage", "web"}
        for author in data["authors"]:
            self.assertEqual(set(author.keys()), expected_keys)

    def test_author_list_invalid_params(self):
        """
        Identity User Story 2:
            As a node admin, I want to host multiple authors on my node, so I can have a friendly
            online community.

        API endpoint:
            GET api/authors/?page=one&size=medium

        Expectation:
            404 - for non-integer query params
        """
        self.client.login(username="jon", password="supersecurepassword")
        
        # Send GET request with page=one and size=medium
        response = self.client.get(f"{self.url}?page=one&size=medium")
        self.assertEqual(response.status_code, 404)

    def test_author_list_page_range(self):
        """
        Identity User Story 2:
            As a node admin, I want to host multiple authors on my node, so I can have a friendly
            online community.

        API endpoint:
            GET api/authors/?page=100&size=5

        Expectation:
            404 - for requesting non-existing page
        """
        self.client.login(username="jon", password="supersecurepassword")

        # Send GET request with page=100 and size=5
        response = self.client.get(f"{self.url}?page={100}&size={5}")
        self.assertEqual(response.status_code, 404)

    def test_author_list_multiple_pages(self):
        """
        Identity User Story 2:
            As a node admin, I want to host multiple authors on my node, so I can have a friendly
            online community.

        API endpoint:
            GET api/authors/?page=1&size=5
            GET api/authors/?page=2&size=5

        Expectation:
            200 - page 1 and page 2 should return different authors
        """
        self.client.login(username="jon", password="supersecurepassword")

        # Send two GET requests: one with page=1, and another with page=2
        response_1 = self.client.get(f"{self.url}?page={1}&size={5}").json()
        response_2 = self.client.get(f"{self.url}?page={2}&size={5}").json()

        # Ensure the two pages display different authors
        page_1_ids = {a["id"] for a in response_1["authors"]}
        page_2_ids = {a["id"] for a in response_2["authors"]}
        self.assertTrue(page_1_ids.isdisjoint(page_2_ids))
