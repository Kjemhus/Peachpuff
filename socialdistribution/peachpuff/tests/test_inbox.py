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


    def test_inbox_incoming_valid_entry_200(self):
        """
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


    def test_inbox_incoming_entry_update_200(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox
    
        Expectation:
            200 - entry is updated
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

        # Send initial entry
        response1 = self.client.post(
            self.inbox_url,
            self.entry_payload,
            format="json",
            **basic_auth("winterfell", "Direwolf123"),
        )
        self.assertEqual(response1.status_code, 200)

        # Fetch created entry
        remote_author = Author.objects.get(display_name="Jon Snow", user__isnull=True)
        entry = Entry.objects.get(fqid=self.entry_payload["id"])
        original_id = entry.id

        # Send updated entry
        updated_payload = self.entry_payload.copy()
        updated_payload["title"] = "Updated Raven from Winterfell"
        updated_payload["content"] = "Winter is still coming."
        updated_payload["description"] = "The North STILL Remembers"

        response2 = self.client.post(
            self.inbox_url,
            updated_payload,
            format="json",
            **basic_auth("winterfell", "Direwolf123"),
        )
        self.assertEqual(response2.status_code, 200)

        # Ensure the update applied
        entry.refresh_from_db()
        self.assertEqual(entry.title, "Updated Raven from Winterfell")
        self.assertEqual(entry.content, "Winter is still coming.")
        self.assertEqual(entry.description, "The North STILL Remembers")

        # Ensure no new entry was created
        self.assertEqual(Entry.objects.filter(fqid=self.entry_payload["id"]).count(),1)
        self.assertEqual(entry.id, original_id)


    def test_inbox_entry_missing_type_400(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox
    
        Expectation:
            400 - requests without type field are rejected
        """

        pass  


    def test_inbox_entry_invalid_data_400(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox
    
        Expectation:
            400 - requests with invalid entry fields are rejected
        """

        pass  


    def test_inbox_incoming_entry_no_auth_401(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox
    
        Expectation:
            401 - unauthenticated requests are rejected
        """

 
        pass  


    def test_inbox_invalid_credentials_401(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox
    
        Expectation:
            401 - requests from a known foreign node with the wrong username/password are rejected
        """

 
        pass 


    def test_inbox_unknown_node_403(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox
    
        Expectation:
            403 - inbox requests from an unknown foreign node are rejected
        """

 
        pass  



    def test_inbox_remote_author_no_inbox_404(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox
    
        Expectation:
            404 - remote authors do not have an inbox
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

        # Create a remote author (no associated user)
        remote_author = Author(
            display_name="White Walker",
            host="http://beyond-the-wall/api/",
            web="http://beyond-the-wall/authors/night_king",
            profile_image=""
        )
        remote_author.save(base_url="http://beyond-the-wall")
        remote_author_inbox_url = f"/api/authors/{remote_author.id}/inbox"

        # Send POST request to the inbox
        response = self.client.post(
            remote_author_inbox_url, 
            self.entry_payload, 
            format="json", 
            **basic_auth("winterfell", "Direwolf123"),
        )
        self.assertEqual(response.status_code, 404)

        # Ensure our DB did not create an entry for this entry
        self.assertFalse(Entry.objects.filter(author=remote_author).exists())

