from xml.etree.ElementTree import ParseError

from defusedxml.common import DefusedXmlException
from django.core.management.base import BaseCommand, CommandError

from catalog.scientific_harvest import FEEDS, harvest_page


class Command(BaseCommand):
    help = 'Actualiza os índices públicos do SciELO Preprints, OAPEN e DOAB.'

    def add_arguments(self, parser):
        parser.add_argument('--source', choices=FEEDS)
        parser.add_argument('--max-pages', type=int, default=25)

    def handle(self, *args, **options):
        if options['max_pages'] < 1:
            raise CommandError('--max-pages deve ser positivo.')
        sources = [options['source']] if options['source'] else FEEDS
        failed = []
        for source in sources:
            total = 0
            try:
                for _ in range(options['max_pages']):
                    count, pending = harvest_page(source)
                    total += count
                    if not pending:
                        break
            except (OSError, ValueError, AttributeError, ParseError, DefusedXmlException) as exc:
                self.stderr.write(f'{source}: {exc}')
                failed.append(source)
                continue
            self.stdout.write(f'{source}: {total} registos processados. ' +
                              ('Posição guardada para retomar.' if pending else 'Índice actualizado.'))
        if failed:
            raise CommandError('Fontes por actualizar: ' + ', '.join(failed))
