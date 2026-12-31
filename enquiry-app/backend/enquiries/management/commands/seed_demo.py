from django.core.management.base import BaseCommand

from enquiries.models import Enquiry
from enquiries.seed import seed_enquiries, seed_users


class Command(BaseCommand):
    help = "Create the demo accounts (one per salesperson + a sales head) and demo enquiries."

    def add_arguments(self, parser):
        parser.add_argument("--if-empty", action="store_true", help="Only seed enquiries when there are none")
        parser.add_argument("--reset-passwords", action="store_true", help="Set every demo account to DEMO_PASSWORD again")

    def handle(self, *args, **opts):
        created, generated = seed_users(reset_passwords=opts["reset_passwords"])
        self.stdout.write(f"Demo accounts: {created} created.")
        if generated:
            self.stdout.write(self.style.WARNING(
                "DEMO_PASSWORD was not set, so a random password was generated for the demo accounts: "
                f"{generated}  (set DEMO_PASSWORD to choose your own and re-run with --reset-passwords)"))
        if opts["if_empty"] and Enquiry.objects.exists():
            self.stdout.write("Enquiries already present: left untouched.")
            return
        n = seed_enquiries(reset=True)
        self.stdout.write(self.style.SUCCESS(f"Seeded {n} demo enquiries."))
