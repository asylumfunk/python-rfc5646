"""
WSGI entry point for the project.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'rfc5646.django.settings')

application = get_wsgi_application()
