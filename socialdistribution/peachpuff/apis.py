from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from rest_framework.authentication import SessionAuthentication, BasicAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from .models import Author
from django.contrib.auth.models import User
from .serializers import AuthorSerializer, EntrySerializer

@api_view(['GET', 'PUT'])
def handle_author_profile(request, AUTHOR_SERIAL):
    """
    GET: Return public JSON representation of an author's profile.
    PUT: Update the authenticated author's profile information. 
    Endpoint: /service/api/authors/<AUTHOR_SERIAL>/
    """
    author = get_object_or_404(Author, pk=AUTHOR_SERIAL)

    if request.method == 'GET':
        serializer = AuthorSerializer(author, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    elif request.method == 'PUT':
        # Prevent users from updating another author's profile
        if request.user != author.user:
            return Response({'error': 'Permission denied — cannot edit another authors profile'}, status=status.HTTP_403_FORBIDDEN)

        # Ensure user input is valid, then update the author fields
        serializer = AuthorSerializer(author, data=request.data, partial=True, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        
        # If user input is invalid, return 400 error
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'DELETE', 'PUT'])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([IsAuthenticated])
def handle_author_entry(request, AUTHOR_SERIAL, ENTRY_SERIAL):
    # service/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}
    # GET: (local and remote) get public entry whos serial is ENTRY_SERIAL
    #   friends only entries must be authenticated
    # DElETE: (local) removes a local entry, must be authenticated locally
    # PUT: (local) update an entry, local entries must be authenticated locally
    author = get_object_or_404(Author, pk=AUTHOR_SERIAL)
    if request.user != author.user:
            return Response({'error': 'Permission denied — cannot post as another author'}, status=403)
    if request.method == 'GET':
        pass
    elif request.method == 'DELETE':
        pass
    elif request.method == 'PUT':
        pass


@api_view(['GET'])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([IsAuthenticated])
def handle_entry(request, ENTRY_FQID):
    # service/api/entries/{ENTRY_FQID}
    # GET: (local and remote) get public entry  whos URL is ENTRY_FQID
    # friends only must be authenticated
    pass


@api_view(['GET', 'POST'])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([IsAuthenticated])
def handle_author_entries(request, AUTHOR_SERIAL):
    # service/api/authors/{AUTHOR_SERIAL}/entries/
    # GET: (local and remote) gets all entries from author (paginated)
    # POST: (local) creates a new entry
    if request.method == 'GET':
        pass
    elif request.method == 'POST': # where we create an entry
        author = get_object_or_404(Author, pk=AUTHOR_SERIAL)
        if request.user != author.user:
            return Response({'error': 'Permission denied — cannot post as another author'}, status=403)
        serializer = EntrySerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(author=author)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# --------------------------------
# Image entries; encoded as base64
# --------------------------------


@api_view(['GET'])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([IsAuthenticated])
def get_author_image_entry(request, AUTHOR_SERIAL, ENTRY_SERIAL):
    # service/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/image
    pass

@api_view(['GET'])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([IsAuthenticated])
def get_image_entry(request, ENTRY_FQID):
    # service/api/entries/{ENTRY_FQID}/image
    pass
