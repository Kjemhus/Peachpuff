from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.shortcuts import get_object_or_404


@api_view(['GET', 'DELETE', 'PUT'])
def handle_author_entry(request, AUTHOR_SERIAL, ENTRY_SERIAL):
    # service/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}
    # GET: (local and remote) get public entry whos serial is ENTRY_SERIAL
    #   friends only entries must be authenticated
    # DElETE: (local) removes a local entry, must be authenticated locally
    # PUT: (local) update an entry, local entries must be authenticated locally
    author = get_object_or_404(AUTHOR_SERIAL, id=AUTHOR_SERIAL)
    entry = get_object_or_404(
    if request.method == 'GET':
        pass
    elif request.method == 'DELETE':
        pass
    elif request.method == 'PUT':
        pass


@api_view(['GET'])
def handle_entry(request, ENTRY_FQID):
    # service/api/entries/{ENTRY_FQID}
    # GET: (local and remote) get public entry  whos URL is ENTRY_FQID
    # friends only must be authenticated
    pass


@api_view(['GET', 'POST'])
def handle_author_entries(request, AUTHOR_SERIAL):
    # service/api/authors/{AUTHOR_SERIAL}/entries/
    # GET: (local and remote) gets all entries from author (paginated)
    # POST: (local) creates a new entry
    if request.method == 'GET':
        pass
    elif request.method == 'POST':
        pass

# Image entries; encoded as base64

@api_view(['GET'])
def get_author_image_entry(request, AUTHOR_SERIAL, ENTRY_SERIAL):
    # service/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/image
    pass

@api_view(['GET'])
def get_image_entry(request, ENTRY_FQID):
    # service/api/entries/{ENTRY_FQID}/image
    pass
