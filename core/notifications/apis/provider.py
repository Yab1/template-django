import logging
import secrets

from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.notifications.constants import OPENAPI_TAG_NOTIFICATIONS
from core.notifications.services.delivery_report import notification_delivery_report

logger = logging.getLogger(__name__)

_SCHEMA = {
    "tags": [OPENAPI_TAG_NOTIFICATIONS],
    "auth": [],
    "request": None,
    "responses": {200: None, 403: None},
    "summary": "AfroMessage delivery report (provider callback)",
}


class AfroMessageDeliveryReportApi(APIView):
    """AfroMessage reports each SMS's fate here. ``?secret=`` must match ``AFRO_MESSAGE_CALLBACK_SECRET``.

    The message id and status are read from the query string or the body, as
    ``message_id``, ``messageId`` or ``id``, and ``status``.
    """

    authentication_classes = ()
    permission_classes = [AllowAny]
    # Reports come in bursts after a campaign; the secret guards this, not the anonymous rate limit.
    throttle_classes = ()

    @extend_schema(operation_id="notifications_afromessage_report_get", **_SCHEMA)
    def get(self, request) -> Response:
        return self._report(request)

    @extend_schema(operation_id="notifications_afromessage_report_post", **_SCHEMA)
    def post(self, request) -> Response:
        return self._report(request)

    def _report(self, request) -> Response:
        expected = settings.AFRO_MESSAGE_CALLBACK_SECRET
        given = request.query_params.get("secret", "")
        if not expected or not secrets.compare_digest(given.encode(), expected.encode()):
            raise PermissionDenied("Bad callback secret.")
        params = request.query_params.dict()
        body = request.data
        params.update(body.dict() if hasattr(body, "dict") else body if isinstance(body, dict) else {})
        ref = next((str(params[key]) for key in ("message_id", "messageId", "id") if params.get(key)), "")
        if not ref:
            logger.warning("AfroMessage report without a message id; keys: %s", sorted(params))
        notification_delivery_report(provider_ref=ref, status=str(params.get("status") or ""))
        return Response({"received": True})
