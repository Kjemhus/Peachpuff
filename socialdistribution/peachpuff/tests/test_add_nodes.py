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

        # test joffrey

        pass

    def test_valid_user(self):
        # test helena

        # test stephen

        pass

    def test_missing_fields(self):
        # should have url, username, password
        
        # omit username

        # omit password

        # omit url

        pass


    def test_too_many_fields(self):
        # add field "a"

        pass
