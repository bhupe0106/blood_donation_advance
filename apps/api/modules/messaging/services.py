"""Messaging access rules."""
from __future__ import annotations

from common.exceptions import DomainError
from modules.blood_requests.models import BloodRequest, DonorResponse
from modules.facilities.services import staff_membership
from modules.messaging.models import Conversation


def can_message_request(user, request_obj: BloodRequest) -> bool:
    if user.has_role("super_admin", "regional_admin"):
        return True
    if request_obj.requester_id == user.id or request_obj.assigned_coordinator_id == user.id:
        return True
    if staff_membership(user, request_obj.facility):
        return True
    return DonorResponse.objects.filter(
        request=request_obj,
        donor__user=user,
        status__in=[DonorResponse.Status.ACCEPTED, DonorResponse.Status.COMPLETED],
    ).exists()


def require_conversation_access(user, conversation: Conversation) -> None:
    if not can_message_request(user, conversation.request):
        raise DomainError("You are not a participant in this conversation.", code="conversation_access_denied", status_code=403)


def get_or_create_conversation(request_obj: BloodRequest, user) -> Conversation:
    if not can_message_request(user, request_obj):
        raise DomainError("You are not a participant in this request.", code="conversation_access_denied", status_code=403)
    conversation, _ = Conversation.objects.get_or_create(request=request_obj)
    conversation.participants.add(user)
    return conversation
