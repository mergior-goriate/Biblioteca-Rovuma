from unittest.mock import patch

from defusedxml.ElementTree import fromstring
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import ScientificHarvest, ScientificRecord
from .scientific_harvest import search
from . import tests as catalogue_tests


def oai_page(records='', token=''):
    return fromstring(f"""
        <OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/"
            xmlns:dc="http://purl.org/dc/elements/1.1/"
            xmlns:oai_dc="http://www.openarchives.org/OAI/2.0/oai_dc/">
          <ListRecords>{records}<resumptionToken>{token}</resumptionToken></ListRecords>
        </OAI-PMH>
    """)


def scielo_record(identifier, title, url):
    return f"""
        <record>
          <header><identifier>{identifier}</identifier></header>
          <metadata><oai_dc:dc>
            <dc:title>{title}</dc:title>
            <dc:identifier>{url}</dc:identifier>
            <dc:creator>A. Matola</dc:creator>
            <dc:date>2025-05-12</dc:date>
            <dc:subject>Amostragem</dc:subject>
          </oai_dc:dc></metadata>
        </record>
    """


class ScientificSourceTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.client.force_login(catalogue_tests.CatalogueTest.create_student('scientific1'))

    @patch('catalog.research.get_json')
    def test_hal_opens_source_full_text_and_ignores_unsafe_links(self, fetch):
        fetch.return_value = {'response': {'docs': [
            {'title_s': ['Solos de Nampula'], 'uri_s': 'https://hal.science/hal-111',
             'fileMain_s': 'https://hal.science/hal-111/document', 'docType_s': 'THESE'},
            {'title_s': ['Ligação rejeitada'], 'uri_s': 'https://hal.science@other.test/hal-111',
             'fileMain_s': 'javascript:alert(1)'},
        ]}}
        response = self.client.get(reverse('research'), {'fonte': 'hal', 'q': 'solos'})
        self.assertContains(response, 'Solos de Nampula')
        self.assertContains(response, 'Ler texto integral')
        self.assertContains(response, 'https://hal.science/hal-111/document')
        self.assertNotContains(response, 'Ligação rejeitada')

    @patch('catalog.research.get_json')
    def test_medrxiv_handles_doi_and_published_version(self, fetch):
        invalid = self.client.get(reverse('research'), {'fonte': 'medrxiv', 'q': 'solos'})
        self.assertContains(invalid, 'Indique um DOI')
        fetch.assert_not_called()
        fetch.return_value = {'collection': [
            {'title': 'Versão antiga', 'doi': '10.1101/2023.04.01.1234'},
            {'title': 'Versão recente', 'doi': '10.1101/2023.04.01.1234', 'published': '10.1000/abc'},
        ]}
        response = self.client.get(reverse('research'), {'fonte': 'medrxiv', 'q': '10.1101/2023.04.01.1234'})
        self.assertContains(response, 'Versão recente')
        self.assertNotContains(response, 'Versão antiga')
        self.assertContains(response, 'https://doi.org/10.1000/abc')
        fetch.assert_called_once_with('https://api.biorxiv.org/details/medrxiv/10.1101/2023.04.01.1234/na')

    @patch('catalog.scientific_harvest.fetch_page')
    def test_harvest_resumes_updates_and_removes_deleted_records(self, fetch):
        url = 'https://preprints.scielo.org/index.php/scielo/preprint/view/'
        fetch.side_effect = [
            oai_page(scielo_record('oai:1', 'Texto inicial', url + '1') +
                     scielo_record('oai:2', 'Texto removido', url + '2'), 'page&amp;next'),
            oai_page(scielo_record('oai:1', 'Fertilidade e conservação do solo', url + '1') +
                     '<record><header status="deleted"><identifier>oai:2</identifier></header></record>'),
            fromstring('<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/">'
                       '<error code="noRecordsMatch"/></OAI-PMH>'),
        ]
        call_command('sync_scientific_sources', source='scielo_preprints', max_pages=1)
        partial = self.client.get(reverse('research'), {'fonte': 'scielo_preprints', 'q': 'amostragem'})
        self.assertContains(partial, 'Texto inicial')
        self.assertContains(partial, 'A primeira sincronização está em curso')
        call_command('sync_scientific_sources', source='scielo_preprints', max_pages=1)
        state = ScientificHarvest.objects.get(source='scielo_preprints')
        self.assertEqual(fetch.call_args_list[1].args[1], 'page&next')
        self.assertIsNotNone(state.completed_through)
        self.assertEqual(ScientificRecord.objects.filter(source='scielo_preprints').count(), 1)
        self.assertEqual(search('scielo_preprints', 'conservacao amostragem')[0]['url'], url + '1')
        response = self.client.get(reverse('research'), {'fonte': 'scielo_preprints', 'q': 'conservacao'})
        self.assertContains(response, 'Fertilidade e conservação do solo')
        call_command('sync_scientific_sources', source='scielo_preprints', max_pages=1)
        self.assertEqual(fetch.call_args.args[2], state.completed_through)
