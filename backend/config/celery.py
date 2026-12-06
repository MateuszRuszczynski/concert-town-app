import os

from celery import Celery
from celery.signals import before_task_publish, task_prerun

from .logging_utils import request_id_var

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("concert_town")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@before_task_publish.connect
def attach_request_id(headers=None, **kwargs):
    if headers is not None:
        headers["request_id"] = request_id_var.get()


@task_prerun.connect
def restore_request_id(task=None, **kwargs):
    request_id = getattr(task.request, "request_id", None)
    if request_id:
        request_id_var.set(request_id)
