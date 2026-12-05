import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pymupdf
import extractor as ex


def pdf_bytes():
    with pymupdf.open() as document:
        document.new_page().insert_text((72, 72), 'Synthetic canine case report. No patient data.')
        document.new_page()
        return document.tobytes()


def article(identifier='PMC123', doi='10.123/test'):
    return {'pmcid': identifier, 'doi': doi, 'license': 'cc by',
            'title': 'Case report: canine fracture', 'pubTypeList': {'pubType': ['Case Reports']}}


class ExtractorTests(unittest.TestCase):
    def test_license_is_exact(self):
        for value in ['cc by', 'CC-BY 4.0', 'cc0', 'https://creativecommons.org/licenses/by/4.0/']:
            self.assertIsNotNone(ex.accepted_license(value))
        for value in ['', None, 'cc by-nc', 'cc by-nc-nd', 'cc by-sa', 'unknown', 'cc by 4.0 extra']:
            self.assertIsNone(ex.accepted_license(value))

    def test_pages_not_dropped(self):
        pages = ex.extract_pages(pdf_bytes())
        self.assertEqual([p['page'] for p in pages], [1, 2])
        self.assertFalse(pages[0]['needs_ocr'])
        self.assertTrue(pages[1]['needs_ocr'])

    def test_reject_non_pdf(self):
        class Response:
            url = 'https://example.test/a.pdf'
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def raise_for_status(self): pass
            def iter_content(self, size): return [b'<html>Access denied</html>']
        class Client:
            def get(self, *args, **kwargs): return Response()
        with self.assertRaises(ValueError):
            ex.download_pdf(Client(), ['https://example.test/a.pdf'])

    def test_cursor_pagination(self):
        cursors = []
        class Response:
            def __init__(self, data): self.data = data
            def raise_for_status(self): pass
            def json(self): return self.data
        class Client:
            def get(self, url, params, timeout):
                cursors.append(params['cursorMark'])
                return Response({'resultList': {'result': [article()]},
                                 'nextCursorMark': 'second'})
        with patch('extractor.time.sleep'):
            self.assertEqual(len(list(ex.candidates(Client(), 'q'))), 2)
        self.assertEqual(cursors, ['*', 'second'])

    def test_resume_deduplicate_and_rebuild_exports(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            args = argparse.Namespace(output=root, species='all', keyword='', limit=3, max_pages=2)
            articles = [article(), article('PMC124'), article('PMC125', '10.123/other')]
            with patch('extractor.candidates', return_value=iter(articles)), \
                 patch('extractor.download_pdf', return_value=(pdf_bytes(), 'https://example.test/pdf')), \
                 patch('extractor.time.sleep'), redirect_stdout(io.StringIO()):
                self.assertEqual(ex.collect(args, None), 2)
            records = ex.load_records(root)
            self.assertEqual(len(records), 1)  # DOI and identical bytes both deduplicated
            self.assertEqual(records[0]['extraction_status'], 'needs_ocr')
            (root / 'dataset.jsonl').unlink()
            args.limit = 1
            with patch('extractor.candidates', side_effect=AssertionError('No network needed')), redirect_stdout(io.StringIO()):
                self.assertEqual(ex.collect(args, None), 0)
            self.assertEqual(len((root / 'dataset.jsonl').read_text().splitlines()), 1)
            (root / records[0]['pdf_file']).write_bytes(b'changed')
            with self.assertRaises(ValueError): ex.load_records(root)

    def test_failed_download_does_not_count(self):
        with tempfile.TemporaryDirectory() as temporary:
            args = argparse.Namespace(output=Path(temporary), species='all', keyword='', limit=1, max_pages=1)
            with patch('extractor.candidates', return_value=iter([article()])), \
                 patch('extractor.download_pdf', side_effect=ValueError('blocked')), \
                 patch('extractor.time.sleep'), redirect_stdout(io.StringIO()):
                self.assertEqual(ex.collect(args, None), 2)
            self.assertEqual(json.loads((args.output / 'metadata.json').read_text()), [])

    def test_increasing_limit_preserves_original(self):
        with tempfile.TemporaryDirectory() as temporary:
            args = argparse.Namespace(output=Path(temporary), species='all', keyword='', limit=1, max_pages=1)
            original = pdf_bytes()
            with patch('extractor.candidates', return_value=iter([article()])), \
                 patch('extractor.download_pdf', return_value=(original, 'https://example.test/one')), \
                 patch('extractor.time.sleep'), redirect_stdout(io.StringIO()):
                self.assertEqual(ex.collect(args, None), 0)
            args.limit = 2
            with pymupdf.open() as doc:
                doc.new_page().insert_text((72, 72), 'Second synthetic report')
                second = doc.tobytes()
            with patch('extractor.candidates', return_value=iter([article(), article('PMC126', '10.123/new')])), \
                 patch('extractor.download_pdf', return_value=(second, 'https://example.test/two')) as download, \
                 patch('extractor.time.sleep'), redirect_stdout(io.StringIO()):
                self.assertEqual(ex.collect(args, None), 0)
                self.assertEqual(download.call_count, 1)
            self.assertEqual((args.output / 'pdfs/PMC123.pdf').read_bytes(), original)
            self.assertEqual(len(ex.load_records(args.output)), 2)

    def test_ineligible_candidates_never_downloaded(self):
        with tempfile.TemporaryDirectory() as temporary:
            args = argparse.Namespace(output=Path(temporary), species='cat', keyword='', limit=1, max_pages=1)
            restricted = dict(article(), license='cc by-nc', title='Feline case')
            with patch('extractor.candidates', return_value=iter([restricted, article()])), \
                 patch('extractor.download_pdf', side_effect=AssertionError('Must not download')), \
                 redirect_stdout(io.StringIO()):
                self.assertEqual(ex.collect(args, None), 2)

    def test_exclusive_lock(self):
        with tempfile.TemporaryDirectory() as temporary:
            with ex.dataset_lock(Path(temporary)):
                with self.assertRaises(RuntimeError):
                    with ex.dataset_lock(Path(temporary)): pass

    def test_literal_keyword(self):
        self.assertIn('"renal disease"', ex.build_query('cat', 'renal disease'))
        with self.assertRaises(ValueError): ex.build_query('dog', 'x" OR *')


if __name__ == '__main__':
    unittest.main()
