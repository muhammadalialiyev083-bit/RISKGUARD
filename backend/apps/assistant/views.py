"""Session-authenticated, private Assistant conversations."""

import uuid

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status, views
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.authentication.permissions import IsTenantMember
from .models import AssistantChatMessage, AssistantConversation
from .services import respond

ALLOWED_PAGES = {
    'dashboard', 'reports', 'organizations', 'processes', 'assets', 'providers',
    'bia', 'risks', 'engine', 'strategies', 'simulation', 'incidents', 'plans',
    'tasks', 'audit', 'iso22301', 'settings',
}


def conversation_title(message):
    """Keep personal-history labels compact even when a question has line breaks."""
    return ' '.join(message.split())[:100] or 'Yangi suhbat'


class PrivateAssistantView(views.APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsTenantMember]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not request.user.organization_id:
            raise PermissionDenied('Assistant uchun tashkilotga aʼzolik kerak.')

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'private, no-store'
        return response

    def conversations(self, request):
        return AssistantConversation.objects.filter(
            owner=request.user, organization_id=request.user.organization_id,
        )

    def conversation(self, request, conversation_id):
        return get_object_or_404(self.conversations(request), pk=conversation_id)


class AssistantMessageView(PrivateAssistantView):
    """Create a new conversation on first successful answer, or continue one owned by this user."""

    def post(self, request):
        message = request.data.get('message', '')
        current_page = request.data.get('current_page', '')
        conversation_id = request.data.get('conversation_id')
        if not isinstance(message, str) or not isinstance(current_page, str):
            raise ValidationError({'detail': 'message va current_page matn bo‘lishi kerak.'})
        current_page = current_page if current_page in ALLOWED_PAGES else ''
        if not isinstance(conversation_id, (str, type(None))) or conversation_id == '':
            raise ValidationError({'conversation_id': 'Suhbat identifikatori noto‘g‘ri.'})
        if conversation_id is not None:
            try:
                conversation_id = uuid.UUID(conversation_id)
            except ValueError as exc:
                raise ValidationError({'conversation_id': 'Suhbat identifikatori noto‘g‘ri.'}) from exc
            conversation = self.conversation(request, conversation_id)
            history = list(conversation.messages.order_by('-id').values('role', 'text')[:4])
            history.reverse()
        else:
            history = []

        result = respond(request, message, current_page, history=history)
        if result['route'] in {'validation', 'limit'}:
            return Response({**result, 'conversation_id': str(conversation_id) if conversation_id else None})

        with transaction.atomic():
            if conversation_id is not None:
                conversation = get_object_or_404(
                    self.conversations(request).select_for_update(), pk=conversation_id,
                )
            else:
                conversation = AssistantConversation.objects.create(
                    organization_id=request.user.organization_id, owner=request.user,
                    title=conversation_title(message),
                )
            AssistantChatMessage.objects.bulk_create([
                AssistantChatMessage(conversation=conversation, role='user', text=message.strip()),
                AssistantChatMessage(conversation=conversation, role='assistant', text=result['answer'],
                                     links=result.get('source_links', [])),
            ])
            conversation.save(update_fields=['updated_at'])
        return Response({**result, 'conversation_id': str(conversation.pk)}, status=status.HTTP_200_OK)


class AssistantConversationsView(PrivateAssistantView):
    def get(self, request):
        raw_offset = request.query_params.get('offset', '0')
        if not raw_offset.isdigit() or int(raw_offset) > 10000:
            raise ValidationError({'offset': 'Noto‘g‘ri sahifa.'})
        offset = int(raw_offset)
        rows = list(self.conversations(request)[offset:offset + 31])
        return Response({
            'results': [{
                'id': str(row.pk), 'title': row.title, 'updated_at': row.updated_at.isoformat(),
            } for row in rows[:30]],
            'next_offset': offset + 30 if len(rows) > 30 else None,
        })


class AssistantConversationView(PrivateAssistantView):
    def get(self, request, conversation_id):
        conversation = self.conversation(request, conversation_id)
        return Response({
            'id': str(conversation.pk), 'title': conversation.title,
            'messages': [{
                'id': row.pk, 'role': row.role, 'text': row.text, 'links': row.links,
            } for row in conversation.messages.all()],
        })

    def delete(self, request, conversation_id):
        self.conversation(request, conversation_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
