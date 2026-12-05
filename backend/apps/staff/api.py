from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from django.middleware.csrf import get_token

from .models import Team, User


class IsManagement(BasePermission):
    message = "Staff directory is available to managers only."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_management)


@api_view(["GET"])
@permission_classes([IsAuthenticated, IsManagement])
def staff_directory(request):
    users = User.objects.select_related("team").order_by("first_name", "last_name", "username")
    query = request.query_params.get("q", "").strip()
    role = request.query_params.get("role", "").strip()
    team_id = request.query_params.get("team", "").strip()
    active = request.query_params.get("active", "true")
    if query:
        from django.db.models import Q
        users = users.filter(
            Q(first_name__icontains=query) | Q(last_name__icontains=query)
            | Q(username__icontains=query) | Q(phone__icontains=query)
        )
    if role in User.Role.values:
        users = users.filter(role=role)
    if team_id.isdigit():
        users = users.filter(team_id=int(team_id))
    if active in ("true", "false"):
        users = users.filter(is_active=active == "true")
    return Response({
        "results": [{
            "id": user.pk,
            "name": user.display_name,
            "username": user.username,
            "title": user.title,
            "role": user.role,
            "role_label": user.get_role_display(),
            "rank": user.get_rank_display(),
            "phone": user.phone,
            "team": user.team.name if user.team else None,
            "team_id": user.team_id,
            "is_active": user.is_active,
        } for user in users[:500]],
        "roles": [{"id": value, "label": label} for value, label in User.Role.choices],
        "teams": [{"id": team.pk, "name": team.name} for team in Team.objects.order_by("name")],
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def current_user(request):
    """Return a minimal profile for the signed-in FNET staff member."""
    user = request.user
    team = user.team
    csrf_token = get_token(request._request)
    return Response(
        {
            "id": user.pk,
            "csrf_token": csrf_token,
            "display_name": user.display_name,
            "role": user.role,
            "role_label": user.get_role_display(),
            "rank": user.rank,
            "rank_label": user.get_rank_display(),
            "team": {"name": team.name, "areas": team.areas} if team else None,
            "capabilities": {
                "is_management": user.is_management,
                "is_cashier": user.is_cashier,
                "is_officer": user.is_officer,
            },
        }
    )
