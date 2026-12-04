"""Private, user-owned Assistant conversation history."""

import uuid

from django.conf import settings
from django.db import models


class AssistantConversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey('organizations.Organization', on_delete=models.CASCADE)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at', '-created_at']
        indexes = [models.Index(fields=['owner', 'organization', '-updated_at'], name='assistant_owner_recent')]


class AssistantChatMessage(models.Model):
    ROLE_USER = 'user'
    ROLE_ASSISTANT = 'assistant'
    conversation = models.ForeignKey(AssistantConversation, related_name='messages', on_delete=models.CASCADE)
    role = models.CharField(max_length=10, choices=[(ROLE_USER, 'User'), (ROLE_ASSISTANT, 'Assistant')])
    text = models.TextField()
    links = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']
        indexes = [models.Index(fields=['conversation', 'id'], name='assistant_thread_order')]
