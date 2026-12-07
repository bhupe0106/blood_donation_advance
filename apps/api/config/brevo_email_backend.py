import os
import json
import logging

from urllib.request import Request, urlopen
from email.utils import parseaddr
from django.core.mail.backends.base import BaseEmailBackend

logger = logging.getLogger(__name__)


class BrevoEmailBackend(BaseEmailBackend):

    def send_messages(self, email_messages):

        if not email_messages:
            return 0

        api_key = os.environ["BREVO_API_KEY"]
        sent_count = 0

        for message in email_messages:

            try:
                sender_name, sender_email = parseaddr(
                    message.from_email
                )

                payload = {
                    "sender": {
                        "name": sender_name or "LifeLink AI",
                        "email": sender_email
                    },
                    "to": [
                        {"email": email}
                        for email in message.to
                    ],
                    "subject": message.subject,
                    "textContent": message.body
                }

                for content, mimetype in getattr(
                    message, "alternatives", []
                ):
                    if mimetype == "text/html":
                        payload["htmlContent"] = content

                request = Request(
                    "https://api.brevo.com/v3/smtp/email",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={
                        "api-key": api_key,
                        "Content-Type": "application/json",
                        "Accept": "application/json"
                    },
                    method="POST"
                )

                with urlopen(request, timeout=30) as response:
                    if 200 <= response.status < 300:
                        sent_count += 1

            except Exception:
                logger.exception("Brevo email delivery failed")

                if not self.fail_silently:
                    raise

        return sent_count
