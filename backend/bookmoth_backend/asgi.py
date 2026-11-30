"""ASGI config for bookmoth_backend project."""

import os
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bookmoth_backend.settings")
application = get_asgi_application()
