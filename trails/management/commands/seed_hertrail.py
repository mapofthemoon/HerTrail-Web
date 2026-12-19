import json
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand
from trails.models import Trail

class Command(BaseCommand):
    help = "Load the original sample trail catalog without creating demo accounts."

    def handle(self, *args, **options):
        entries = json.loads((Path(settings.BASE_DIR) / "trails_data.json").read_text())
        created = 0
        for entry in entries:
            fields = entry["fields"].copy()
            if fields["latitude"] is None or fields["longitude"] is None:
                continue
            name = fields.pop("name")
            _, was_created = Trail.objects.get_or_create(name=name, defaults=fields)
            created += int(was_created)
        self.stdout.write(self.style.SUCCESS(f"Added {created} example trails. Register your own account in the app."))
