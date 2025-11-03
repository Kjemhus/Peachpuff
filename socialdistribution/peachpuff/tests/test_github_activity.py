from unittest.mock import patch
from django.utils import timezone
from peachpuff.github_activity import create_github_entries
from peachpuff.models import Entry
from django.contrib.auth.models import User
from rest_framework.test import APITestCase, APIRequestFactory
from peachpuff.tests.helpers import make_author

# The following tests were written with completion assistance from Microsoft, Copilot, 2025-11-03

class GitHubActivityTests(APITestCase):
    def setUp(self):
        # Create primary author
        self.factory = APIRequestFactory()
        self.user = User.objects.create_user(username="bran", password="ThreeEyedRaven")
        self.author = make_author(self.user, github_url="https://github.com/bran")

        # Fake GET request so create_github_entries can build correct FQIDs
        self.request = self.factory.get("/")
        self.request.user = self.user

    @patch("peachpuff.github_activity.fetch_github_events")
    def test_github_activity_creates_entries(self, mock_fetch):
        """
        Identity User Story 4:
            As an author, I want to my (new, public) GitHub activity to be automatically turned into
            public entries, so everyone can see my GitHub activity too.
    
        Expectation:
          - A new PUBLIC entry is created with the proper content
          - Calling again does NOT create a duplicate (last event tracked)
        """

        # Fake one GitHub PushEvent response
        mock_fetch.return_value = [
            {
                "id": "12345",
                "type": "PushEvent",
                "repo": {"name": "bran/tree-vision"},
                "created_at": timezone.now().isoformat(),
            }
        ]

        # Initial call should create one entry for the corresponding GitHub event
        created = create_github_entries(self.author, self.request)
        self.assertEqual(created, 1)

        entries = Entry.objects.filter(author=self.author)
        self.assertEqual(entries.count(), 1)

        # Ensure the entry matches the expected automatic formatting
        entry = entries.first()
        self.assertEqual(entry.title, "GitHub Activity")
        self.assertEqual(entry.visibility, "PUBLIC")
        self.assertIn("pushed code", entry.content)

        # Ensure an additional call does not create another entry for the same GitHub event
        created_again = create_github_entries(self.author, self.request)
        self.assertEqual(created_again, 0)
        self.assertEqual(Entry.objects.filter(author=self.author).count(), 1)

        # Confirm the author is correctly tracking the latest GitHub event that it knows about
        self.author.refresh_from_db()
        self.assertEqual(self.author.github_last_event_id, "12345")

    @patch("peachpuff.github_activity.fetch_github_events")
    def test_no_github_events(self, mock_fetch):
        """
        Identity User Story 4:
            As an author, I want to my (new, public) GitHub activity to be automatically turned into
            public entries, so everyone can see my GitHub activity too.
    
        Expectation:
          - If there are no GitHub events returned from the API call, then no entries should be created
        """

        # Fake empty GitHub response
        mock_fetch.return_value = []

        # Initial call should not create any entries
        created = create_github_entries(self.author, self.request)
        self.assertEqual(created, 0)

        entries = Entry.objects.filter(author=self.author)
        self.assertEqual(entries.count(), 0)
