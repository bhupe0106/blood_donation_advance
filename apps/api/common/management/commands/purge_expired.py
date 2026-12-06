"""Operational cleanup command."""
from django.core.management.base import BaseCommand
from django.utils import timezone

from common.models import IdempotencyKey
from modules.accounts.models import PhoneOTP, VerificationToken


class Command(BaseCommand):
    help = "Delete expired verification tokens, OTPs and idempotency keys."

    def handle(self, *args, **options):
        now = timezone.now()
        tokens = VerificationToken.objects.filter(expires_at__lt=now).delete()[0]
        otps = PhoneOTP.objects.filter(expires_at__lt=now).delete()[0]
        keys = IdempotencyKey.objects.filter(expires_at__lt=now).delete()[0]
        self.stdout.write(self.style.SUCCESS(f"Removed tokens={tokens} otps={otps} idempotency_keys={keys}"))
