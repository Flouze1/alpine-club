import os
import socket
from django.http import JsonResponse


def version_view(request):
    return JsonResponse(
        {
            "service": "alpine-club",
            "status": "broken",
            "version": os.getenv("APP_VERSION", "1.1.0"),
            "instance": socket.gethostname(),
        }
    )
