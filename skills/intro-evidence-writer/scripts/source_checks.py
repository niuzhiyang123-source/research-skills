"""Source anchors and numeric checks adapted from the project's evidence-writing tools."""
from collections import Counter
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re


QUALIFICATION = re.compile(r'\b(?:only|unless|under|assum\w*|limit\w*|not|cannot|within|may|might|sampled)\b|仅|条件|假设|局限|不能|尚未|采样|范围内', re.I)
NUMBER = re.compile(r'(?<![A-Za-z0-9.])[+-]?(?:\d+\.\d+|\d+|\.\d+)(?:[eE][+-]?\d+)?(?![A-Za-z0-9]|\.\d)')


def numbers(text):
    text = re.sub(r'\[[^\]\n]*@[^\]\n]*\]', '', text)
    text = text.translate(str.maketrans('０１２３４５６７８９−', '0123456789-'))
    text = re.sub(r'(?<![\d.,])\d{1,3}(?:,\d{3})+(?![\d,])', lambda m: m.group().replace(',', ''), text)
    return Counter(str(Decimal(value).normalize()) for value in NUMBER.findall(text))


def pointer(data, path):
    if path and not path.startswith('/'):
        raise ValueError('JSON pointer must start with /')
    for part in path[1:].split('/') if path else []:
        if re.search(r'~(?![01])', part):
            raise ValueError('Malformed JSON pointer')
        key = part.replace('~1', '/').replace('~0', '~')
        data = data[int(key)] if isinstance(data, list) and key.isdecimal() else data[key]
    return data


def load_source(root, source):
    path = (root / source['file']).resolve()
    if Path(source['file']).is_absolute() or not path.is_relative_to(root):
        raise ValueError('Source path leaves --root')
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if source.get('sha256') and source['sha256'].lower() != digest:
        raise ValueError('Source hash differs from its declared snapshot')
    return path, raw, digest


def verify(root, sources, anchors, cache):
    checked, errors = [], []
    for anchor in anchors:
        try:
            source = sources[anchor['source_id']]
            if source['id'] not in cache:
                cache[source['id']] = load_source(root, source)
            path, raw, digest = cache[source['id']]
            if not anchor.get('location') or not isinstance(anchor.get('quote'), str) or not anchor['quote'].strip():
                raise ValueError('Require a concrete location and original excerpt')
            if path.suffix.lower() == '.pdf':
                import pymupdf
                page = anchor['page']
                if type(page) is not int or page < 1:
                    raise ValueError('PDF page numbers start at one')
                with pymupdf.open(path) as doc:
                    if doc.needs_pass or page > len(doc):
                        raise ValueError('PDF page is inaccessible')
                    selected = doc[page-1].get_text(sort=True)
            elif 'pointer' in anchor:
                selected = pointer(json.loads(raw.decode('utf-8-sig')), anchor['pointer'])
                if isinstance(selected, dict):
                    if not anchor.get('paragraph_id') or anchor['paragraph_id'] not in (selected.get('id'), selected.get('paragraph_id'), selected.get('xml:id')):
                        raise ValueError('Original paragraph identity does not match')
                    if selected.get('source_id', source['id']) != source['id']:
                        raise ValueError('Indexed paragraph belongs to a different paper')
                    selected = selected[anchor.get('text_field', 'text')]
            else:
                lines = raw.decode('utf-8-sig').splitlines()
                lo, hi = anchor['lines']
                if type(lo) is not int or type(hi) is not int or not 1 <= lo <= hi <= len(lines):
                    raise ValueError('Text line range is out of bounds')
                selected = '\n'.join(lines[lo-1:hi])
            if not isinstance(selected, str) or ' '.join(anchor['quote'].split()) not in ' '.join(selected.split()):
                raise ValueError('Excerpt does not occur at its declared location')
            checked.append({**anchor, 'source_sha256': digest})
        except (ImportError, KeyError, IndexError, TypeError, ValueError, OSError, RuntimeError) as error:
            errors.append({'anchor': anchor, 'error': str(error)})
    return checked, errors
