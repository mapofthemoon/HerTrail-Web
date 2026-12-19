from django.core.management.base import BaseCommand, CommandError
from trails.notifications import check_due_plans

class Command(BaseCommand):
    help = "Send due safe-return reminders and overdue alerts."

    def handle(self, *args, **options):
        result = check_due_plans()
        self.stdout.write(str(result))
        if result["failed"]:
            raise CommandError("Some notification deliveries failed; they will be retried.")
