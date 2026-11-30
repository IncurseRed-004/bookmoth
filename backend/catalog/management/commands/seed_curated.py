"""Management command to seed or update curated OpenStax, OCW, and comic entries."""

import json
from pathlib import Path

from django.core.management.base import BaseCommand

from catalog.models import CuratedResource


class Command(BaseCommand):
    help = "Seed curated legal textbooks, comics, and open educational resources."

    def handle(self, *args, **options):
        seed_path = Path(__file__).resolve().parents[2] / "data" / "curated_seed.json"
        records = json.loads(seed_path.read_text(encoding="utf-8"))

        created_count = 0
        updated_count = 0
        for row in records:
            slug_id = row["slug_id"]
            defaults = {k: v for k, v in row.items() if k != "slug_id"}
            _, created = CuratedResource.objects.update_or_create(
                slug_id=slug_id,
                defaults=defaults,
            )
            if created:
                created_count += 1
            else:
                updated_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded curated resources: {created_count} created, {updated_count} updated."
            )
        )
