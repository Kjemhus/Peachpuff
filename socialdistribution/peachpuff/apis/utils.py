"""
/apis/utils.py

Helper functions for the api files.
"""

import requests
from requests.auth import HTTPBasicAuth
from django.core.exceptions import PermissionDenied
from django.http import Http404
from rest_framework.request import Request
import requests
from requests.auth import HTTPBasicAuth
from urllib.parse import urlparse
from typing import Optional, Dict, Any, List
from ..models import Author, DeliveryRecord, Entry, ForeignNode
from ..serializers import EntrySerializer


def verify_entry_read_access_or_error(entry: Entry, request: Request, user_knows_url: bool = False):
    if entry.deleted:
        raise Http404("Requested entry was not found")

    if not entry.has_read_access(request.user, user_knows_url):
        raise PermissionDenied("You do not have access to this entry")


def verify_entry_write_access_or_error(entry: Entry, request: Request):
    if entry.deleted:
        raise Http404("Requested entry was not found")

    if not entry.has_write_access(request.user):
        raise PermissionDenied("You do not have access to change this entry")

def get_inbox_url(author: Author):
    """Return the inbox URL for the given remote author."""
    return author.fqid.rstrip("/") + "/inbox"

def get_inbox_url_for_author_fqid(author_fqid: str) -> str:
    """Return inbox URL for an author FQID string."""
    return author_fqid.rstrip("/") + "/inbox"


def send_to_inbox(remote_author: Author, payload: dict):
    # Send the payload (entry/comment/like/follow) to the inbox of the given remote author.

    # Ensure the given author is not a local author
    if remote_author.user is not None:
        return {
            "target": remote_author.fqid,
            "inbox": None,
            "ok": False,
            "status_code": None,
            "response_text": None,
            "error": "target_is_local_author",
        }

    inbox_url = get_inbox_url(remote_author)

    # Strip trailing 'api' from remote_author.host
    remote_host = remote_author.host.rstrip("/")
    if remote_host.endswith("/api"):
        remote_host = remote_host[:-4]

    # Get the ForeignNode that the given remote author is from
    # foreign_node = find_foreign_node_for_author_fqid(remote_author.fqid) or ForeignNode.objects.filter(url__icontains=remote_author.host).first()
    foreign_node = find_foreign_node_for_author_fqid(remote_author.fqid)
    # final fallback: match for enabled only nodes
    if not foreign_node:
        foreign_node = ForeignNode.objects.filter(url__icontains=remote_author.host, enabled=True).first()
    
    if not foreign_node:
        return {
            "target": remote_author.fqid,
            "inbox": inbox_url,
            "ok": False,
            "status_code": None,
            "response_text": None,
            "error": f"foreign_node_creds_not_found_for_host_{remote_author.host}",
        }
    
    # defensive check: if node exists but was disabled b/w lookup & now, refuse
    if not getattr(foreign_node, "enabled", True):
        return {
            "target": remote_author.fqid,
            "inbox": inbox_url,
            "ok": False,
            "status_code": None,
            "response_text": None,
            "error": f"foreign_node_disabled",
        }

    try:
        print("posting to: ", inbox_url)
        print("payload")
        print(payload)
        resp = requests.post(
            inbox_url,
            json=payload,
            auth=HTTPBasicAuth(foreign_node.username, foreign_node.password),
            timeout=5,
            headers={"User-Agent": "peachpuff-node/1.0"},
        )
        print(resp.status_code)
        print(resp.text)
        ok = 200 <= resp.status_code < 300
        return {
             "target": remote_author.fqid,
            "inbox": inbox_url,
            "ok": ok,
            "status_code": resp.status_code,
            "response_text": resp.text[:2000] if resp.text else "",
            "error": None if ok else f"unexpected_status_{resp.status_code}",
        }

    except requests.RequestException as e:
        a = {
            "target": remote_author.fqid,
            "inbox": inbox_url,
            "ok": False,
            "status_code": None,
            "response_text": None,
            "error": str(e),
        } 
        print(a)
        return {
            "target": remote_author.fqid,
            "inbox": inbox_url,
            "ok": False,
            "status_code": None,
            "response_text": None,
            "error": str(e),
        }


# helper function to map author FQID to a ForeignNode and extract remote mode author id
def parse_author_fqid(author_fqid):
    """
    Parse author fqid e.g. "http://node.example/api/authors/22") and returns:
    (node_base_url, author_id) -> node_base_url is "http://node.example"
    """
    parsed = urlparse(author_fqid)
    if not parsed.scheme or not parsed.netloc: 
        raise ValueError("Invalid fqid")
    # assuming path contains: '/api/authors/{id}'
    path_parts = parsed.path.strip("/").split("/")
    # expected list from above line: ['api', 'authors', '{id}'] or ['api', 'authors', '{id}', ...]
    try:
        indx = path_parts.index("authors")
        author_id = path_parts[indx + 1]
    except (ValueError, IndexError):
        raise ValueError("Invalid author fqid - expected /api/authors/{id}")
    node_base = f"{parsed.scheme}://{parsed.netloc}"
    return node_base, author_id


def push_entry_to_all_connected_nodes(entry: Entry, request_context, max_bytes: int = 4 * 1024 * 1024) -> List[Dict[str, Any]]:
    """
    (as node admin) from a local entry, push to every author on every ForeignNode registered in DB
    Returns list of result dicts per attempted push (incl. nodes w/ 0 authors?)
    """
    results = []
    data_req = EntrySerializer(entry, context={"request": request_context}).data
    
    # minimal author payload
    author_data = data_req.get("author", {})
    author_min = {
        "type": "author",
        "id": author_data.get("id"),
        "host": author_data.get("host"),
        "displayName": author_data.get("displayName"),
        "web": author_data.get("web"),
    }

    payload = data_req.copy()
    payload["author"] = author_min
    payload["type"] = "entry"

    content = data_req.get("content") or ""

    size_bytes = len(content.encode("utf-8"))
    if size_bytes > max_bytes:
        return [{"node": "ALL", "status": "error", "error": f"payload_too_large ({size_bytes} bytes)"}]


    # for node in ForeignNode.objects.all():
    for node in ForeignNode.objects.filter(enabled=True):
        node_base = node.url.rstrip("/") # ForeignNode.url is base e.g. "http://nodeb.example"
        auth = HTTPBasicAuth(node.username, node.password)
        # get remote author list
        remote_authors = get_remote_author_fqids(node_base, auth)
        if remote_authors.get("error"):
            results.append({
                "node": node_base,
                "node_id": node.id,
                "status": "error",
                "error": remote_authors.get("error"),
                "status_code": remote_authors.get("status_code"),
                "pushed_count": 0,
                "details": []
            })
            continue

        fqids = remote_authors.get("fqids", []) or []
        if not fqids:
            results.append({
                "node": node_base,
                "node_id": node.id,
                "status": "ok",
                "message": "no_authors",
                "pushed_count": 0,
                "details": []
            })
            continue
        
        node_push_count = 0
        node_details = []
        for target_fqid in fqids:
            r = push_entry_to_inbox(entry, target_fqid, request_context)
            node_details.append(r)
            if r.get("status_code") and 200 <= r.get("status_code") < 300:
                node_push_count += 1

        results.append({
            "node": node_base,
            "node_id": node.id,
            "status": "ok",
            "pushed_count": node_push_count,
            "details": node_details,
        })

    if not results:
        # no ForeignNode entries
        return [{"node": None, "status": "no_nodes", "message": "no_remote_nodes_configured"}]

    return results


def push_entry_to_inbox(entry: Entry, target_author_fqid: str, request_context, timeout: int = 15) -> Dict[str, Any]:
    """
    Push an Entry to a remote author's inbox.
    - entry: local Entry instance
    - target_author_fqid: remote author fqid string
    - request_context: the Django request (used when serializing to build absolute URLs)
    Returns dict with status info.
    """
    payload = EntrySerializer(entry, context={"request": request_context}).data
    # minimal author payload
    author_data = payload.get("author", {})
    author_min = {
        "type": "author",
        "id": author_data.get("id"),
        "host": author_data.get("host"),
        "displayName": author_data.get("displayName"),
        "web": author_data.get("web"),
    }

    payload = payload.copy()
    payload["author"] = author_min
    payload["type"] = "entry"

    node_base, remote_author_id = parse_author_fqid(target_author_fqid)
    inbox_url = node_base.rstrip("/") + f"/api/authors/{remote_author_id}/inbox"

    foreign_node = find_foreign_node_for_base(node_base)
    auth = None
    if foreign_node:
        auth = HTTPBasicAuth(foreign_node.username, foreign_node.password)

    headers = {"Content-Type": "application/json", "User-Agent": "peachpuff-node/1.0"}

    try:
        resp = requests.post(inbox_url, json=payload, headers=headers, auth=auth, timeout=timeout)
        ok = 200 <= resp.status_code < 300
        return {
            "target": target_author_fqid,
            "inbox": inbox_url,
            "ok": ok,
            "status_code": resp.status_code,
            "response_text": resp.text[:2000] if resp.text else "",
            "error": None if ok else f"unexpected_status_{resp.status_code}" 
        }
    except Exception as e:
        return {"target": target_author_fqid, "inbox": inbox_url, "ok": False, "status_code": None, "response_text": None, "error": str(e)}


def find_foreign_node_for_base(node_base: str):
    """
    Accepts a base URL like 'http://remote-host:8000' and finds the ForeignNode that matches it.
    """
    # Normalize node_base
    try:
        parsed = urlparse(node_base)
        host_port = parsed.netloc
        base_norm = f"{parsed.scheme}://{parsed.netloc}"
    except Exception:
        base_norm = node_base.rstrip("/")

    # for node in ForeignNode.objects.all():
    for node in ForeignNode.objects.filter(enabled=True):
        try:
            if node.url.rstrip("/").startswith(base_norm):
                return node
            parsed_node = urlparse(node.url)
            if parsed_node.netloc == host_port:
                return node
            if host_port in node.url:
                return node
        except Exception:
            continue
    # fallback to contains match
    hostname = host_port.split(":")[0] if ":" in host_port else host_port
    # return ForeignNode.objects.filter(url__icontains=hostname).first()
    return ForeignNode.objects.filter(url__icontains=hostname, enabled=True).first()


def get_remote_recipients(author: Author, entry: Entry):
    """Return the correct list of remote authors who should receive this entry upon creation."""

    # Public or unlisted entry
    if entry.visibility in ["PUBLIC", "UNLISTED"]:
        return author.remote_followers

    # Friends-only entry
    if entry.visibility in ["FRIENDS"]:
        return author.get_friends.filter(user__isnull=True)


def get_remote_author_fqids(node_base: str, auth: Optional[HTTPBasicAuth], timeout: int = 10) -> Dict[str, Any]:
    """
    Query remote node's /api/authors endpoint and return:
    {"fqids": [<fqid>, ...]}, "error": None} or {"fqids": [], "error": "<msg>"}
    The remote API may return either a list or paginated wrapper
    """
    authors_url = node_base.rstrip("/") + "/api/authors"
    headers = {"User-Agent": "peachpuff-node/1.0"}

    try:
        resp = requests.get(authors_url, headers=headers, auth=auth, timeout=timeout)
    except Exception as e:
        return {"fqids": [], "error": f"request_failed: {str(e)}", "status_code": None}

    if resp.status_code != 200:
        return {"fqids": [], "error": f"unexpected_status_{resp.status_code}", "status_code": resp.status_code}

    try:
        data = resp.json()
    except Exception as e:
        return {"fqids": [], "error": f"json_parse_error: {str(e)}", "status_code": resp.status_code}
    # extract author objects:
    author_objs = None
    # case 1: remote returns list of authors
    if isinstance(data, list):
        author_objs = data
    # case 2: remote returns paginated wrapper, w/ 'src' as key
    elif isinstance(data, dict):
        for key in ("src", "authors", "items", "data", "results"):
            if isinstance(data.get(key), list):
                author_objs = data.get(key)
                break
        # sometimes payload is {'type': 'authors', 'src'L [...]}, which is handled above
        # if none found ... ?
        if author_objs is None and "id" in data:
            author_objs = [data] # CONFIRM?
    if not author_objs:
        return {"fqids": [], "error": "no_authors_found", "status_code": resp.status_code}

    fqids: List[str] = []
    for author in author_objs:
        # prefer 'id' field if present:
        if isinstance(author, dict) and author.get("id"):
            fqids.append(author.get("id"))
        # fallback: maybe remote returns objects w/ 'fqid' or 'url'
        elif isinstance(author, dict) and author.get("fqid"):
            fqids.append(author.get("fqid"))
        elif isinstance(author, dict) and author.get("url"):
            fqids.append(author.get("url"))
        # otherwise skip
    fqids = list(dict.fromkeys(fqids))
    return {"fqids": fqids, "error": None, "status_code": resp.status_code}



def send_entry_to_remote_followers(author: Author, entry: Entry, payload: dict, is_update=False):
    """Send the given entry to the inbox of the appropriate remote followers of the given author."""

    results = []

    # Entry creation
    if not is_update:
        recipients = get_remote_recipients(author, entry) or []

        # Send entry to the appropriate remote recipients based on entry visibility
        for remote_author in recipients:
            if remote_author.user is not None:
                results.append({
                    "target": remote_author.fqid,
                    "inbox": None,
                    "ok": False,
                    "status_code": None,
                    "response_text": None,
                    "error": "target_is_local_author_skipped",
                })
                continue

            already_sent = DeliveryRecord.objects.filter(entry=entry, remote_author=remote_author).exists()
            if already_sent:
                results.append({
                    "target": remote_author.fqid,
                    "inbox": None,
                    "ok": False,
                    "status_code": None,
                    "response_text": None,
                    "error": "already_delivered",
                })
                continue
            
            res = send_to_inbox(remote_author, payload)
            results.append(res)
            # Track that this remote author has received the entry
            # DeliveryRecord.objects.create(entry=entry, remote_author=remote_author)
            # record delivery (use get_or_create to avoid IntegrityError)
            try:
                DeliveryRecord.objects.get_or_create(entry=entry, remote_author=remote_author)
            except Exception:
                # don't crash if DB write fails; keep result list
                pass

    # Entry update
    else:
        # Only send update to remote followers who received the original
        # records = DeliveryRecord.objects.filter(entry=entry)
        records = DeliveryRecord.objects.filter(entry=entry).select_related("remote_author")
        for record in records:
            remote_author = record.remote_author
            res = send_to_inbox(remote_author, payload)
            results.append(res)
            # send_to_inbox(record.remote_author, payload)

    return results

def find_foreign_node_for_author_fqid(author_fqid: str) -> ForeignNode:
    """
    Return a ForeignNode instance that matches the host of the given author fqid, or None.
    """
    try:
        parsed = urlparse(author_fqid)
        host_port = parsed.netloc  # e.g. remote-host or remote-host:8000
        node_base = f"{parsed.scheme}://{parsed.netloc}"
    except Exception:
        return None

    # for node in ForeignNode.objects.all():
    for node in ForeignNode.objects.filter(enabled=True):
        try:
            node_parsed = urlparse(node.url)
            node_netloc = node_parsed.netloc or node.url
            # exact netloc match (best)
            if node_netloc == host_port:
                return node
            # base-url prefix match (good)
            if node.url.rstrip("/").startswith(node_base):
                return node
            # fallback: netloc substring anywhere in node.url
            if host_port in node.url:
                return node
        except Exception:
            continue

    # final fallback: any node whose url contains the hostname without port
    hostname = host_port.split(":")[0]
    # return ForeignNode.objects.filter(url__icontains=hostname).first()
    return ForeignNode.objects.filter(url__icontains=hostname, enabled=True).first()


def fetch_remote_author_by_fqid(author_fqid: str) -> Dict[str, Any]:
    """
    Fetch a remote author's profile by their FQID.

    Strategy:
    1. Check if author already exists locally (return it if so)
    2. Parse FQID to get (node_base, author_id)
    3. Try GET request without authentication first
    4. If 401/403, fall back to authenticated request using ForeignNode credentials
    5. Store/update the author locally and return it

    Returns:
        Dict with 'author' (Author object) and 'error' (None or error message)
    """
    # ensure we look for fqid without trailing /
    author_fqid = author_fqid.strip().rstrip("/")
    print(author_fqid)
    # Check if author already exists locally
    existing_author = Author.objects.filter(fqid=author_fqid).first()
    if existing_author:
        return {"author": existing_author, "error": None}

    # Parse the FQID
    try:
        node_base, author_id = parse_author_fqid(author_fqid)
    except ValueError as e:
        return {"author": None, "error": f"Invalid FQID format: {str(e)}"}

    # Construct the API URL
    api_url = f"{node_base}/api/authors/{author_id}"

    headers = {
        "User-Agent": "peachpuff-node/1.0",
        "Accept": "application/json",
    }
    # Try without authentication first
    try:
        api_url += "/"
        print(api_url)
        resp = requests.get(api_url, headers=headers, timeout=10)
        print(resp)

        # If unauthorized/forbidden, try with authentication
        if resp.status_code in [401, 403]:
            foreign_node = find_foreign_node_for_author_fqid(author_fqid)
            if foreign_node:
                if not getattr(foreign_node, "enabled", True):
                    return {
                        "author": None,
                        "error": f"Node {node_base} is currently disabled by admin. Please enable the connection to fetch this author."
                    }
                auth = HTTPBasicAuth(foreign_node.username, foreign_node.password)
                resp = requests.get(api_url, headers=headers, auth=auth, timeout=10)
            else:
                return {
                    "author": None,
                    "error": f"Authentication required but node not connected. Please ask your admin to connect to {node_base}"
                }

        # Check if request was successful
        if resp.status_code == 404:
            return {"author": None, "error": "Author not found on remote node"}
        elif resp.status_code >= 400:
            return {"author": None, "error": f"Remote node returned error: {resp.status_code}"}

        # Parse the response
        print("before data")
        print(resp.content)
        data = resp.json()
        print("before data")
        print(data)
        data['id'] = data['id'].strip().rstrip("/")

        # Create or update the author locally
        author_data = {
            'fqid': data.get('id', author_fqid.strip().rstrip("/")),
            'host': data.get('host', node_base),
            'display_name': data.get('displayName', 'Unknown'),
            'github_url': data.get('github', ''),
            'profile_image': data.get('profileImage', ''),
            'web': data.get('web', author_fqid.replace('/api/', '/', 1)),
        }

        print(author_data['fqid'])

        # Create the author (remote authors have user=None)
        author, created = Author.objects.update_or_create(
            fqid=author_data['fqid'],
            defaults=author_data
        )

        return {"author": author, "error": None}

    except requests.Timeout:
        return {"author": None, "error": "Request timed out - remote node may be down"}
    except requests.ConnectionError:
        return {"author": None, "error": "Could not connect to remote node"}
    except requests.RequestException as e:
        return {"author": None, "error": f"Network error: {str(e)}"}
    except Exception as e:
        return {"author": None, "error": f"Unexpected error: {str(e)}"}
