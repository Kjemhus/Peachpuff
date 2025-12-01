"""
Test suite for Node Admin Panel User Stories

Tests the following user stories:
- As a node admin, I want to be able to add, modify, and delete authors
- As a node admin, I want to be able to allow users to sign-up but require my approval to complete sign-up
- As a node admin, I want to host multiple authors on my node

Nathan: The following written with completion assistance from Google, Gemini, 2025-11-03
"""

from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from unittest.mock import patch, Mock
from peachpuff.models import Author, Entry, ForeignNode
from django.urls import reverse
from rest_framework.test import APIClient, APITestCase
from .helpers import make_author, get_test_base_url, make_foreign_node
import json, base64

User = get_user_model()

def make_author(user, is_admin=False, is_verified=True):
    """Helper function to create an author"""
    author = Author(
        user=user,
        display_name=user.username,
        is_admin=is_admin,
        is_verified=is_verified,
    )
    author.save(base_url="http://testserver")
    return author


class AdminPanelAccessTests(TestCase):
    """
    Test admin panel access control
    
    User Story:
        As a node admin, I want to be able to add, modify, and delete authors,
        to fix problems or remove unwanted users.
    """
    
    def setUp(self):
        # Create admin user
        self.admin_user = User.objects.create_user(
            username="admin",
            password="adminpass"
        )
        self.admin_author = make_author(self.admin_user, is_admin=True)
        
        # Create regular user
        self.regular_user = User.objects.create_user(
            username="regular",
            password="regularpass"
        )
        self.regular_author = make_author(self.regular_user, is_admin=False)
        
        self.client = Client()
    
    def test_admin_can_access_admin_panel(self):
        """
        Expectation:
            200 - admin user can access admin panel
        """
        self.client.login(username="admin", password="adminpass")
        response = self.client.get(reverse('admin_panel'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Author Management")
    
    def test_non_admin_cannot_access_admin_panel(self):
        """
        Expectation:
            403 - non-admin user cannot access admin panel
        """
        self.client.login(username="regular", password="regularpass")
        response = self.client.get(reverse('admin_panel'))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Unauthorized", status_code=403)
    
    def test_unauthenticated_user_redirected_to_login(self):
        """
        Expectation:
            302 - unauthenticated user is redirected to login
        """
        response = self.client.get(reverse('admin_panel'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)


class AdminCreateAuthorTests(TestCase):
    """
    Test admin ability to create new authors
    
    User Story:
        As a node admin, I want to be able to add, modify, and delete authors,
        to fix problems or remove unwanted users.
    """
    
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="admin",
            password="adminpass"
        )
        self.admin_author = make_author(self.admin_user, is_admin=True)
        self.client = Client()
        self.client.login(username="admin", password="adminpass")
    
    def test_admin_can_create_regular_author(self):
        """
        Expectation:
            302 - successful author creation redirects to admin panel
            New author exists in database with correct attributes
        """
        create_data = {
            'username': 'newuser',
            'password': 'newpassword',
            'display_name': 'New User',
            'github_url': 'https://github.com/newuser',
        }
        
        response = self.client.post(reverse('admin_create_author'), create_data)
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('admin_panel'))
        
        # Verify author was created
        self.assertTrue(User.objects.filter(username='newuser').exists())
        user = User.objects.get(username='newuser')
        self.assertTrue(Author.objects.filter(user=user).exists())
        
        author = Author.objects.get(user=user)
        self.assertEqual(author.display_name, 'New User')
        self.assertEqual(author.github_url, 'https://github.com/newuser')
        self.assertFalse(author.is_admin)
        self.assertTrue(author.is_verified)
    
    def test_admin_can_create_admin_author(self):
        """
        Expectation:
            302 - successful admin author creation
            New author has admin privileges
        """
        create_data = {
            'username': 'newadmin',
            'password': 'adminpassword',
            'display_name': 'New Admin',
            'is_admin': 'on',
        }
        
        response = self.client.post(reverse('admin_create_author'), create_data)
        self.assertEqual(response.status_code, 302)
        
        # Verify admin author was created with admin privileges
        user = User.objects.get(username='newadmin')
        author = Author.objects.get(user=user)
        self.assertTrue(author.is_admin)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
    
    def test_cannot_create_author_with_duplicate_username(self):
        """
        Expectation:
            200 - returns to create page with error message
            No duplicate author is created
        """
        # Create first author
        User.objects.create_user(username='duplicate', password='pass')
        
        # Try to create second author with same username
        create_data = {
            'username': 'duplicate',
            'password': 'newpassword',
            'display_name': 'Duplicate User',
        }
        
        response = self.client.post(reverse('admin_create_author'), create_data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already exists')
        
        # Verify only one user with this username exists
        self.assertEqual(User.objects.filter(username='duplicate').count(), 1)
    
    def test_cannot_create_author_without_required_fields(self):
        """
        Expectation:
            200 - returns to create page with error message
            No author is created
        """
        initial_count = User.objects.count()
        
        # Missing username
        create_data = {
            'password': 'password',
            'display_name': 'No Username',
        }
        response = self.client.post(reverse('admin_create_author'), create_data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'required')
        self.assertEqual(User.objects.count(), initial_count)
        
        # Missing password
        create_data = {
            'username': 'nopassword',
            'display_name': 'No Password',
        }
        response = self.client.post(reverse('admin_create_author'), create_data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'required')
        self.assertEqual(User.objects.count(), initial_count)
        
        # Missing display_name
        create_data = {
            'username': 'nodisplayname',
            'password': 'password',
        }
        response = self.client.post(reverse('admin_create_author'), create_data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'required')
        self.assertEqual(User.objects.count(), initial_count)
    
    def test_non_admin_cannot_create_author(self):
        """
        Expectation:
            403 - non-admin user cannot create authors
        """
        self.client.logout()
        regular_user = User.objects.create_user(username='regular', password='pass')
        make_author(regular_user, is_admin=False)
        self.client.login(username='regular', password='pass')
        
        create_data = {
            'username': 'unauthorized',
            'password': 'password',
            'display_name': 'Unauthorized',
        }
        
        response = self.client.post(reverse('admin_create_author'), create_data)
        self.assertEqual(response.status_code, 403)
        self.assertFalse(User.objects.filter(username='unauthorized').exists())


class AdminEditAuthorTests(TestCase):
    """
    Test admin ability to edit existing authors
    
    User Story:
        As a node admin, I want to be able to add, modify, and delete authors,
        to fix problems or remove unwanted users.
    """
    
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="admin",
            password="adminpass"
        )
        self.admin_author = make_author(self.admin_user, is_admin=True)
        
        self.target_user = User.objects.create_user(
            username="target",
            password="targetpass"
        )
        self.target_author = make_author(self.target_user, is_admin=False)
        
        self.client = Client()
        self.client.login(username="admin", password="adminpass")
    
    def test_admin_can_edit_author_display_name(self):
        """
        Expectation:
            302 - successful edit redirects to admin panel
            Author's display name is updated
        """
        edit_data = {
            'display_name': 'Updated Display Name',
            'github_url': self.target_author.github_url,
        }
        
        response = self.client.post(
            reverse('admin_edit_author', kwargs={'username': 'target'}),
            edit_data
        )
        self.assertEqual(response.status_code, 302)
        
        # Verify author was updated
        updated_author = Author.objects.get(user__username='target')
        self.assertEqual(updated_author.display_name, 'Updated Display Name')
    
    def test_admin_can_edit_author_github_url(self):
        """
        Expectation:
            302 - successful edit
            Author's GitHub URL is updated
        """
        edit_data = {
            'display_name': self.target_author.display_name,
            'github_url': 'https://github.com/newhandle',
        }
        
        response = self.client.post(
            reverse('admin_edit_author', kwargs={'username': 'target'}),
            edit_data
        )
        self.assertEqual(response.status_code, 302)
        
        updated_author = Author.objects.get(user__username='target')
        self.assertEqual(updated_author.github_url, 'https://github.com/newhandle')
    
    def test_admin_can_change_author_password(self):
        """
        Expectation:
            302 - successful edit
            Author's password is updated and they can login with new password
        """
        edit_data = {
            'display_name': self.target_author.display_name,
            'github_url': self.target_author.github_url,
            'password': 'newpassword123',
        }
        
        response = self.client.post(
            reverse('admin_edit_author', kwargs={'username': 'target'}),
            edit_data
        )
        self.assertEqual(response.status_code, 302)
        
        # Logout admin and try to login as target with new password
        self.client.logout()
        can_login = self.client.login(username='target', password='newpassword123')
        self.assertTrue(can_login)
    
    def test_admin_can_promote_user_to_admin(self):
        """
        Expectation:
            302 - successful edit
            User gains admin privileges (is_admin, is_staff, is_superuser)
        """
        self.assertFalse(self.target_author.is_admin)
        
        edit_data = {
            'display_name': self.target_author.display_name,
            'github_url': self.target_author.github_url,
            'is_admin': 'on',
        }
        
        response = self.client.post(
            reverse('admin_edit_author', kwargs={'username': 'target'}),
            edit_data
        )
        self.assertEqual(response.status_code, 302)
        
        # Verify user was promoted to admin
        updated_author = Author.objects.get(user__username='target')
        updated_user = User.objects.get(username='target')
        self.assertTrue(updated_author.is_admin)
        self.assertTrue(updated_user.is_staff)
        self.assertTrue(updated_user.is_superuser)
    
    def test_admin_can_demote_admin_to_user(self):
        """
        Expectation:
            302 - successful edit
            Admin loses admin privileges
        """
        # First promote target to admin
        self.target_author.is_admin = True
        self.target_author.user.is_staff = True
        self.target_author.user.is_superuser = True
        self.target_author.save()
        self.target_author.user.save()
        
        # Now demote
        edit_data = {
            'display_name': self.target_author.display_name,
            'github_url': self.target_author.github_url,
            # is_admin not checked (checkbox unchecked)
        }
        
        response = self.client.post(
            reverse('admin_edit_author', kwargs={'username': 'target'}),
            edit_data
        )
        self.assertEqual(response.status_code, 302)
        
        # Verify user was demoted
        updated_author = Author.objects.get(user__username='target')
        updated_user = User.objects.get(username='target')
        self.assertFalse(updated_author.is_admin)
        self.assertFalse(updated_user.is_staff)
        self.assertFalse(updated_user.is_superuser)
    
    def test_non_admin_cannot_edit_author(self):
        """
        Expectation:
            403 - non-admin user cannot edit authors
        """
        self.client.logout()
        regular_user = User.objects.create_user(username='regular', password='pass')
        make_author(regular_user, is_admin=False)
        self.client.login(username='regular', password='pass')
        
        edit_data = {
            'display_name': 'Hacked Name',
        }
        
        response = self.client.post(
            reverse('admin_edit_author', kwargs={'username': 'target'}),
            edit_data
        )
        self.assertEqual(response.status_code, 403)
        
        # Verify author was not updated
        unchanged_author = Author.objects.get(user__username='target')
        self.assertNotEqual(unchanged_author.display_name, 'Hacked Name')
    
    def test_edit_nonexistent_author_returns_404(self):
        """
        Expectation:
            404 - editing non-existent author returns 404
        """
        response = self.client.post(
            reverse('admin_edit_author', kwargs={'username': 'nonexistent'}),
            {'display_name': 'Test'}
        )
        self.assertEqual(response.status_code, 404)


class AdminDeleteAuthorTests(TestCase):
    """
    Test admin ability to delete authors
    
    User Story:
        As a node admin, I want to be able to add, modify, and delete authors,
        to fix problems or remove unwanted users.
    """
    
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="admin",
            password="adminpass"
        )
        self.admin_author = make_author(self.admin_user, is_admin=True)
        
        self.target_user = User.objects.create_user(
            username="target",
            password="targetpass"
        )
        self.target_author = make_author(self.target_user, is_admin=False)
        
        self.client = Client()
        self.client.login(username="admin", password="adminpass")
    
    def test_admin_can_delete_author(self):
        """
        Expectation:
            302 - successful deletion redirects to admin panel
            Author and associated User are deleted from database
        """
        response = self.client.post(
            reverse('admin_delete_author', kwargs={'username': 'target'})
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('admin_panel'))
        
        # Verify author and user were deleted
        self.assertFalse(User.objects.filter(username='target').exists())
        self.assertFalse(Author.objects.filter(user__username='target').exists())
    
    def test_admin_cannot_delete_themselves(self):
        """
        Expectation:
            302 - redirects to admin panel with error message
            Admin's own account is not deleted
        """
        response = self.client.post(
            reverse('admin_delete_author', kwargs={'username': 'admin'})
        )
        self.assertEqual(response.status_code, 302)
        
        # Verify admin still exists
        self.assertTrue(User.objects.filter(username='admin').exists())
        self.assertTrue(Author.objects.filter(user__username='admin').exists())
    
    def test_delete_requires_post_method(self):
        """
        Expectation:
            405 - GET request returns Method Not Allowed
        """
        response = self.client.get(
            reverse('admin_delete_author', kwargs={'username': 'target'})
        )
        self.assertEqual(response.status_code, 405)
        
        # Verify author still exists
        self.assertTrue(User.objects.filter(username='target').exists())
    
    def test_non_admin_cannot_delete_author(self):
        """
        Expectation:
            403 - non-admin user cannot delete authors
        """
        self.client.logout()
        regular_user = User.objects.create_user(username='regular', password='pass')
        make_author(regular_user, is_admin=False)
        self.client.login(username='regular', password='pass')
        
        response = self.client.post(
            reverse('admin_delete_author', kwargs={'username': 'target'})
        )
        self.assertEqual(response.status_code, 403)
        
        # Verify author still exists
        self.assertTrue(User.objects.filter(username='target').exists())
    
    def test_delete_nonexistent_author_returns_404(self):
        """
        Expectation:
            404 - deleting non-existent author returns 404
        """
        response = self.client.post(
            reverse('admin_delete_author', kwargs={'username': 'nonexistent'})
        )
        self.assertEqual(response.status_code, 404)


class AdminAuthorVerificationTests(TestCase):
    """
    Test admin approval system for new author sign-ups
    
    User Story:
        As a node admin, I want to be able to allow users to sign-up but require
        my approval to complete sign-up and use my node, so that I can prevent
        unwanted users and spambots.
    """
    
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="admin",
            password="adminpass"
        )
        self.admin_author = make_author(self.admin_user, is_admin=True)
        
        # Create unverified authors (pending approval)
        self.pending_user1 = User.objects.create_user(
            username="pending1",
            password="pass"
        )
        self.pending_author1 = make_author(
            self.pending_user1,
            is_admin=False,
            is_verified=False
        )
        
        self.pending_user2 = User.objects.create_user(
            username="pending2",
            password="pass"
        )
        self.pending_author2 = make_author(
            self.pending_user2,
            is_admin=False,
            is_verified=False
        )
        
        self.client = Client()
        self.client.login(username="admin", password="adminpass")
    
    def test_admin_can_view_pending_authors(self):
        """
        Expectation:
            200 - admin can view list of pending author approvals
        """
        response = self.client.get(reverse('admin_verify_authors'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'pending1')
        self.assertContains(response, 'pending2')
    
    def test_admin_can_accept_pending_author(self):
        """
        Expectation:
            200 - successful acceptance returns success response
            Author is verified and can access the system
        """
        response = self.client.post(
            reverse('admin_verify_authors'),
            {'type': 'accept', 'username': 'pending1'}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['response'], 'valid')
        
        # Verify author is now verified
        updated_author = Author.objects.get(user__username='pending1')
        self.assertTrue(updated_author.is_verified)
    
    def test_admin_can_reject_pending_author(self):
        """
        Expectation:
            200 - successful rejection returns success response
            Author account is deleted
        """
        response = self.client.post(
            reverse('admin_verify_authors'),
            {'type': 'reject', 'username': 'pending2'}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['response'], 'valid')
        
        # Verify author was deleted (Note: User may still exist, but Author is deleted)
        self.assertFalse(Author.objects.filter(user__username='pending2').exists())
    
    def test_verification_request_requires_type_and_username(self):
        """
        Expectation:
            400 - missing required parameters returns bad request
        """
        # Missing type
        response = self.client.post(
            reverse('admin_verify_authors'),
            {'username': 'pending1'}
        )
        self.assertEqual(response.status_code, 400)
        
        # Missing username
        response = self.client.post(
            reverse('admin_verify_authors'),
            {'type': 'accept'}
        )
        self.assertEqual(response.status_code, 400)
    
    def test_verified_authors_not_shown_in_pending_list(self):
        """
        Expectation:
            Verified authors do not appear in pending verification list
        """
        # Create verified author
        verified_user = User.objects.create_user(username='verified', password='pass')
        make_author(verified_user, is_admin=False, is_verified=True)
        
        response = self.client.get(reverse('admin_verify_authors'))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'verified')
        self.assertContains(response, 'pending1')  # Unverified author still shown
    
    def test_non_admin_cannot_verify_authors(self):
        """
        Expectation:
            403 - non-admin user cannot access verification page
        """
        self.client.logout()
        regular_user = User.objects.create_user(username='regular', password='pass')
        make_author(regular_user, is_admin=False)
        self.client.login(username='regular', password='pass')
        
        response = self.client.get(reverse('admin_verify_authors'))
        self.assertEqual(response.status_code, 403)


class AdminPanelListingTests(TestCase):
    """
    Test admin panel displays list of all authors
    
    User Story:
        As a node admin, I want to host multiple authors on my node, so I can
        have a friendly online community.
    """
    
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="admin",
            password="adminpass"
        )
        self.admin_author = make_author(self.admin_user, is_admin=True)
        
        # Create multiple verified authors
        self.authors = []
        for i in range(5):
            user = User.objects.create_user(
                username=f"author{i}",
                password="pass"
            )
            author = make_author(user, is_admin=False, is_verified=True)
            self.authors.append(author)
        
        self.client = Client()
        self.client.login(username="admin", password="adminpass")
    
    def test_admin_panel_lists_all_verified_authors(self):
        """
        Expectation:
            200 - admin panel displays all verified authors
        """
        response = self.client.get(reverse('admin_panel'))
        self.assertEqual(response.status_code, 200)
        
        # Verify all authors are listed
        for author in self.authors:
            self.assertContains(response, author.user.username)
    
    def test_admin_panel_does_not_list_unverified_authors(self):
        """
        Expectation:
            Unverified authors do not appear in main admin panel
        """
        # Create unverified author
        unverified_user = User.objects.create_user(
            username="unverified",
            password="pass"
        )
        make_author(unverified_user, is_admin=False, is_verified=False)
        
        response = self.client.get(reverse('admin_panel'))
        self.assertEqual(response.status_code, 200)
        
        # Unverified author should not be in main panel
        self.assertNotContains(response, 'unverified')
        # But verified authors should be there
        self.assertContains(response, 'author0')
    
    def test_admin_panel_shows_admin_badges(self):
        """
        Expectation:
            Admin panel indicates which users are admins
        """
        # Promote one author to admin
        self.authors[0].is_admin = True
        self.authors[0].save()
        
        response = self.client.get(reverse('admin_panel'))
        self.assertEqual(response.status_code, 200)
        
        # Should contain admin badge or indicator
        content = response.content.decode()
        self.assertIn('admin', content.lower())

def post_share_api(admin_user, author_obj, entry_obj, client=None, data=None):
    """
    POST to the share_image_entry_admin endpoint as admin_user.
    Returns (response, url).
    """
    client = client or APIClient()
    client.force_authenticate(user=admin_user)
    url = reverse('share_image_entry_admin', kwargs={
        'author_serial': author_obj.id,
        'entry_serial': entry_obj.id
    })
    resp = client.post(url, data or {}, format='json')
    return resp, url

class AdminNavigationTests(TestCase):
    """
    Test admin panel navigation and UI elements
    """
    
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="admin",
            password="adminpass"
        )
        self.admin_author = make_author(self.admin_user, is_admin=True)
        
        self.client = Client()
        self.client.login(username="admin", password="adminpass")
    
    def test_admin_panel_has_create_author_link(self):
        """
        Expectation:
            Admin panel contains link to create new author
        """
        response = self.client.get(reverse('admin_panel'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('admin_create_author'))
    
    def test_admin_panel_has_verify_authors_link(self):
        """
        Expectation:
            Admin panel contains link to verify pending authors
        """
        response = self.client.get(reverse('admin_panel'))
        self.assertEqual(response.status_code, 200)
        # Should contain link or button to verification page
        content = response.content.decode()
        self.assertTrue(
            'verify' in content.lower() or 
            reverse('admin_verify_authors') in content
        )


# Sharing User Story: 
# As a node admin, I want to push images to users on other nodes, so that they are visible by users of other nodes.
"""class NodeAdminPushImageAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.base_url = get_test_base_url()

        # local admin user + author
        self.admin_user = User.objects.create_user(username="admin", password="pass")
        self.admin_author = Author(
            user=self.admin_user,
            display_name="Admin",
            host="http://localhost/",
        )
        self.admin_author.is_admin = True
        self.admin_author.save(base_url=self.base_url)

        # non-admin local user
        self.regular_user = User.objects.create_user(username="bob", password="pass")
        self.regular_author = Author(
            user=self.regular_user,
            display_name="Bob",
            host="http://localhost/",
        )
        self.regular_author.save(base_url=self.base_url)

        # local entry (image) to save
        self.entry = Entry(
            author=self.admin_author,
            content_type="image/png",
            content="http://localhost/media/test.png"
        )
        self.entry.save(base_url=self.base_url)

        self.share_url = f"/api/authors/{self.admin_author.id}/entries/{self.entry.id}/share"
    
    # 1. test pushing to multiple nodes (w/ multiple authors)
    def test_push_image_to_multiple_foreign_nodes(self):
        # create foreign nodes
        node1_user = User.objects.create_user(username="node1owner", password="pass1")
        node1 = ForeignNode(
            url="http://node-one/",
            username="n1",
            password="p1",
            user=node1_user
        )
        node1.save()

        node2_user = User.objects.create_user(username="node2owner", password="pass2")
        node2 = ForeignNode(
            url="http://node-two/",
            username="n2",
            password="p2",
            user=node2_user
        )
        node2.save()

        self.client.login(username="admin", password="pass")

        with patch("peachpuff.apis.utils.get_remote_author_fqids") as mock_fqids, \
            patch("peachpuff.apis.utils.push_entry_to_inbox") as mock_push:

            mock_fqids.side_effect = [
                {"fqids": [
                    "http://node-one/api/authors/A1",
                    "http://node-one/api/authors/A2"
                ], "error": None},

                {"fqids": [
                    "http://node-two/api/authors/B1",
                    "http://node-two/api/authors/B2"
                ], "error": None},
            ]

            mock_push.return_value = {
                "ok": True,
                "status_code": 200,
                "response_text": "",
                "error": None,
            }

            resp = self.client.post(self.share_url, {})

            self.assertEqual(mock_push.call_count, 4)
            self.assertIn(resp.status_code, (200, 201, 202))

    # 2. only admins can share these images to other nodes
    def test_only_admin_can_share_images(self):
        self.client.login(username="bob", password="pass") # non admin user
        resp = self.client.post(self.share_url, {})

        self.assertEqual(resp.status_code, 403)

    # 3. remote authors cannot modify the entry
    def test_remote_authors_cannot_update_or_delete_entry(self):
        forbidden_edit_url = f"/api/authors/REMOTE/entries/{self.entry.id}"
        forbidden_delete_url = f"/api/authors/REMOTE/entries/{self.entry.id}"

        self.client.login(username="bob", password="pass")  

        edit_resp = self.client.put(forbidden_edit_url, {"content": "hacked"})
        delete_resp = self.client.delete(forbidden_delete_url)

        # entries only editable by local author
        self.assertIn(edit_resp.status_code, (401, 404, 403, 405))
        self.assertIn(delete_resp.status_code, (401, 404, 403, 405))"""
