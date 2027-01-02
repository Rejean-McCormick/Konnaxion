"""Read-only Smart Vote reading endpoints."""

from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.exceptions import NotFound, PermissionDenied
from konnaxion.smart_vote.services.report_delivery import acknowledge, notices
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status

from konnaxion.smart_vote.services.reading_service import build_ethikos_topic_reading


class EthikosTopicReadingView(APIView):
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get(self, request, topic_id: int):
        payload = build_ethikos_topic_reading(topic_id, viewer=request.user)
        if payload is None:
            return Response(
                {
                    "detail": (
                        "No Smart Vote reading context is bound to this Ethikos topic."
                    )
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        response = Response(payload)
        response["Cache-Control"] = "private, no-store"
        return response


class ReportNoticeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, topic_id: int):
        try:
            reports = notices(topic_id, request.user)
        except PermissionError as exc:
            raise PermissionDenied() from exc
        response = Response({"notices": reports})
        response["Cache-Control"] = "private, no-store"
        return response

    def post(self, request, topic_id: int, report_id):
        try:
            received_at = acknowledge(topic_id, report_id, request.user)
        except PermissionError as exc:
            raise PermissionDenied() from exc
        if received_at is None:
            raise NotFound()
        return Response({"id": str(report_id), "acknowledged_at": received_at})
