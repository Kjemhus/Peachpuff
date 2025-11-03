from rest_framework.test import APITestCase

class BaseAPITestCase(APITestCase):
    def verify_obj(self, obj, expected_obj):
        raise NotImplementedError("Must be implemented for each object")

    def verify_paginated_object_helper(self, data, expected_type, expected_count, expected_size, expected_page_number, expected_src_len, expected_objs):
        """
        validates a paginated json response. 
        verify_obj is a method that should validate each object and assert things specific to that object
        """
        self.assertEqual(data.get("type"), expected_type)
        self.assertEqual(data.get("count"), expected_count)
        self.assertEqual(data.get("size"), expected_size)
        self.assertEqual(data.get("page_number"), expected_page_number)
        self.assertEqual(len(data.get("src")), expected_src_len)

        objs = data.get("src")
        for i in range(len(objs)):
            self.verify_obj(objs[i], expected_objs[i])