import logging
from io import StringIO

from celery import shared_task
from django.conf import settings
from django.core.management import call_command

logger = logging.getLogger(__name__)


@shared_task
def refresh_demo_data():
    if not settings.DEMO_PASSWORD:
        return False
    call_command("seed_data", stdout=StringIO())
    logger.info("demo data refreshed")
    return True
