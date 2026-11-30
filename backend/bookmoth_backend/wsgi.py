"""WSGI config for bookmoth_backend project."""

import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bookmoth_backend.settings")
application = get_wsgi_application()
