"""Assistant history must stay private across users, organizations and sessions."""

from unittest.mock import patch

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.assistant.models import AssistantChatMessage, AssistantConversation
from apps.authentication.models import User
from apps.organizations.models import Organization


@pytest.fixture
def people(db):
    first = Organization.objects.create(name='Assistant A', sector='Taʼlim')
    second = Organization.objects.create(name='Assistant B', sector='Moliya')
    return (
        User.objects.create_user(username='assistant_a', password='Password123!', organization=first),
        User.objects.create_user(username='assistant_colleague', password='Password123!', organization=first),
        User.objects.create_user(username='assistant_b', password='Password123!', organization=second),
    )


@pytest.mark.django_db
def test_conversation_lifecycle_and_isolation(people):
    owner, colleague, outsider = people
    client = APIClient()
    client.force_authenticate(user=owner)
    first = client.post(reverse('assistant-message'), {'message': 'RTO nima?', 'current_page': 'bia'}, format='json')
    assert first.status_code == 200
    conversation_id = first.data['conversation_id']
    assert first.data['route'] in {'faq', 'navigation'}
    assert AssistantChatMessage.objects.filter(conversation_id=conversation_id).count() == 2

    second = client.post(reverse('assistant-message'), {
        'message': 'Risklar qayerda?', 'conversation_id': conversation_id,
    }, format='json')
    assert second.status_code == 200
    assert second.data['conversation_id'] == conversation_id
    assert AssistantChatMessage.objects.filter(conversation_id=conversation_id).count() == 4

    detail = reverse('assistant-conversation', args=[conversation_id])
    assert len(client.get(detail).data['messages']) == 4
    assert client.get(reverse('assistant-conversations')).data['results'][0]['id'] == conversation_id
    assert client.get(detail)['Cache-Control'] == 'private, no-store'

    for person in (colleague, outsider):
        another = APIClient()
        another.force_authenticate(user=person)
        assert another.get(reverse('assistant-conversations')).data['results'] == []
        assert another.get(detail).status_code == 404
        assert another.delete(detail).status_code == 404
        assert another.post(reverse('assistant-message'), {
            'message': 'Davom ettir', 'conversation_id': conversation_id,
        }, format='json').status_code == 404

    assert client.delete(detail).status_code == 204
    assert not AssistantConversation.objects.filter(pk=conversation_id).exists()
    assert not AssistantChatMessage.objects.filter(conversation_id=conversation_id).exists()
    assert client.get(detail).status_code == 404
    assert client.post(reverse('assistant-message'), {
        'message': 'Davom ettir', 'conversation_id': conversation_id,
    }, format='json').status_code == 404


@pytest.mark.django_db
def test_history_is_sent_only_from_selected_conversation(people):
    owner = people[0]
    client = APIClient()
    client.force_authenticate(user=owner)
    first = client.post(reverse('assistant-message'), {'message': 'RTO nima?'}, format='json').data['conversation_id']
    second = client.post(reverse('assistant-message'), {'message': 'RPO nima?'}, format='json').data['conversation_id']
    with patch('apps.assistant.views.respond', return_value={
        'answer': 'Qisqa javob', 'source_links': [], 'suggested_actions': [], 'route': 'model',
    }) as resolver:
        response = client.post(reverse('assistant-message'), {
            'message': 'Batafsil?', 'conversation_id': first,
        }, format='json')
    assert response.status_code == 200
    history = resolver.call_args.kwargs['history']
    assert [row['text'] for row in history if row['role'] == 'user'] == ['RTO nima?']
    assert second != first


@pytest.mark.django_db
def test_conversation_title_is_a_compact_single_line(people):
    client = APIClient()
    client.force_authenticate(user=people[0])
    response = client.post(reverse('assistant-message'), {
        'message': '  BIA bo\'yicha\n\n keyingi qadam   nima?  ',
    }, format='json')
    assert response.status_code == 200
    conversation = AssistantConversation.objects.get(pk=response.data['conversation_id'])
    assert conversation.title == "BIA bo'yicha keyingi qadam nima?"


@pytest.mark.django_db
def test_untrusted_page_context_is_not_sent_to_model(people):
    client = APIClient()
    client.force_authenticate(user=people[0])
    with patch('apps.assistant.views.respond', return_value={
        'answer': 'Qisqa javob', 'source_links': [], 'suggested_actions': [], 'route': 'model',
    }) as resolver:
        response = client.post(reverse('assistant-message'), {
            'message': 'Tushuntiring', 'current_page': 'private-org=other\n' * 300,
        }, format='json')
    assert response.status_code == 200
    assert resolver.call_args.args[2] == ''


@pytest.mark.django_db
def test_anonymous_invalid_and_csrf(people):
    owner = people[0]
    client = APIClient(enforce_csrf_checks=True)
    assert client.get(reverse('assistant-conversations')).status_code == 403
    assert client.post(reverse('assistant-message'), {'message': 'RTO nima?'}, format='json').status_code == 403
    client.force_login(owner)
    assert client.post(reverse('assistant-message'), {'message': 'RTO nima?'}, format='json').status_code == 403
    csrf = client.get(reverse('auth-csrf')).data['csrfToken']
    response = client.post(reverse('assistant-message'), {'message': 'RTO nima?'}, format='json', HTTP_X_CSRFTOKEN=csrf)
    assert response.status_code == 200
    detail = reverse('assistant-conversation', args=[response.data['conversation_id']])
    assert client.delete(detail).status_code == 403
    assert client.delete(detail, HTTP_X_CSRFTOKEN=csrf).status_code == 204
    assert client.post(reverse('assistant-message'), {
        'message': 'X', 'conversation_id': 'not-a-uuid',
    }, format='json', HTTP_X_CSRFTOKEN=csrf).status_code == 400
