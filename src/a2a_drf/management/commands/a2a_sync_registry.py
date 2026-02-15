"""Sync local A2A route mappings into the registry."""

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError
from django.utils.module_loading import import_string

from a2a_drf.registry.autoregister import sync_local_agents


class Command(BaseCommand):
    help = "Register local a2a-drf routes into the registry"

    def add_arguments(self, parser):
        parser.add_argument(
            "--mapping",
            required=True,
            help="Dotted path to dict[str, ViewSet], e.g. project.urls.A2A_MAPPING",
        )
        parser.add_argument("--base-url", dest="base_url", default=None)
        parser.add_argument("--visibility", dest="visibility", default=None)
        parser.add_argument("--no-overwrite", action="store_true", dest="no_overwrite")
        parser.add_argument("--dry-run", action="store_true", dest="dry_run")

    def handle(self, *args, **options):
        mapping_path = options["mapping"]
        try:
            mapping = import_string(mapping_path)
        except Exception as exc:
            raise CommandError(f"Failed to import mapping `{mapping_path}`: {exc}") from exc

        if not isinstance(mapping, dict):
            raise CommandError("`--mapping` must resolve to dict[str, ViewSetClass]")

        report = sync_local_agents(
            mapping,
            base_url=options.get("base_url"),
            visibility=options.get("visibility"),
            overwrite=not options.get("no_overwrite", False),
            dry_run=options.get("dry_run", False),
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"created_or_updated={report.created_or_updated} skipped={report.skipped} errors={len(report.errors or [])}"
            )
        )

        for error in report.errors or []:
            self.stdout.write(self.style.WARNING(error))
