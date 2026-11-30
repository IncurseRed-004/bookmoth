from rest_framework.decorators import api_view
from rest_framework.response import Response


@api_view(["GET"])
def library_status(request):
    """Library app placeholder endpoint (favorites/history)."""
    return Response({"sync_enabled": False})
