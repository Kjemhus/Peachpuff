import requests
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from datetime import timedelta

from .models import Entry

# GitHub API references:
#   https://docs.github.com/en/rest/activity/events?apiVersion=2022-11-28
#   https://docs.github.com/en/rest/using-the-rest-api/getting-started-with-the-rest-api?apiVersion=2022-11-28#making-a-request

def get_github_username(github_url):
    """Helper: extract the username from the given GitHub profile URL."""
    return github_url.rstrip("/").split("/")[-1]

def fetch_github_events(username):
    """Fetch the given user's public GitHub events via REST API."""
    try:
        url = f"https://api.github.com/users/{username}/events/public"
        headers = {
            "Accept": "application/vnd.github+json",
            # Part 3: include ETag header
            # "If-None-Match": author.github_etag
        }

        response = requests.get(url, headers=headers)
        
        # 200 OK: return JSON list of events
        if response.status_code == 200:
            return response.json()

        # Part 3: 
        # 304 Not Modified: No new events (ETag check)
        # elif response.status_code == 304:
        #     return early since no new GitHub events

        # 403 Forbidden: GitHub API rate limit has been hit
        elif response.status_code == 403:
            print("GitHub rate limit hit.")
            return [] 
            # Part 3: Look into using Github PAT to increase rate limits

        # Part 3
        # 404 Not Found: The given GitHub user does not exist
        # elif response.status_code == 404:
        #     notify user that the given GitHub profile was not found
        
        # Treat all other responses as no new events
        else:
            return []

    # Catch network issues, GitHub down, timeout, etc.
    except Exception:
        return []
    
def create_github_entries(author, request):
    """Create public entries for the given user's public GitHub activity."""

    # Rate limit management: only check for new GitHub activity once per hour
    # NOTE: changed to once per 10 minutes for the demo
    if author.github_last_checked and timezone.now() - author.github_last_checked < timedelta(minutes=10):
        return 0
    
    # Get the author's public GitHub events
    github_username = get_github_username(author.github_url)
    events = fetch_github_events(github_username)
    entries_created = 0

    # Create an entry for each of the events until we reach one which has already been processed
    for event in events:
        event_id = event.get("id")
        event_type = event.get("type")
        event_repo_name = event.get("repo", {}).get("name", "a repository")
        event_time = parse_datetime(event.get("created_at")) or timezone.now()

        # If the current event has already been processed, we are caught up
        if event_id == author.github_last_event_id:
            break

        # Convert GitHub event types into readable content
        if event_type == "PushEvent":
            content = f"{author.display_name} pushed code to {event_repo_name}."
        elif event_type == "PullRequestEvent":
            content = f"{author.display_name} opened a pull request in {event_repo_name}."
        elif event_type == "IssuesEvent":
            content = f"{author.display_name} worked on an issue in {event_repo_name}."
        elif event_type == "CreateEvent":
            content = f"{author.display_name} created a branch or tag in {event_repo_name}."
        elif event_type == "ForkEvent":
            content = f"{author.display_name} forked {event_repo_name}."
        elif event_type == "WatchEvent":
            content = f"{author.display_name} starred {event_repo_name}."
        elif event_type == "RepositoryEvent":
            content = f"{author.display_name} created a new repository {event_repo_name}."
        else:
            content = f"{author.display_name} had GitHub activity: {event_type}."

        # Create the entry object
        entry = Entry(
            author=author,
            title="GitHub Activity",
            content=content,
            content_type="text/plain",
            visibility="PUBLIC",
            deleted=False, 
            published=event_time,
        )
        entry.save(base_url=f'{request.scheme}://{request.get_host()}')
        entries_created += 1
    
    # Update the author's GitHub tracking fields
    author.github_last_checked = timezone.now()
    if events:
        author.github_last_event_id = events[0].get("id")
    author.save()

    # Return the number of new entries created
    return entries_created
