"""Extracción documental sin ejecución de HTML ni resolución de entidades XML."""
from html import escape
import re
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup

MAX_BYTES = 20 * 1024 * 1024
XLINK = '{http://www.w3.org/1999/xlink}href'
BLOCKS = {'article', 'front', 'body', 'back', 'sec', 'title', 'article-title', 'p',
          'abstract', 'ref', 'ref-list', 'table', 'tr', 'caption', 'fig', 'list-item',
          'ack', 'fn', 'author-notes', 'app', 'statement'}


def xml_text(node):
    parts = []
    def walk(element):
        if element.text:
            parts.append(element.text)
        for child in element:
            walk(child)
            if child.tail:
                parts.append(child.tail)
        if element.tag in {'td', 'th'}:
            parts.append('\t')
        elif element.tag in BLOCKS:
            parts.append('\n')
    walk(node)
    return '\n'.join(line.rstrip() for line in ''.join(parts).splitlines()).strip()


def parse_xml(data, expected_id, accepted_license):
    if len(data) > MAX_BYTES or b'<!ENTITY' in data.upper():
        raise ValueError('XML demasiado grande o con entidades no admitidas')
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValueError('Respuesta XML inválida') from exc
    if root.tag != 'article' or root.find('body') is None or len(xml_text(root.find('body'))) < 300:
        raise ValueError('No es un artículo XML con cuerpo completo')
    identifiers = [n.text for n in root.findall('./front/article-meta/article-id')
                   if n.get('pub-id-type') in {'pmcid', 'pmc'}]
    if expected_id not in identifiers and expected_id.removeprefix('PMC') not in identifiers:
        raise ValueError('PMCID del XML no coincide con la búsqueda')
    licenses = []
    for license_node in root.findall('./front/article-meta/permissions/license'):
        for node in license_node.iter():
            href = node.get(XLINK) or node.get('href')
            if href:
                licenses.append(href)
    valid = [value for value in licenses if accepted_license(value)]
    if not valid or any('creativecommons.org/' in value and not accepted_license(value) for value in licenses):
        raise ValueError('Licencia del XML ausente, ambigua o no permitida')
    sections = []
    for i, node in enumerate(root.findall('.//sec'), 1):
        title_node = node.find('title')
        sections.append({'id': node.get('id') or f'section-{i}',
                         'title': xml_text(title_node) if title_node is not None else '',
                         'text': xml_text(node)})
    resources = []
    for node in root.iter():
        if node.tag in {'graphic', 'inline-graphic', 'media', 'supplementary-material'}:
            resources.append({'type': node.tag, 'href': node.get(XLINK) or node.get('href'),
                              'downloaded': False})
    text = xml_text(root)
    return {'text': text, 'sections': sections,
            'tables': [ET.tostring(n, encoding='unicode') for n in root.findall('.//table-wrap')],
            'references': [xml_text(n) for n in root.findall('.//ref')],
            'figure_captions': [xml_text(n) for n in root.findall('.//fig/caption')],
            'external_resources': resources, 'document_license_urls': valid,
            'extraction_warnings': ['Revisar tablas, fórmulas y orden de lectura.',
                                    'Imágenes y suplementos no descargados; consultar el original.']}


def parse_html(data):
    if len(data) > MAX_BYTES:
        raise ValueError('HTML excede 20 MiB')
    soup = BeautifulSoup(data, 'html.parser')
    title = soup.title.get_text(' ', strip=True) if soup.title else ''
    if re.search(r'access denied|forbidden|captcha|just a moment', title, re.I):
        raise ValueError('HTML de bloqueo, no un artículo')
    article = soup.select_one('article, #article, .jig-ncbiinpagenav, .article-body, #article-body')
    if article is None:
        raise ValueError('No se identifica un contenedor de artículo; requiere revisión del HTML')
    resources = [{'type': 'image', 'href': n.get('src'), 'downloaded': False} for n in article.find_all('img')]
    for node in article.select('script, style, nav, form, button, iframe'):
        node.decompose()
    text = article.get_text('\n', strip=True)
    headings = article.find_all(re.compile('^h[1-6]$'))
    if len(text) < 500 or len(headings) < 2:
        raise ValueError('HTML insuficiente: puede ser solo resumen o página incompleta')
    return {'text': text, 'sections': [{'id': n.get('id') or f'section-{i}',
             'title': n.get_text(' ', strip=True)} for i, n in enumerate(headings, 1)],
            'tables': [str(n) for n in article.find_all('table')],
            'references': [n.get_text(' ', strip=True) for n in article.select('.ref-list, #references, .references, [role=doc-bibliography]')], 'figure_captions': [n.get_text(' ', strip=True) for n in article.find_all('figcaption')],
            'external_resources': resources, 'document_license_urls': [],
            'extraction_warnings': ['HTML local: verificar cobertura, licencia y recursos externos.',
                                    'No se ejecutó JavaScript ni se descargaron imágenes.']}


def reading_html(title, text):
    # Solo texto escapado: nunca servir scripts o HTML externo como vista generada.
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><title>' + escape(title or '') +
            '</title><body><p>Versión de lectura generada por SUPERKANES. Consultar el original archivado.</p>' +
            '<h1>' + escape(title or '') + '</h1><pre style="white-space:pre-wrap">' + escape(text) + '</pre></body></html>')


def download_xml(client, pmcid):
    url = f'https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML'
    with client.get(url, stream=True, timeout=(10, 60)) as response:
        response.raise_for_status()
        chunks, size = [], 0
        for chunk in response.iter_content(65536):
            size += len(chunk)
            if size > MAX_BYTES:
                raise ValueError('XML excede 20 MiB')
            chunks.append(chunk)
        return b''.join(chunks), response.url
