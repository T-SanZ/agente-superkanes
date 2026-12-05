import json
import argparse
from contextlib import redirect_stdout
import io
from unittest.mock import patch
from pathlib import Path
import tempfile
import unittest

from extractor import accepted_license, load_records, collect
from fulltext import parse_xml, parse_html, reading_html
from import_html import import_folder


def xml(license_url='https://creativecommons.org/licenses/by/4.0/'):
    return (f'<article xmlns:xlink="http://www.w3.org/1999/xlink"><front><article-meta>'
            f'<article-id pub-id-type="pmcid">PMC123</article-id><permissions><license>'
            f'<ext-link xlink:href="{license_url}"/></license></permissions></article-meta></front>'
            '<body><sec id="case"><title>Case</title><p>' + 'Synthetic canine case. ' * 30 + '</p>'
            '<table-wrap><table><tr><td>Value</td><td>Unit</td></tr></table></table-wrap>'
            '<fig><caption>Figure evidence</caption><graphic xlink:href="image.jpg"/></fig></sec></body>'
            '<back><ref-list><ref>Reference retained</ref></ref-list></back></article>').encode()


def html():
    return ('<html><title>Canine report</title><nav>Outside menu</nav><article>'
            '<header>Article author</header><h1>Canine report</h1><h2>Case</h2><script>secret_script()</script><nav>Inside menu</nav><p>'
            + 'Synthetic canine case. ' * 40 + '</p><table><tr><td>12</td><td>mg</td></tr></table>'
            '<img src="figure.png"><figcaption>Figure caption</figcaption><footer id="references">Bibliographic reference</footer></article></html>').encode()


class FulltextTests(unittest.TestCase):
    def test_xml_preserves_evidence(self):
        result = parse_xml(xml(), 'PMC123', accepted_license)
        for value in ('Value', 'Unit', 'Figure evidence', 'Reference retained'):
            self.assertIn(value, result['text'])
        self.assertEqual(result['sections'][0]['id'], 'case')
        self.assertFalse(result['external_resources'][0]['downloaded'])
        self.assertEqual(len(result['tables']), 1)

    def test_xml_rejects_wrong_identity_license_and_error_page(self):
        for data, identifier in [(xml(), 'PMC999'), (xml('https://creativecommons.org/licenses/by-nc/4.0/'), 'PMC123'),
                                 (b'<html>Access denied</html>', 'PMC123'),
                                 (b'<!DOCTYPE a [<!ENTITY a "abc">]><article/>', 'PMC123')]:
            with self.assertRaises(ValueError): parse_xml(data, identifier, accepted_license)

    def test_html_extraction_and_escaped_reading_view(self):
        result = parse_html(html())
        self.assertIn('12', result['text'])
        self.assertIn('Figure caption', result['text'])
        self.assertIn('Article author', result['text'])
        self.assertIn('Bibliographic reference', result['references'][0])
        self.assertNotIn('secret_script', result['text'])
        self.assertNotIn('menu', result['text'])
        self.assertEqual(len(result['tables']), 1)
        self.assertNotIn('<script>', reading_html('title', '<script>bad()</script>'))

    def test_blocked_or_incomplete_html_rejected(self):
        for data in (b'<title>Access Denied</title><article>denied</article>', b'<article><h1>Abstract</h1>Short</article>'):
            with self.assertRaises(ValueError): parse_html(data)

    def test_xml_collection_and_rebuild(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = argparse.Namespace(output=root, species='all', keyword='', limit=1,
                                      max_pages=1, format='xml')
            article = {'pmcid': 'PMC123', 'title': 'Canine report', 'license': 'cc by'}
            with patch('extractor.candidates', return_value=iter([article])), \
                 patch('extractor.download_xml', return_value=(xml(), 'https://example.test/xml')), \
                 patch('extractor.time.sleep'), redirect_stdout(io.StringIO()):
                self.assertEqual(collect(args, None), 0)
            record = load_records(root)[0]
            self.assertEqual(record['original_format'], 'xml')
            self.assertIsNone(record['page_count'])
            self.assertIn('Reference retained', record['text'])
            self.assertTrue((root / 'index.html').is_file())
            with patch('extractor.candidates', side_effect=AssertionError('No network')), redirect_stdout(io.StringIO()):
                self.assertEqual(collect(args, None), 0)
            (root / record['html_file']).write_text('tampered')
            with self.assertRaises(ValueError): load_records(root)

    def test_local_import_and_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, output = root / 'input', root / 'output'
            source.mkdir()
            (source / 'article.html').write_bytes(html())
            (source / 'article.json').write_text(json.dumps({'id': 'PMC123', 'title': 'Canine report',
                'license': 'cc by', 'source_url': 'https://example.test/article'}))
            self.assertEqual(import_folder(source, output), 1)
            self.assertEqual(import_folder(source, output), 0)
            self.assertEqual(load_records(output)[0]['original_format'], 'html')
            self.assertEqual((output / 'originals/PMC123.html').read_bytes(), html())
