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
from rest_framework.permissions import IsAuthenticated
from rest_framework.authentication import BasicAuthentication

from drf_spectacular.utils import OpenApiParameter, extend_schema, OpenApiExample, OpenApiResponse
from drf_spectacular.types import OpenApiTypes
from rest_framework.views import APIView

from ..serializers import NodeSerializer
from django.contrib.auth.models import User
from ..models import ForeignNode

class NodeView(APIView):
    """
    Adding and removing nodes
    """
    authentication_classes = []
    permission_classes = []

    def get_authenticators(self):
        if self.request and self.request.method == "DELETE":
            return [BasicAuthentication()]
        else:
            return []

    def get_permissions(self):
        if self.request and self.request.method == "DELETE":
            return [IsAuthenticated()]
        else:
            return []


    @extend_schema(
        tags=["Nodes"],
        summary="Endpoint for adding nodes",
        description=(
            "POST: adds the incoming node to our foreign nodes. Not authenticated.\n\n"
            "When to use: when an admin for a different node wants to add our node.\n\n"
            "Why to use: so that the nodes can add each other without manually changing database on both nodes.\n\n"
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
                        value={"url": ["URL must start with http:// or https://"]},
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
    def post(self, request: Request):
        serializer = NodeSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(data=request.data,
                            status=status.HTTP_201_CREATED)
        else:
            return Response(serializer.errors,
                        status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(
        tags=["Nodes"],
        summary="Endpoint for removing nodes",
        description=(
            "DELETE: removes a certain URL. HTTP basic auth.\n\n"
            "When to use: if an admin on Node A no longer wants to talk to this node, we requets that we get deleted from Node B\n\n"
            "Why to use: so that we can ensure 2 nodes are fully up to date with the status of their communication.\n\n"
        ),
        request=None,
        parameters=[
            OpenApiParameter(
                name="url",
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
                description="URL to delete",
                required=True,
            )
        ],
        responses={
            204: OpenApiResponse(description="Node deleted"),
            400: OpenApiResponse(description="Invalid URL"),
            401: OpenApiResponse(description="Authentication required"),
            403: OpenApiResponse(description="your credentials don't match the URL"),
            404: OpenApiResponse(description="Node not found"),
        }
    )
    def delete(self, request: Request):
        # authenticate
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required"}, status=status.HTTP_401_UNAUTHORIZED)
        url = request.query_params.get("url")
        if not url:
            return Response({"detail": "No URL specified"}, status=status.HTTP_400_BAD_REQUEST)
        url = str(url)
        if not url.startswith("http://") or not url.startswith("https://"):
            return Response({"detail": "URL must start with http:// or https://"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            node = ForeignNode.objects.get(url=url)
        except ForeignNode.DoesNotExist:
            return Response({"detail": "Node not found"}, status=status.HTTP_404_NOT_FOUND)
        print(node.user.username)
        print(request.user.username)
        if node.user.username != request.user.username:
            return Response({"detail": "You are not the owner"}, status=status.HTTP_403_FORBIDDEN)

        node.user.delete()
        node.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
