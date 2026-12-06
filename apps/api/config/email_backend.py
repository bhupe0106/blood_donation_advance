import os
import resend

from django.core.mail.backends.base import BaseEmailBackend


class ResendEmailBackend(BaseEmailBackend):

    def send_messages(self, email_messages):

        if not email_messages:
            return 0

        resend.api_key = os.environ["RESEND_API_KEY"]

        sent_count = 0

        for message in email_messages:

            try:
                params = {
                    "from": message.from_email,
                    "to": message.to,
                    "subject": message.subject,
                    "text": message.body,
                }

                for content, mimetype in getattr(
                    message, "alternatives", []
                ):
                    if mimetype == "text/html":
                        params["html"] = content

                resend.Emails.send(params)

                sent_count += 1

            except Exception:
                if not self.fail_silently:
                    raise

        return sent_count
