from django.core.management.base import BaseCommand
from app.models import works
class Command(BaseCommand):
    help = "Background worker"

    def handle(self, *args, **options):
        self.stdout.write("Worker started")
        while True:
            job=works.objects.order_by("pk").first()
            name=job.filename
            feature=job.features
            target=job.target
            modeltype=job.modeltype
            tasktype=job.modeltype
            status=job.modeltype
