from django.core.management.base import BaseCommand

from modules.analytics.forecasting import train_and_store


class Command(BaseCommand):
    help = "Train the synthetic demand forecasting baseline and store a labelled snapshot."

    def add_arguments(self, parser):
        parser.add_argument("--region", default="Chennai")
        parser.add_argument("--component", default="rbc")
        parser.add_argument("--horizon", type=int, default=14)

    def handle(self, *args, **options):
        snapshot = train_and_store(
            region=options["region"], component=options["component"], horizon_days=options["horizon"]
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Stored synthetic forecast {snapshot.id} for {snapshot.region}/{snapshot.component} "
                f"MAE={snapshot.metrics['mae']} RMSE={snapshot.metrics['rmse']}"
            )
        )
