"""Import a pinned official distribution; no external workspace or network."""
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from ...cache import get_projection
from ...storage import install_projection


class Command(BaseCommand):
    help = 'Prepare and import pinned ESCO 1.2.1; activation is explicit.'

    def add_arguments(self, parser):
        parser.add_argument('--source-root', required=True, type=Path)
        parser.add_argument('--work-dir', required=True, type=Path)
        parser.add_argument('--activate', action='store_true')
        parser.add_argument('--apply', action='store_true', help='Explicit permission to write to the configured database')

    def handle(self, *args, **options):
        if not options['apply']:
            raise CommandError('Use --apply only on the explicitly selected database; no database writes performed')
        root = options['work_dir']
        root.mkdir(parents=True, exist_ok=True)
        def progress(message):
            self.stderr.write(message)
            self.stderr.flush()
        stage, report = get_projection(options['source_root'], root, progress=progress)
        result = install_projection(stage, report, activate=options['activate'], progress=progress)
        self.stdout.write(json.dumps(result, ensure_ascii=True, indent=2, sort_keys=True))
