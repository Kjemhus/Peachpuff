from django.test import TestCase, RequestFactory
from rest_framework.test import APITestCase
from peachpuff.models import Author
from django.contrib.auth.models import User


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
        self.assertIn("authors", data)
        self.assertTrue(len(data["authors"]) <= 5)

        # Ensure that each author object contains all expected fields, and contains no additional fields
        expected_keys = {"type", "id", "host", "displayName", "github", "profileImage", "web"}
        for author in data["authors"]:
            self.assertEqual(set(author.keys()), expected_keys)

    def test_author_list_invalid_params(self):
        """
        GET: Should return 400 for non-integer query params.
        """
        self.client.login(username="jon", password="supersecurepassword")
        
        # Send GET request with page=one and size=medium
        response = self.client.get(f"{self.url}?page=one&size=medium")
        self.assertEqual(response.status_code, 400)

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
        page_1_ids = {a["id"] for a in response_1["authors"]}
        page_2_ids = {a["id"] for a in response_2["authors"]}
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
