from rest_framework.decorators import api_view
from rest_framework.response import Response


@api_view(["GET"])
def accounts_status(request):
    """Accounts app placeholder endpoint."""
    return Response({"accounts_enabled": False})
