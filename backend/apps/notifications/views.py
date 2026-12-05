import hmac

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .services import send_pending


@csrf_exempt
@require_http_methods(["GET", "POST"])
def scheduled_send_sms(request):
    """Vercel Schedule target: one send pass. Replaces the `send_sms --loop` worker on serverless hosting."""
    expected = f"Bearer {settings.CRON_SECRET}"
    if not settings.CRON_SECRET or not hmac.compare_digest(request.headers.get("Authorization", ""), expected):
        return HttpResponse(status=401)
    sent, failed = send_pending()
    return JsonResponse({"sent": sent, "failed": failed})
