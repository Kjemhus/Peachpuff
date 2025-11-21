from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
import requests

from ..models import Author, ForeignNode


@login_required
def admin_panel(request):
    """Display admin management panel with list of all authors"""
    # Check if user is admin
    try:
        author = Author.objects.get(user=request.user)
        if not author.is_admin:
            return HttpResponse("Unauthorized - Admin access required", status=403)
    except Author.DoesNotExist:
        return HttpResponse("Unauthorized", status=403)

    # Get all authors
    authors = Author.objects.filter(is_verified=True).order_by("id")
    nodes = ForeignNode.objects.all().order_by("username")

    return render(request, "admin_panel.html", {"nodes": nodes, "authors": authors})


@login_required
def admin_create_author(request):
    """Create a new author"""
    # Check if user is admin
    try:
        admin_author = Author.objects.get(user=request.user)
        if not admin_author.is_admin:
            return HttpResponse("Unauthorized - Admin access required", status=403)
    except Author.DoesNotExist:
        return HttpResponse("Unauthorized", status=403)

    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        display_name = request.POST.get("display_name")
        github_url = request.POST.get("github_url", "")
        is_admin = request.POST.get("is_admin") == "on"

        # Validate required fields
        if not username or not password or not display_name:
            messages.error(request, "Username, password, and display name are required.")
            return render(request, "admin_create_author.html")

        # Check if username already exists
        if User.objects.filter(username=username).exists():
            messages.error(request, f'Username "{username}" already exists.')
            return render(request, "admin_create_author.html")

        try:
            # Create User
            user = User.objects.create_user(username=username, password=password)
            user.is_staff = is_admin
            user.is_superuser = is_admin
            user.save()

            # Create Author
            author = Author(
                user=user,
                display_name=display_name,
                github_url=github_url,
                is_admin=is_admin,
                is_verified=True,
            )
            author.save(base_url=f"{request.scheme}://{request.get_host()}")

            messages.success(request, f'Author "{username}" created successfully.')
            return redirect("admin_panel")
        except Exception as e:
            messages.error(request, f"Error creating author: {str(e)}")
            return render(request, "admin_create_author.html")

    return render(request, "admin_create_author.html")


@login_required
def admin_edit_author(request, username):
    """Edit an existing author"""
    # Check if user is admin
    try:
        admin_author = Author.objects.get(user=request.user)
        if not admin_author.is_admin:
            return HttpResponse("Unauthorized - Admin access required", status=403)
    except Author.DoesNotExist:
        return HttpResponse("Unauthorized", status=403)

    # Get the author to edit
    author = get_object_or_404(Author, user__username=username)

    if request.method == "POST":
        author.display_name = request.POST.get("display_name", author.display_name)
        author.github_url = request.POST.get("github_url", author.github_url)
        author.profile_image = request.POST.get("profile_image", author.profile_image)
        author.is_admin = request.POST.get("is_admin") == "on"
        author.user.is_staff = author.is_admin
        author.user.is_superuser = author.is_admin
        author.user.save()

        # Update password if provided
        new_password = request.POST.get("password")
        if new_password:
            author.user.set_password(new_password)
            author.user.save()
            author.password = new_password

        author.save()
        messages.success(request, f'Author "{author.user.username}" updated successfully.')
        return redirect("admin_panel")

    return render(request, "admin_edit_author.html", {"author": author})


@login_required
def admin_delete_author(request, username):
    """Delete an author"""
    # Check if user is admin
    try:
        admin_author = Author.objects.get(user=request.user)
        if not admin_author.is_admin:
            return HttpResponse("Unauthorized - Admin access required", status=403)
    except Author.DoesNotExist:
        return HttpResponse("Unauthorized", status=403)

    if request.method != "POST":
        return HttpResponse("Method not allowed", status=405)

    author = get_object_or_404(Author, user__username=username)

    # Prevent admin from deleting themselves
    if author.user.username == request.user.username:
        messages.error(request, "You cannot delete your own account.")
        return redirect("admin_panel")

    author_username = author.user.username
    try:
        # Delete the associated User object (will cascade delete Author)
        author.user.delete()
        messages.success(request, f'Author "{author_username}" deleted successfully.')
    except Exception as e:
        messages.error(request, f"Error deleting author: {str(e)}")

    return redirect("admin_panel")


@login_required
def admin_verify_authors(request):
    try:
        admin_author = Author.objects.get(user=request.user)
        if not admin_author.is_admin:
            return HttpResponse("Unauthorized - Admin access required", status=403)
    except Author.DoesNotExist:
        return HttpResponse("Unauthorized", status=403)

    if request.method == "POST":
        request_type = request.POST.get("type")
        username = request.POST.get("username")
        if not username or not request_type:
            return JsonResponse({"response": "error"}, status=400)

        author = get_object_or_404(Author, user__username=username)
        if request_type == "reject":
            author.delete()
            return JsonResponse({"response": "valid"}, status=200)
        elif request_type == "accept":
            author.is_verified = True
            author.save()
            return JsonResponse({"response": "valid"}, status=200)

    authors = Author.objects.filter(is_verified=False).order_by("id")

    return render(request, "admin_verify_authors.html", {"authors": authors})


@login_required
def admin_add_node(request):
    try:
        admin_author = Author.objects.get(user=request.user)
        if not admin_author.is_admin:
            return HttpResponse("Unauthorized - Admin access required", status=403)
    except Author.DoesNotExist:
        return HttpResponse("Unauthorized", status=403)


    if request.method == "POST":
        url = request.POST.get("url")
        username = request.POST.get("username")
        password = request.POST.get("password")

        base_url = f"{request.scheme}://{request.get_host()}"
        post_data = {'url': base_url,
                     'username': username,
                     'password': password
                     }

        # ensure only one login per url / node
        if ForeignNode.objects.filter(url=url).exists():
            messages.error(request, 'URL already in database')
            return render(request, 'admin_add_node.html')

        # return error if this username is already in DB
        if User.objects.filter(username=username).exists():
            messages.error(request, f'Username "{username}" already exists.')
            return render(request, "admin_add_node.html")

        # ensure we are given the base scheme, ensures the next part doesn't break
        if not "//" in url:
            messages.error(request, f'URL must start with http:// or https://')
            return render(request, "admin_add_node.html")

        host = url.split("//")[1]
        if "/" in host:
            messages.error(request, f'URL must be the node\'s base URL.')
            return render(request, "admin_add_node.html")

        try:
            response = requests.post(url+"/api/nodes", json=post_data)
        except requests.exceptions.MissingSchema:
            messages.error(request, f'URL must start with http:// or https://')
            return render(request, "admin_add_node.html")
        except requests.exceptions.ConnectionError:
            messages.error(request, f'Could not establish connection to node')
            return render(request, "admin_add_node.html")
        except requests.exceptions.InvalidURL:
            messages.error(request, f'Invalid URL')
            return render(request, "admin_add_node.html")

        if response.status_code == 201:
            user = User.objects.create_user(username=username, password=password)
            ForeignNode.objects.create(url=url, user=user, username=username, password=password)
            messages.success(request, f'Successfully added {url}')
            return redirect("admin_panel")
        elif response.status_code == 400:
            errors = response.json()
            if "url" in errors:
                if "A node with this URL already exists" in errors["url"] or "foreign node with this url already exists." in errors["url"]:
                    messages.error(request, errors["url"][0] + ". Re-adding would cause synchronization issues, assume dead")
                    return render(request, "admin_add_node.html")
                else:
                    messages.error(request, errors["url"][0])
            if "username" in errors:
                messages.error(request, errors["username"][0])
            else:
                messages.error(request, f'Invalid data. Please check over your input.')
            return render(request, "admin_add_node.html")
        else:
            messages.error(request, f'Could not add node, unexpected response')
            return render(request, "admin_add_node.html")

    return render(request, "admin_add_node.html")

@login_required
def admin_delete_node(request, url):
    try:
        admin_author = Author.objects.get(user=request.user)
        if not admin_author.is_admin:
            return HttpResponse("Unauthorized - Admin access required", status=403)
    except Author.DoesNotExist:
        return HttpResponse("Unauthorized", status=403)

    if request.method != "POST":
        return HttpResponse("Method not allowed", status=405)

    base_url = f"{request.scheme}://{request.get_host()}"
    node = get_object_or_404(ForeignNode, url=url)
    print(url)
    try:
        response = requests.delete(url+"/api/nodes", params={"url": base_url}, auth=(node.username, node.password))
        if response.status_code == 204:
            messages.success(request, f'Successfully deleted {url}')
        else:
            messages.error(request, f'Failed to delete from node {url}, locally deleted.')
    except requests.exceptions.ConnectionError:
        messages.error(request, f'Failed to delete from node {url}, locally deleted.')
        
    # we delete our copy anyway regardless since its possible another node got corrupted or borken
    # so we shouldn't rely on its reponse for who can access this server
    node.user.delete()
    node.delete()

    return redirect("admin_panel")

@login_required
def admin_toggle_node(request, url):
    """
    Toggle enabled/disabled on ForeignNode view
    """
    try:
        admin_author = Author.objects.get(user=request.user)
        if not admin_author.is_admin:
            return HttpResponse("Unauthorized - Admin access required")
    except Author.DoesNotExist:
        return HttpResponse("Unauthorized", status=403)
    
    if request.method != "POST":
        return HttpResponse("Method not allowed", status=405)
    
    node = get_object_or_404(ForeignNode, url=url)
    # flip enabled boolean base on its last state
    node.enabled = not node.enabled
    node.save()

    if node.enabled:
        messages.success(request, f'Connection to {url} ENABLED.')
    else:
        messages.success(request, f'Connection to {url} DISABLED.')

    return redirect("admin_panel")