from .helpers import get_test_base_url, make_author
from rest_framework.test import APITestCase
from django.contrib.auth.models import User


class AddNodeAPiTests(APITestCase):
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

        self.url = f"/api/nodes"

        return super().setUp()
    
    def test_invalid_user(self):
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

    def test_same_url(self):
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

    def test_valid_user(self):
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


    def test_missing_fields(self):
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


    def test_too_many_fields(self):
        # should still work if there is an extra field
        payload = {
            "url": "http://127.0.0.1:5000",
            "username": "helena",
            "password": "test",
            "bad thingy": "abcdef"
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, 201)

