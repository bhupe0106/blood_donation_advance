"""Assistant API."""
from __future__ import annotations

from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from common.exceptions import NotFoundError
from modules.ai_assistant.models import AssistantSession, KnowledgeArticle
from modules.ai_assistant.services import SUGGESTIONS, ask, normalise_language


class AskSerializer(serializers.Serializer):
    message = serializers.CharField(min_length=1, max_length=1000)
    language = serializers.ChoiceField(choices=["en", "ta", "hi"], default="en")
    session_id = serializers.UUIDField(required=False, allow_null=True)


class ArticleSerializer(serializers.ModelSerializer):
    class Meta:
        model = KnowledgeArticle
        fields = ["id", "slug", "language", "title", "category", "summary", "content", "source_title", "source_url", "reviewed"]


class AssistantAskView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "assistant"

    def post(self, request):
        serializer = AskSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = ask(
            request.user,
            question=serializer.validated_data["message"],
            language=serializer.validated_data["language"],
            session_id=str(serializer.validated_data["session_id"]) if serializer.validated_data.get("session_id") else None,
        )
        return Response(result, status=status.HTTP_201_CREATED)


class FAQView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        language = normalise_language(request.query_params.get("language", "en"))
        articles = KnowledgeArticle.objects.filter(reviewed=True, language=language).order_by("category", "title")
        if not articles.exists() and language != "en":
            articles = KnowledgeArticle.objects.filter(reviewed=True, language="en").order_by("category", "title")
        return Response(
            {
                "language": language,
                "articles": ArticleSerializer(articles, many=True).data,
                "suggestions": SUGGESTIONS.get(language, SUGGESTIONS["en"]),
            }
        )


class SessionListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        sessions = AssistantSession.objects.filter(user=request.user)[:20]
        return Response(
            [
                {"id": str(session.id), "language": session.language, "updated_at": session.updated_at, "created_at": session.created_at}
                for session in sessions
            ]
        )


class SessionDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, session_id):
        session = AssistantSession.objects.filter(id=session_id, user=request.user).first()
        if not session:
            raise NotFoundError("Assistant session not found.")
        messages = session.messages.all()[:200]
        return Response(
            {
                "id": str(session.id),
                "language": session.language,
                "messages": [
                    {
                        "id": str(m.id),
                        "role": m.role,
                        "content": m.content,
                        "sources": m.sources,
                        "escalation": m.escalation,
                        "created_at": m.created_at,
                    }
                    for m in messages
                ],
            }
        )
