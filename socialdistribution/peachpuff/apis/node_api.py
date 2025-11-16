"""
node_api.py

API endpoints for adding new nodes.

Endpoints:
- /service/api/nodes
    - POST [remote]: (our) url & username, password used to log in
"""


from django.contrib.contenttypes.models import ContentType
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from drf_spectacular.utils import extend_schema, OpenApiExample, OpenApiResponse
from drf_spectacular.types import OpenApiTypes

from ..serializers import NodeSerializer
from ..models import ForeignNode
from django.contrib.auth.models import User


@extend_schema(
    tags=["Nodes"],
    summary="Endpoint for adding nodes. Not authenticated.",
    description=(
        "POST: adds the incoming node to our foreign nodes.\n\n"
        "When to use: when an admin for a different node wants to add our node.\n\n"
        "Why to use: so that the nodes can add each other without manually changing database on both nodes.\n\n"
        "How to use: Send a POST request with our node URL, username, password.\n\n"
        "Example usage: POST http://127.0.0.1:8000/api/nodes\n\n"
    ),
    request=NodeSerializer,
     responses={
        201: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Other server successfully added",
            examples=[
                OpenApiExample(
                    "Node valid response",
                    value={"status": "completed"},
                    response_only=True,
                )
            ],
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Invalid message sent",
            examples=[
                OpenApiExample(
                    "Node invalid response",
                    value={"status": "Authentication credentials were not provided."},
                    response_only=True,
                )
            ],
        ),
        409: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Username already taken",
            examples=[
                OpenApiExample(
                    "Username already taken",
                    value={"status": "username taken"},
                    response_only=True,
                )
            ]
        )
    },
)
@api_view(["POST"])
def add_node(request: Request):
    print(request.data)
    serializer = NodeSerializer(data=request.data)
    if serializer.is_valid():
        username = serializer.validated_data.get("username")
        if User.objects.filter(username=username).exists():
            return Response(data=request.data, status=status.HTTP_409_CONFLICT)
        else:
            serializer.save()
        return Response(data=request.data,
                        status=status.HTTP_201_CREATED)
    else:
        print(serializer.errors)
        return Response(serializer.errors,
                        status=status.HTTP_400_BAD_REQUEST)
