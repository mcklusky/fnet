from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_GET, require_POST

from .models import StaffPhoto
from .services import remove_photo, set_photo


@login_required
@require_GET
def staff_photo(request, pk: int):
    """Staff photos are for signed-in staff only, never public URLs."""
    photo = StaffPhoto.objects.filter(pk=pk).first()
    if not photo:
        raise Http404
    response = HttpResponse(bytes(photo.image), content_type="image/jpeg")
    response["Cache-Control"] = "private, max-age=31536000, immutable"  # URL carries ?v=<timestamp>
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
@require_POST
def profile_photo(request):
    """Each user can only change their own photo."""
    if request.POST.get("action") == "remove":
        remove_photo(request.user)
        messages.success(request, "Profile photo removed.")
    elif "photo" in request.FILES:
        try:
            set_photo(request.user, request.FILES["photo"])
            messages.success(request, "Profile photo updated.")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
    else:
        messages.error(request, "Choose a photo first.")
    return redirect("profile")
