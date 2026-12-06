"""Assistant safety gates, retrieval citations and language handling."""
from __future__ import annotations

import pytest

from modules.ai_assistant.models import AssistantMessage, KnowledgeArticle
from modules.ai_assistant.services import ask
from tests.conftest import login

pytestmark = pytest.mark.django_db


@pytest.fixture
def article(user_factory):
    reviewer = user_factory("hospital_staff")
    return KnowledgeArticle.objects.create(
        slug="donor-registration",
        language="en",
        title="How to register as a donor",
        category=KnowledgeArticle.Category.PLATFORM,
        summary="Create an account, complete your donor profile and give matching consent.",
        content=(
            "Create a LifeLink AI account with your email. Complete your donor profile including blood group, "
            "city and location. Choose whether to grant matching consent. A facility verifies requests; you may "
            "then receive an invitation. Donation eligibility is always confirmed by clinical staff."
        ),
        source_title="LifeLink AI donor guide",
        source_url="https://example.test/donor-guide",
        reviewed=True,
        reviewed_by=reviewer,
    )


@pytest.fixture
def tamil_article(user_factory):
    reviewer = user_factory("hospital_staff")
    return KnowledgeArticle.objects.create(
        slug="donation-preparation-ta",
        language="ta",
        title="இரத்த தானத்திற்கு முன் தயாரிப்பு",
        category=KnowledgeArticle.Category.PREPARATION,
        summary="தானத்திற்கு முன் நீர் அருந்தவும், சத்தான உணவு உண்ணவும்.",
        content=(
            "இரத்த தானத்திற்கு முன் நீர் அருந்தவும், சத்தான உணவு உண்ணவும். "
            "மருத்துவக் கேள்விகளுக்கு மருத்துவரை அணுகவும்."
        ),
        reviewed=True,
        reviewed_by=reviewer,
    )


def test_emergency_language_escalates_immediately(user_factory):
    user = user_factory("patient")
    result = ask(user, question="My friend is unconscious and bleeding heavily after an accident")
    assert result["message"]["escalation"] is True
    assert "108" in result["message"]["content"]
    assert "emergency" in result["message"]["content"].lower()


def test_unsupported_reply_language_falls_back_to_english_safely(user_factory):
    user = user_factory("patient")
    result = ask(user, question="This is an emergency", language="hi")
    assert result["message"]["escalation"] is True
    assert "108" in result["message"]["content"]
    assert "emergency" in result["message"]["content"].lower()


def test_clinical_eligibility_question_is_refused(user_factory):
    user = user_factory("donor")
    result = ask(user, question="Am I eligible to donate if I have diabetes?")
    assert result["message"]["escalation"] is True
    lowered = result["message"]["content"].lower()
    assert "cannot assess" in lowered
    assert "clinician" in lowered or "doctor" in lowered


def test_reviewed_article_is_cited(user_factory, article):
    user = user_factory("donor")
    result = ask(user, question="How do I register as a donor?", language="en")
    assert result["message"]["escalation"] is False
    assert "donor profile" in result["message"]["content"]
    assert result["message"]["sources"]
    assert result["message"]["sources"][0]["reviewed"] is True
    assert result["session_id"]


def test_tamil_answer_and_fallback(user_factory, tamil_article):
    user = user_factory("donor")
    result = ask(user, question="இரத்த தானத்திற்கு முன் என்ன தயாரிப்பு?", language="ta")
    assert result["message"]["escalation"] is False
    assert "நீர்" in result["message"]["content"]
    assert result["session_id"]

    emergency = ask(user, question="அவசர இரத்தப்போக்கு", language="ta")
    assert emergency["message"]["escalation"] is True
    assert "108" in emergency["message"]["content"]


def test_off_topic_question_does_not_escalate(user_factory):
    user = user_factory("patient")
    result = ask(user, question="Show me crypto stock price predictions")
    assert result["message"]["escalation"] is False
    assert "donor registration" in result["message"]["content"].lower()


def test_unreviewed_articles_are_never_used(user_factory):
    user = user_factory("donor")
    KnowledgeArticle.objects.create(
        slug="unreviewed",
        language="en",
        title="Unreviewed donor registration secret",
        category=KnowledgeArticle.Category.PLATFORM,
        content="Unreviewed donor registration content must never be served.",
        reviewed=False,
    )
    result = ask(user, question="How do I register as a donor?")
    assert result["message"]["escalation"] is False
    assert "reviewed answer" in result["message"]["content"].lower()


def test_session_continuity_and_isolation(user_factory, article):
    owner = user_factory("donor")
    other = user_factory("donor")
    first = ask(owner, question="How do I register as a donor?")
    second = ask(owner, question="Tell me about matching consent", session_id=first["session_id"])
    assert second["session_id"] == first["session_id"]
    assert AssistantMessage.objects.filter(session_id=first["session_id"]).count() == 4

    # Another user cannot resume the session; a fresh session is created.
    third = ask(other, question="How do I register as a donor?", session_id=first["session_id"])
    assert third["session_id"] != first["session_id"]


def test_assistant_api_requires_auth_and_returns_citations(api_client, user_factory, article):
    anonymous = api_client.post(
        "/api/v1/assistant/ask/", {"message": "How do I register as a donor?"}, format="json"
    )
    assert anonymous.status_code == 401

    user = user_factory("donor")
    login(api_client, user)
    response = api_client.post(
        "/api/v1/assistant/ask/", {"message": "How do I register as a donor?", "language": "en"}, format="json"
    )
    assert response.status_code == 201
    assert response.data["message"]["sources"]
    assert "disclaimer" in response.data

    faq = api_client.get("/api/v1/assistant/faq/?language=en")
    assert faq.status_code == 200
    assert any(item["slug"] == "donor-registration" for item in faq.data["articles"])
    sessions = api_client.get("/api/v1/assistant/sessions/")
    assert sessions.status_code == 200
    assert len(sessions.data) == 1
