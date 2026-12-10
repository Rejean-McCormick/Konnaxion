"""Import a pinned official distribution; no external workspace or network."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management.base import BaseCommand, CommandError

from ...cache import get_projection
from ...language_projection import project_languages, select_languages
from ...storage import install_projection


class Command(BaseCommand):
    help = 'Prepare and import pinned ESCO 1.2.1; activation is explicit.'

    def add_arguments(self, parser):
        parser.add_argument('--source-root', required=True, type=Path)
        parser.add_argument('--work-dir', required=True, type=Path)
        parser.add_argument('--languages', help='Limit labels and descriptions to comma-separated ESCO codes.')
        parser.add_argument('--list-languages', action='store_true', help='List available source languages without database writes.')
        parser.add_argument('--preview', action='store_true', help='Report projected row counts without database writes.')
        parser.add_argument('--activate', action='store_true')
        parser.add_argument('--apply', action='store_true', help='Explicit permission to write to the configured database')

    def handle(self, *args, **options):
        read_only = options['list_languages'] or options['preview']
        if read_only and (options['apply'] or options['activate']):
            raise CommandError('Preview and language inventory cannot apply or activate a catalogue.')
        if not read_only and not options['apply']:
            raise CommandError('Use --apply only on the explicitly selected database; no database writes performed')
        root = options['work_dir']
        root.mkdir(parents=True, exist_ok=True)
        def progress(message):
            self.stderr.write(message)
            self.stderr.flush()
        stage, report = get_projection(options['source_root'], root, progress=progress)
        if options['list_languages']:
            result = {'available_languages': sorted(report['skill_preferred_coverage'])}
        else:
            try:
                with TemporaryDirectory(prefix='esco-languages-', dir=root) as temp:
                    if options['languages'] is not None:
                        languages = select_languages(report, options['languages'])
                        limited = Path(temp) / 'projection.sqlite'
                        report = project_languages(stage, report, limited, languages)
                        stage = limited
                    result = (
                        {'counts': report['counts'], 'language_scope': report.get('language_scope')}
                        if options['preview']
                        else install_projection(stage, report, activate=options['activate'], progress=progress)
                    )
            except ValueError as exc:
                raise CommandError(str(exc)) from exc
        self.stdout.write(json.dumps(result, ensure_ascii=True, indent=2, sort_keys=True))
