from django.test import TestCase
from rest_framework.test import APITestCase
from peachpuff.models import Author
from django.contrib.auth.models import User

# ---------------------
# Identity User Stories
# ---------------------


# User Story 3:
# As an author, I want a public page with my profile information, so that I can link people to it.
class PublicProfileTest(APITestCase):
    def setUp(self):
        # Create a test author
        self.user = User.objects.create_user(username="jonsnow", password="KingInTheNorth")
        self.author = Author.objects.create(
            user=self.user,
            id="jonsnow",
            display_name="Jon Snow",
            github_url="https://github.com/bytewalker",
        )

        # API endpoint
        self.url = f"/api/authors/{self.author.id}/"

    def test_profile_accessibility(self):
        """
        GET: Author's public page should be accessible without login.
        """
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_profile_json(self):
        """
        GET: Author's public page should only show their public fields.
        """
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
        self.author = Author.objects.create(
            user=self.user,
            id="tyrion",
            display_name="Tyrion Lannister",
            github_url="https://github.com/devoftheking",
        )

        # Create another test author for unauthorized test
        self.user_2 = User.objects.create_user(username="arya", password="NeedleWielder")
        self.author_2 = Author.objects.create(
            user=self.user_2,
            id="arya",
            display_name="Arya Stark",
            github_url="https://github.com/facelesscoder",
        )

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
            "displayName": "Master of Coin",
        }

        # Send PUT request
        response = self.client.put(self.url, edit_request, format="json")
        self.assertEqual(response.status_code, 200)

        # Verify the author's read-only fields are unchanged
        updated_author = Author.objects.get(id="tyrion")
        self.assertEqual(updated_author.id, "tyrion")
        self.assertEqual(updated_author.user.username, "tyrion")
        self.assertEqual(updated_author.is_admin, False)

        # Verify the author's displayName was updated
        self.assertEqual(updated_author.display_name, "Master of Coin")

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
        self.assertEqual(updated_author.display_name, "Tyrion Lannister")
