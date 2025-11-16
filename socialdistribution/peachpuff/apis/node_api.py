"""
node_api.py

API endpoints for adding new nodes.

Endpoints:
- /service/api/nodes
    - POST [remote]: (our) url & username, password used to log in
"""


from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from drf_spectacular.utils import extend_schema, OpenApiExample, OpenApiResponse
from drf_spectacular.types import OpenApiTypes

from ..serializers import NodeSerializer
from django.contrib.auth.models import User
from ..models import ForeignNode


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
            description="Node successfully added",
            examples=[
                OpenApiExample(
                    "Successful response",
                    value={"url": "node-a.example.com",
                           "username": "nodeA",
                           "password": "pass123"
                           },
                    response_only=True,
                )
            ],
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Validation error",
            examples=[
                OpenApiExample(
                    "Invalid URL",
                    value={"url": ["URL must start with http://"]},
                    response_only=True,
                ),
                OpenApiExample(
                    "Username taken",
                    value={"username": ["Username is already taken. Please choose another."]},
                    response_only=True,
                ),
            ],
        )
    }
)
@api_view(["POST"])
def add_node(request: Request):
    serializer = NodeSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(data=request.data,
                        status=status.HTTP_201_CREATED)
    else:
        return Response(serializer.errors,
                        status=status.HTTP_400_BAD_REQUEST)
