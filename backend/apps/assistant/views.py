from rest_framework import status, views
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from apps.authentication.permissions import IsTenantMember
from .services import respond


class AssistantMessageView(views.APIView):
    """Authenticated, tenant-scoped assistant entry point."""
    permission_classes = [IsTenantMember]

    def post(self, request):
        message = request.data.get("message", "")
        current_page = request.data.get("current_page", "")
        if not isinstance(message, str) or not isinstance(current_page, str):
            raise ValidationError({"detail": "message va current_page matn bo‘lishi kerak."})
        return Response(respond(request, message, current_page), status=status.HTTP_200_OK)
