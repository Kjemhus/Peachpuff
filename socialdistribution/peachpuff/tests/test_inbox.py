from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from peachpuff.models import Author, Entry, ForeignNode
from .helpers import make_author, get_test_base_url, basic_auth


class InboxEntryAPITests(APITestCase):
    """
    API endpoints:
        POST /api/authors/{author_id}/inbox
    """
    def setUp(self):
        # Create local author who will receive inbox items
        self.user = User.objects.create_user(username="eddard", password="WinterIsComing")
        self.local_author = make_author(self.user)

        # Remote author info
        self.remote_author_payload = {
            "type": "author",
            "id": "http://winterfell-node.com/api/authors/jon_snow",
            "displayName": "Jon Snow",
            "host": "http://winterfell-node.com/api/",
            "github": "",
            "profileImage": None,
            "web": "http://winterfell-node.com/authors/jon_snow",
        }

        # Incoming entry payload
        self.entry_payload = {
            "type": "entry",
            "id": "http://winterfell-node.com/api/authors/jon_snow/entries/67",
            "title": "A Raven from Winterfell",
            "description": "The North Remembers",
            "contentType": "text/plain",
            "content": "Winter is coming.",
            "visibility": "PUBLIC",
            "author": self.remote_author_payload,
        }

        self.inbox_url = f"/api/authors/{self.local_author.id}/inbox"


    def test_incoming_entry_inbox_200(self):
        """
        Posting User Story 2:
            As an author, I want my node to send my entries to my remote followers
            and friends, so that remote authors following me can see them.

        API endpoints:
            POST /api/authors/{author_id}/inbox
    
        Expectation:
            200 - inbox accepts a valid remote entry from a known ForeignNode
        """

        # Create a known foreign node
        foreign_user = User.objects.create_user(
            username="winterfell",
            password="Direwolf123"
        )
        ForeignNode.objects.create(
            user=foreign_user,
            url="http://winterfell-node",
            username="winterfell",
            password="Direwolf123"
        )

        # Send POST request to the inbox
        response = self.client.post(
            self.inbox_url, 
            self.entry_payload, 
            format="json", 
            **basic_auth("winterfell", "Direwolf123"),
        )
        self.assertEqual(response.status_code, 200)

        # Ensure our DB now has a copy of the remote author
        remote_author = Author.objects.filter(display_name="Jon Snow", user__isnull=True).first()
        self.assertIsNotNone(remote_author)

        # Ensure our DB now has a copy of the remote entry
        entry = Entry.objects.filter(author=remote_author).first()
        self.assertIsNotNone(entry)
        self.assertEqual(entry.title, "A Raven from Winterfell")
        self.assertEqual(entry.description, "The North Remembers")
        self.assertEqual(entry.visibility, "PUBLIC")
        self.assertEqual(entry.content, "Winter is coming.")


