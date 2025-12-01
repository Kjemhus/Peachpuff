from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from ..models import Author, Follow
from ..serializers import AuthorSerializer
from ..apis.utils import send_to_inbox


@login_required
def follow_author(request, author_serial: int):
    """Send a follow request to another author"""
    if request.method != "POST":
        return HttpResponse(status=405)

    viewer = Author.objects.get(user=request.user)
    author_to_follow = get_object_or_404(Author, pk=author_serial)
    print(viewer)
    print(author_to_follow)
    print(author_to_follow.fqid)

    # Create or update the follow request
    follow, created = Follow.objects.get_or_create(follower=viewer, following=author_to_follow)

    if not created and follow.status == "DECLINED":
        follow.status = "REQUESTED"
        follow.save()

    # If following a remote author, send follow request to their inbox
    if author_to_follow.user is None:  # Remote author
        # Serialize the follower (actor)
        actor_serializer = AuthorSerializer(viewer, context={"request": request})

        # Create follow payload
        payload = {
            "type": "follow",
            "actor": actor_serializer.data,
            "object": {
                "id": author_to_follow.fqid
            }
        }
        print(payload)

        # Send to remote inbox
        result = send_to_inbox(author_to_follow, payload)

        # Optionally log or handle errors
        if not result.get("ok"):
            print("follow NOT success!")
            print(result)
            pass
        else:
            # if its a success assume it worked
            follow.status = "ACCEPTED"
            follow.save()
            print("follow good!")

    return JsonResponse(
        {
            "status": "success",
            "follow_status": follow.status,  # Return the actual status
            "is_following": follow.status == "ACCEPTED",
        }
    )


@login_required
def unfollow_author(request, author_serial: int):
    """Unfollow an author"""
    if request.method != "POST":
        return HttpResponse(status=405)

    viewer = Author.objects.get(user=request.user)
    author_to_unfollow = get_object_or_404(Author, pk=author_serial)

    follow = get_object_or_404(Follow, follower=viewer, following=author_to_unfollow)
    follow.status = "DECLINED"
    follow.save()

    return JsonResponse({"status": "success", "is_following": False})


def accept_request(request, request_id):
    # print(f"--- DEBUG: Inside accept_request view ---")
    # print('IS THIS AN AUTHOR OBJECT', request)
    # print(f"Logged-in user: {request.user}")
    # print(f"Request ID from URL: {request_id}")

    # Update the follow object
    follow_request = Follow.objects.get(id=request_id)
    follow_request.status = "ACCEPTED"
    follow_request.save()

    author = Author.objects.get(user=request.user)

    # If follower is remote, send Accept notification to their inbox
    follower = follow_request.follower
    print(follower.fqid)
    """
    follower = follow_request.follower
    if follower.user is None:  # Remote author
        # Serialize the author who accepted
        actor_serializer = AuthorSerializer(author, context={"request": request})

        # Create Accept payload
        payload = {
            "type": "Accept",
            "actor": actor_serializer.data,
            "object": {
                "id": follower.fqid
            }
        }

        # Send to remote follower's inbox
        print(f"[DEBUG] Sending Accept to {follower.fqid}")
        result = send_to_inbox(follower, payload)
        print(f"[DEBUG] Accept result: {result}")
    """

    # The following dictionary was written with completion assistance from Google, Gemini, 2025-10-18
    # inorder to help me create a new element in the hover box of followers
    # --- NEW ---
    # Get info about the follower who was just accepted
    new_follower_info = {
        "id": follower.id,
        "name": follower.user.username if follower.user else follower.display_name,
        "fqid": follower.fqid
    }
    print("new follower info:")
    print(new_follower_info)
    # --- END NEW ---

    # User our getter methods we defined in models Author
    new_follower_count = author.follower_count()
    new_friend_count = author.friends_count()
    new_request_count = author.follow_requests_count()

    # Finally, we'll put these counts in the JsonResponse
    return JsonResponse(
        {
            "status": "success",
            "follow_id_obj": request_id,
            "follower_count": new_follower_count,
            "new_follower": new_follower_info,
            "friend_count": new_friend_count,
            "request_count": new_request_count,
        }
    )


def reject_request(request, request_id):
    # print(f"--- DEBUG: Inside reject_request view ---")
    # print('IS THIS AN AUTHOR OBJECT', request)
    # print(f"Logged-in user: {request.user}")
    # print(f"Request ID from URL: {request_id}")

    # Update the follow object
    follow_request = Follow.objects.get(id=request_id)
    follow_request.status = "DECLINED"
    follow_request.save()

    author = Author.objects.get(user=request.user)

    # If follower is remote, send Reject notification to their inbox
    """
    follower = follow_request.follower
    if follower.user is None:  # Remote author
        # Serialize the author who rejected
        actor_serializer = AuthorSerializer(author, context={"request": request})

        # Create Reject payload
        payload = {
            "type": "Reject",
            "actor": actor_serializer.data,
            "object": {
                "id": follower.fqid
            }
        }

        # Send to remote follower's inbox
        send_to_inbox(follower, payload)
    """

    new_request_count = author.follow_requests_count()
    # Finally, we'll put these counts in the JsonResponse
    return JsonResponse({"status": "success", "request_count": new_request_count})


def remove_follower(request, request_id):
    """Unfollow someone by changing the Follower status to DECLINED"""
    follow_request = Follow.objects.get(id=request_id)
    follow_request.status = "DECLINED"
    follow_request.save()

    author = Author.objects.get(user=request.user)
    new_follower_count = author.follower_count()
    new_friend_count = author.friends_count()
    new_following_count = author.following_count()
    return JsonResponse(
        {
            "status": "success",
            "following_count": new_following_count,
            "follower_count": new_follower_count,
            "friend_count": new_friend_count,
        }
    )


def is_friend(request, author_id, asking_author_id):
    """
    Checks if a Author object is in the Author's mutual friends list.
    """
    author = get_object_or_404(Author, id=author_id)
    other_author = get_object_or_404(Author, id=asking_author_id)
    friends_list = author.get_friends

    # print(friends_list)

    is_friend_status = other_author in friends_list

    return JsonResponse(
        {"author_id": author_id, "follower_id": asking_author_id, "is_friend": is_friend_status}
    )
