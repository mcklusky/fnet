"""SMS through Brevo. Messages are queued in the outbox, then sent by `manage.py send_sms`."""
import json
import re
import urllib.error
import urllib.request

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import SmsMessage

MAX_ATTEMPTS = 5


def to_international(phone: str) -> str | None:
    """Ghana numbers: 0241234567 / +233 24 123 4567 / 233241234567 -> 233241234567. None if not valid."""
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 10 and digits.startswith("0"):
        digits = "233" + digits[1:]
    return digits if len(digits) == 12 and digits.startswith("233") else None


def queue_sms(*, phone: str, body: str, transaction=None) -> SmsMessage:
    """Call inside the same database transaction as the posting, so the receipt is never lost or doubled."""
    to = to_international(phone)
    msg = SmsMessage(to=to or (phone or "")[:20], body=body, transaction=transaction)
    if not to:
        msg.status, msg.last_error = SmsMessage.Status.FAILED, "Not a valid Ghana phone number"
    msg.save()
    return msg


def _brevo_send(msg: SmsMessage) -> str:
    """POST one transactional SMS. Returns Brevo's message id. Raises on any failure."""
    cfg = settings.BREVO
    payload = json.dumps({"sender": cfg["SMS_SENDER"], "recipient": msg.to, "content": msg.body,
                          "type": "transactional", "tag": "receipt"}).encode()
    req = urllib.request.Request(cfg["SMS_URL"], data=payload, method="POST", headers={
        "api-key": cfg["API_KEY"], "Content-Type": "application/json", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as res:
        data = json.loads(res.read() or b"{}")
    return str(data.get("messageId") or data.get("reference") or "")


def send_pending(limit: int = 50) -> tuple[int, int]:
    """Send waiting messages. Returns (sent, failed). Does nothing until the Brevo API key is set."""
    if not settings.BREVO["API_KEY"]:
        return 0, 0
    sent = failed = 0
    # Scheduled runs can overlap: lock the batch and skip rows another run holds, so no receipt goes out twice.
    with transaction.atomic():
        batch = list(SmsMessage.objects.select_for_update(skip_locked=True)
                     .filter(status=SmsMessage.Status.QUEUED).order_by("created_at")[:limit])
        for msg in batch:
            msg.attempts += 1
            try:
                msg.provider_ref = _brevo_send(msg)[:80]
                msg.status, msg.sent_at, msg.last_error = SmsMessage.Status.SENT, timezone.now(), ""
                sent += 1
            except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
                msg.last_error = str(e)[:255]
                if msg.attempts >= MAX_ATTEMPTS:
                    msg.status = SmsMessage.Status.FAILED
                failed += 1
            msg.save(update_fields=["attempts", "provider_ref", "status", "sent_at", "last_error"])
    return sent, failed
