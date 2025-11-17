from .helpers import get_test_base_url, make_author
from rest_framework.test import APITestCase, APIClient
from django.contrib.auth.models import User
from ..models import ForeignNode

import base64


class AddNodeAPiTests(APITestCase):
    def setUp(self):
        # Create several test authors
        author_names = [
            "jon",
            "joffrey",
            "daenerys",
            "arya",
        ]
        node_names = [
            "sansa",
            "cersei",
            "khal",
            "tyrion",
            "margaery",
            "hodor",
        ]
        self.nodes = {}
        for name in author_names:
            user = User.objects.create_user(username=name, password="supersecurepassword")
            make_author(user)

        for name in node_names:
            user = User.objects.create_user(username=name, password="test")
            url=f"http://{name}.example.com"
            self.nodes[name]=url
            ForeignNode.objects.create(
                    url=url,
                    username=name,
                    password="nodepass",
                    user=user
            )

        self.url = f"/api/nodes"
        self.client = APIClient()
        self.nodeURL = 'http://127.0.0.1:8000'

        return super().setUp()

    def del_with_basic_auth(self, param, username, password):
        credentials = f"{username}:{password}"
        encoded = base64.b64encode(credentials.encode()).decode()
        url = f"{self.url}?url={param}"
        return self.client.delete(url, HTTP_AUTHORIZATION=f"Basic {encoded}")
    
    def test_add_invalid_user(self):
        # test jon
        payload = {
            "url": "http://127.0.0.1:8000",
            "username": "jon",
            "password": "test"
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, 400)

        # test joffrey
        payload = {
            "url": "http://127.0.0.1:8000",
            "username": "joffrey",
            "password": "test"
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, 400)

    def test_add_same_url(self):
        payload = {
            "url": "http://127.0.0.1:5000",
            "username": "helena",
            "password": "test"
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, 201)

        # test stephen
        payload = {
            "url": "http://127.0.0.1:5000",
            "username": "stephen",
            "password": "test"
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, 400)

    def test_add_valid_user(self):
        # test helena
        payload = {
            "url": "http://127.0.0.1:5000",
            "username": "helena",
            "password": "test"
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, 201)

        # test stephen
        payload = {
            "url": "http://127.0.0.1:8000",
            "username": "stephen",
            "password": "test"
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, 201)


    def test_add_missing_fields(self):
        # should have url, username, password
       
        # omit username
        payload = {
            "url": "http://127.0.0.1:5000",
            "password": "test"
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, 400)

        # omit password
        payload = {
            "url": "http://127.0.0.1:5000",
            "username": "helena",
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, 400)

        # omit url
        payload = {
            "username": "helena",
            "password": "test"
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, 400)


    def test_add_too_many_fields(self):
        # should still work if there is an extra field
        payload = {
            "url": "http://127.0.0.1:5000",
            "username": "helena",
            "password": "test",
            "bad thingy": "abcdef"
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, 201)
    
    def test_delete_no_credentials(self):
        node_url = "http://jon.example.com"
        url = f"{self.url}?url={node_url}"
        response = self.client.delete(url)
        self.assertEqual(response.status_code, 401)

    def test_delete_credentials_dont_match_url(self):
        # in the case that user is allowed, but the specific url does not match user
        # should be 403
        response = self.del_with_basic_auth(self.nodes['cersei'], 'sansa', 'test')
        self.assertEqual(response.status_code, 403)

    def test_delete_invalid_credentials(self):
        # should be 401
        response = self.del_with_basic_auth(self.nodes['sansa'], 'sansa', 'bad test')
        self.assertEqual(response.status_code, 401)

    def test_delete_invalid_url(self):
        # should be 400
        response = self.del_with_basic_auth("badurlhttp://", 'sansa', 'test')
        self.assertEqual(response.status_code, 400)

    def test_url_not_in_db(self):
        # should be 404
        response = self.del_with_basic_auth("http://121212.com", 'sansa', 'test')
        self.assertEqual(response.status_code, 404)

    def test_delete_succes(self):
        # should be 204
        response = self.del_with_basic_auth(self.nodes['sansa'], 'sansa', 'test')
        self.assertEqual(response.status_code, 204)
