from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from peachpuff.models import Author, Entry, ForeignNode, Like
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
        self.base_url = get_test_base_url()


        # Remote author info
        self.remote_author_payload = {
            "type": "author",
            "id": "http://winterfell-node.com/api/authors/jon_snow",
            "host": "http://winterfell-node.com/api/",
            "displayName": "Jon Snow",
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
        self.entries_url = f"/api/authors/{self.local_author.id}/entries/"

    def create_foreign_node(self, username="winterfell", password="Direwolf123", url=None):
        if url is None:
            host = (self.remote_author_payload.get("host") or "").strip()
            host = host.rstrip("/")

            if "/api" in host:
                url = host.split("/api", 1)[0].rstrip("/")
            else:
                url = host

        foreign_user = User.objects.create_user(username=username, password=password)
        ForeignNode.objects.create(
            user=foreign_user,
            url=url,
            username=username,
            password=password
        )
        assert ForeignNode.objects.filter(url=url).exists(), f"ForeignNode not created at url={url}"
        return (username, password, url)
    
    
  
    # The following tests were written with completion assistance from Microsoft, Copilot, 2025-11-17
    
    def test_inbox_incoming_valid_entry_200(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox

        Expectation:
            200 - inbox accepts a valid remote entry from a known ForeignNode
        """

        # Create a known foreign node
        foreign_user = User.objects.create_user(username="winterfell", password="Direwolf123")
        ForeignNode.objects.create(
            user=foreign_user,
            url="http://winterfell-node",
            username="winterfell",
            password="Direwolf123",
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

    # for INBOUND follow/comment/like changes
    def test_inbox_incoming_follow(self):
        # create foreign node whose URL matches the remote payload host
        # i.e. remote_author_payload['host'] is "http://winterfell-node.com/api/"
        
        foreign_user = User.objects.create_user(
            username="winterfell",
            password="Direwolf123",
        )
        fn = ForeignNode.objects.create(
            user=foreign_user,
            url="http://winterfell-node.com/api",
            username="winterfell",
            password="Direwolf123",
        )
        auth = basic_auth("winterfell", "Direwolf123")

        # follow request payload (create)
        follow_payload = {
            "type": "follow",
            "summary": "Jon Snow wants to follow Eddard Stark",
            "actor": self.remote_author_payload,
            "object": {
                "type": "author",
                "id": self.local_author.fqid,
                "displayName": self.local_author.display_name,
                "host": get_test_base_url(),
            }
        }
        follow_response = self.client.post(
            self.inbox_url,
            follow_payload,
            format="json",
            **auth,
        )
        self.assertEqual(
            follow_response.status_code, 200,
            msg=f"Follow failed, response: {follow_response.data}"
            )
       
    def test_inbox_incoming_like(self):
        base_url = get_test_base_url() + ".test"

        new_entry = Entry(
            author=self.local_author,
            title="Test entry",
            content_type="text/plain",
            content="Hello world",
            visibility="PUBLIC",
        )

        new_entry.save(base_url=base_url)

        foreign_user = User.objects.create_user(
            username="winterfell",
            password="Direwolf123",
        )
        fn = ForeignNode.objects.create(
            user=foreign_user,
            url="http://winterfell-node.com/api",
            username="winterfell",
            password="Direwolf123",
        )
           # Ensure the Entry is saved and has an fqid
        print(f"self.new_entry id: {new_entry.id}")
        print(f"self.new_entry fqid: {new_entry.fqid}")
        like_payload = {
            "type": "like",
            "author": {
                "type": "author",
                "id": "http://winterfell-node.com/api/authors/jon_snow",
                "host": "http://winterfell-node.com/api/",
                "displayName": "Jon Snow",
                "web": "http://winterfell-node.com/authors/jon_snow",
                "github": "",
                "profileImage": None
            },
            "id": "http://winterfell-node.com/api/authors/jon_snow/liked/999",
            "object": new_entry.fqid,
        }
        auth_header = basic_auth("winterfell", "Direwolf123")

        like_resp = self.client.post(
            self.inbox_url,
            like_payload,
            format="json",
            **auth_header
        )
        
        self.assertEqual(like_resp.status_code, 200)


    def test_inbox_incoming_comment(self):
        foreign_user = User.objects.create_user(
            username="winterfell",
            password="Direwolf123",
        )
        fn = ForeignNode.objects.create(
            user=foreign_user,
            url="http://winterfell-node.com/api",
            username="winterfell",
            password="Direwolf123",
        )
        comment_entry = Entry(
            author=self.local_author,
            title="Test entry",
            content_type="text/plain",
            content="Hello world",
            visibility="PUBLIC",
        )

        comment_entry.save(base_url=self.base_url)
        comment_payload = {
            "type": "comment",
            "author": {
                "type": "author",
                "id": "http://winterfell-node.com/api/authors/jon_snow",
                "host": "http://winterfell-node.com/api/",
                "displayName": "Jon Snow",
                "web": "http://winterfell-node.com/authors/jon_snow",
                "github": "",
                "profileImage": None
            },
            "comment": "The North remembers",
            "contentType": "text/plain",
            "id": "http://winterfell-node.com/api/authors/jon_snow/commented/555",
            "entry": f"{self.base_url}/api/authors/{self.local_author.id}/entries/{comment_entry.id}",
        }

        comment_resp = self.client.post(
            self.inbox_url,
            comment_payload,
            format="json",
            **basic_auth("winterfell", "Direwolf123"),
        )
        self.assertEqual(comment_resp.status_code, 200)
        
    def test_inbox_incoming_entry_update_200(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox

        Expectation:
            200 - entry is updated
        """

        # Create a known foreign node
        foreign_user = User.objects.create_user(username="winterfell", password="Direwolf123")
        ForeignNode.objects.create(
            user=foreign_user,
            url="http://winterfell-node",
            username="winterfell",
            password="Direwolf123",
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
        self.assertEqual(Entry.objects.filter(fqid=self.entry_payload["id"]).count(), 1)
        self.assertEqual(entry.id, original_id)

    def test_inbox_entry_missing_type_400(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox

        Expectation:
            400 - requests without type field are rejected
        """

        # Create a known foreign node
        foreign_user = User.objects.create_user(username="winterfell", password="Direwolf123")
        ForeignNode.objects.create(
            user=foreign_user,
            url="http://winterfell-node",
            username="winterfell",
            password="Direwolf123",
        )

        # Remove type from payload
        invalid_payload = self.entry_payload.copy()
        del invalid_payload["type"]

        # Send POST request to the inbox
        response = self.client.post(
            self.inbox_url,
            invalid_payload,
            format="json",
            **basic_auth("winterfell", "Direwolf123"),
        )
        self.assertEqual(response.status_code, 400)

    def test_inbox_entry_invalid_data_400(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox

        Expectation:
            400 - requests with invalid entry fields are rejected
        """

        # Create a known foreign node
        foreign_user = User.objects.create_user(username="winterfell", password="Direwolf123")
        ForeignNode.objects.create(
            user=foreign_user,
            url="http://winterfell-node",
            username="winterfell",
            password="Direwolf123",
        )

        # Create invalid entry payload
        invalid_payload = self.entry_payload.copy()
        del invalid_payload["title"]

        # Send POST request to the inbox
        response = self.client.post(
            self.inbox_url,
            invalid_payload,
            format="json",
            **basic_auth("winterfell", "Direwolf123"),
        )
        self.assertEqual(response.status_code, 400)

        # Ensure no entry was created in the DB
        self.assertEqual(Entry.objects.count(), 0)

    def test_inbox_entry_missing_author_400(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox

        Expectation:
            400 - inbox entry requests without author field are rejected
        """

        # Create a known foreign node
        foreign_user = User.objects.create_user(username="winterfell", password="Direwolf123")
        ForeignNode.objects.create(
            user=foreign_user,
            url="http://winterfell-node",
            username="winterfell",
            password="Direwolf123",
        )

        # Create entry payload without author
        invalid_payload = self.entry_payload.copy()
        del invalid_payload["author"]

        # Send POST request to the inbox
        response = self.client.post(
            self.inbox_url,
            invalid_payload,
            format="json",
            **basic_auth("winterfell", "Direwolf123"),
        )
        self.assertEqual(response.status_code, 400)

        # Ensure no entry was created in the DB
        self.assertEqual(Entry.objects.count(), 0)

    def test_inbox_atomic_transaction_rollback_400(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox

        Expectation:
            400 - atomic transaction will rollback author creation if entry is invalid
        """

        # Create a known foreign node
        foreign_user = User.objects.create_user(username="winterfell", password="Direwolf123")
        ForeignNode.objects.create(
            user=foreign_user,
            url="http://winterfell-node",
            username="winterfell",
            password="Direwolf123",
        )

        initial_author_count = Author.objects.count()

        # Create invalid entry payload
        invalid_payload = self.entry_payload.copy()
        del invalid_payload["title"]

        # Send POST request to the inbox
        response = self.client.post(
            self.inbox_url,
            invalid_payload,
            format="json",
            **basic_auth("winterfell", "Direwolf123"),
        )
        self.assertEqual(response.status_code, 400)

        # Ensure no author was created in the DB
        self.assertEqual(Author.objects.count(), initial_author_count)

    def test_inbox_incoming_entry_no_auth_401(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox

        Expectation:
            401 - unauthenticated requests are rejected
        """

        # Send POST request without authentication credentials to the inbox
        response = self.client.post(
            self.inbox_url,
            self.entry_payload,
            format="json",
            # **basic_auth("winterfell", "Direwolf123"),
        )
        self.assertEqual(response.status_code, 401)

        # Ensure no entry was created in the DB
        self.assertEqual(Entry.objects.count(), 0)

        # Ensure no author was created in the DB
        self.assertFalse(Author.objects.filter(user__isnull=True).exists())

    def test_inbox_invalid_credentials_401(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox

        Expectation:
            401 - requests from a known foreign node with the wrong username/password are rejected
        """

        # Create a known foreign node
        foreign_user = User.objects.create_user(username="winterfell", password="Direwolf123")
        ForeignNode.objects.create(
            user=foreign_user,
            url="http://winterfell-node",
            username="winterfell",
            password="Direwolf123",
        )

        # Send POST request with the wrong authentication credentials to the inbox
        response = self.client.post(
            self.inbox_url,
            self.entry_payload,
            format="json",
            **basic_auth("winterfell", "WrongPassword"),
        )
        self.assertEqual(response.status_code, 401)

        # Ensure no entry was created in the DB
        self.assertEqual(Entry.objects.count(), 0)

        # Ensure no author was created in the DB
        self.assertFalse(Author.objects.filter(user__isnull=True).exists())

    def test_inbox_unknown_node_403(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox

        Expectation:
            403 - inbox requests from an unknown foreign node are rejected
        """

        # Create a regular user who is not a ForeignNode
        unknown_user = User.objects.create_user(username="Rhaenyra", password="Syrax")

        # Send POST request with valid authentication credentials (but from unknown node) to the inbox
        response = self.client.post(
            self.inbox_url,
            self.entry_payload,
            format="json",
            **basic_auth("Rhaenyra", "Syrax"),
        )
        self.assertEqual(response.status_code, 403)

        # Ensure no entry was created in the database
        self.assertEqual(Entry.objects.count(), 0)

    def test_inbox_remote_author_no_inbox_404(self):
        """
        API endpoints:
            POST /api/authors/{author_id}/inbox

        Expectation:
            404 - remote authors do not have an inbox
        """

        # Create a known foreign node
        foreign_user = User.objects.create_user(username="winterfell", password="Direwolf123")
        ForeignNode.objects.create(
            user=foreign_user,
            url="http://winterfell-node",
            username="winterfell",
            password="Direwolf123",
        )

        # Create a remote author (no associated user)
        remote_author = Author(
            display_name="White Walker",
            host="http://beyond-the-wall/api/",
            web="http://beyond-the-wall/authors/night_king",
            profile_image="",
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
