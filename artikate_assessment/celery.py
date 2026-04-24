import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'artikate_assessment.settings')

app = Celery('artikate_assessment')

app.config_from_object('django.conf:settings', namespace='CELERY')

app.autodiscover_tasks()
