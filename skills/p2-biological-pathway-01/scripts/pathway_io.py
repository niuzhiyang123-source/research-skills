"""Source anchors, explicit contracts and source-preserving SVG exports.

Adapted method: local literature-evidence-graph / nanopub-evidence; no dependency
on those skills at execution time. Evidence existence is not biological truth.
"""
from pathlib import Path
import copy
import csv
import hashlib
import json
import math
import re
import xml.etree.ElementTree as ET


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def local_path(root, value):
    root = Path(root).resolve()
    path = (root / str(value)).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError('Missing source or source outside input root: ' + str(value))
    return path


def evidence(locator, root):
    from schematic_core import read_text
    path = local_path(root, locator['path'])
    if locator.get('sha256') and digest(path) != locator['sha256']:
        raise ValueError('Source hash differs')
    quote = locator.get('quote', '').strip()
    if not quote:
        raise ValueError('Require a nonempty verbatim quote')
    if path.suffix.lower() == '.pdf':
        from pypdf import PdfReader
        page = locator.get('page')
        pages = PdfReader(path).pages
        if type(page) is not int or not 1 <= page <= len(pages):
            raise ValueError('Require actual PDF page (1-based)')
        selected = pages[page - 1].extract_text() or ''
        anchor = {'page': page}
    elif locator.get('pointer') is not None:
        value = json.loads(path.read_text(encoding='utf-8-sig'))
        for key in locator['pointer'].strip('/').split('/'):
            key = key.replace('~1', '/').replace('~0', '~')
            value = value[int(key)] if isinstance(value, list) else value[key]
        selected = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        anchor = {'pointer': locator['pointer']}
    else:
        text = read_text(str(path))
        lines = text.splitlines()
        span = locator.get('lines')
        if span:
            lo, hi = span
            if type(lo) is not int or type(hi) is not int or not 1 <= lo <= hi <= len(lines):
                raise ValueError('Invalid source line range')
            selected = '\n'.join(lines[lo - 1:hi])
            anchor = {'lines': [lo, hi]}
        else:
            # Resolve an exact quote to a real line range; never invent a page.
            start = text.find(quote)
            if start < 0:
                raise ValueError('Quote absent from source')
            anchor = {'lines': [text[:start].count('\n') + 1,
                                text[:start + len(quote)].count('\n') + 1]}
            selected = text
    if quote not in selected:
        raise ValueError('Quote absent from the declared source location')
    for surface in locator.get('surfaces', []):
        if surface not in quote:
            raise ValueError('Declared entity surface absent from quote: ' + surface)
    return {**locator, **anchor, 'sha256': digest(path), 'verified': True}


def check_sources(plan, root):
    checks, errors = [], []
    items = [(e['id'], e.get('source', {})) for e in plan.get('entities', [])]
    items += [('edge:' + str(i), r.get('evidence', {})) for i, r in enumerate(plan.get('relations', []))]
    items += [('group:' + str(i), g.get('source', {})) for i, g in enumerate(plan.get('groups', []))]
    for key, locator in items:
        try:
            checks.append({'id': key, **evidence(locator, root)})
        except (ValueError, KeyError, TypeError, OSError, IndexError) as exc:
            errors.append({'id': key, 'error': str(exc)})
    return {'name': 'source_traceability', 'status': 'fail' if errors else 'pass',
            'verified': checks, 'issues': errors,
            'scope': 'Verbatim anchor/hash only; agent must review meaning, direction and conditions.'}


def apply_data(plan, root):
    plan = copy.deepcopy(plan)
    entities = {e['id']: e for e in plan.get('entities', [])}
    records = []
    for mapping in plan.get('data_mappings', []):
        channel = mapping['visual_channel']
        if channel not in {'color', 'text', 'width', 'size'}:
            raise ValueError('Unsupported visual channel')
        path = local_path(root, mapping['source']['path'])
        if path.suffix.lower() not in {'.csv', '.tsv'}:
            raise ValueError('Data adapter supports CSV/TSV; adapt other real tables explicitly')
        with path.open(encoding='utf-8-sig', newline='') as handle:
            rows = list(csv.DictReader(handle, delimiter='\t' if path.suffix.lower() == '.tsv' else ','))
        # Row 1 is the first data record, header excluded.
        row_index = mapping['row']
        if type(row_index) is not int or not 1 <= row_index <= len(rows):
            raise ValueError('Invalid data row (1-based, header excluded)')
        row = rows[row_index - 1]
        if mapping.get('row_key') and any(row[k] != str(v) for k, v in mapping['row_key'].items()):
            raise ValueError('Data row identity mismatch')
        raw = row[mapping['field']]
        value = float(raw)
        if not math.isfinite(value):
            raise ValueError('Nonfinite data value')
        if 'value' in mapping and not math.isclose(float(mapping['value']), value, rel_tol=1e-10, abs_tol=1e-12):
            raise ValueError('Declared number differs from source table')
        target = entities[mapping['node']] if channel != 'width' else plan['relations'][mapping['edge_index']]
        display = format(value, '.4g') + (' ' + mapping['unit'] if mapping.get('unit') else '')
        if channel == 'text':
            target['detail'] = (target.get('detail', '') + '\n' + display).strip()
            visual = display
        else:
            lo, hi = map(float, mapping['domain'])
            if not lo < hi or not lo <= value <= hi:
                raise ValueError('Data value outside declared shared domain')
            t = (value - lo) / (hi - lo)
            if channel == 'color':
                from matplotlib.colors import to_hex
                from matplotlib import colormaps
                visual = to_hex(colormaps[mapping.get('cmap', 'viridis')](t))
                target['fill'] = visual
            else:
                a, b = map(float, mapping.get('range', [0.7, 2.2] if channel == 'width' else [0.85, 1.2]))
                if not 0 < a <= b:
                    raise ValueError('Visual range must be positive and ordered')
                visual = a + (b - a) * t
                target['line_width' if channel == 'width' else 'size_scale'] = visual
        records.append({**mapping, 'value': value, 'source_value': raw, 'visual_value': visual,
                        'source_sha256': digest(path), 'renderer_implemented': True})
    plan['_rendered_data'] = records
    return plan


def field_specs(contract):
    if not contract:
        return {}
    if isinstance(contract, list):
        return {(x if isinstance(x, str) else x.get('name', x.get('key', x.get('field', '')))):
                ({} if isinstance(x, str) else x) for x in contract}
    if contract.get('type') == 'object' and isinstance(contract.get('properties'), dict):
        return contract['properties']
    return contract


def build_result(case_id, contract, ctx, explicit=None):
    result = {'case_id': case_id, **ctx}
    result.update({k:v for k,v in (explicit or {}).items() if k not in {'case_id','status','case_status','sources','uncertainty','verification','contract_validation'}})
    result['case_id'] = case_id
    unresolved = []
    for name, spec in field_specs(contract).items():
        if isinstance(spec, str) and spec in {'string','integer','number','array','list','object','boolean'}:
            spec = {'type': 'array' if spec == 'list' else spec}
        if name not in result or result[name] is None or isinstance(result[name], str) and not result[name].strip():
            result.setdefault(name, None)
            unresolved.append(name)
            continue
        if isinstance(spec, dict) and spec.get('type'):
            try:
                import jsonschema
                jsonschema.validate(result[name], spec)
            except ImportError:
                types = {'string': str, 'integer': int, 'number': (int, float), 'array': list, 'object': dict, 'boolean': bool}
                expected = types.get(spec['type']) if isinstance(spec['type'], str) else None
                if expected and (not isinstance(result[name], expected) or spec['type'] in {'integer', 'number'} and isinstance(result[name], bool)):
                    unresolved.append(name)
                if 'enum' in spec and result[name] not in spec['enum']:
                    unresolved.append(name)
            except Exception:
                unresolved.append(name)
    if unresolved:
        result['status'] = 'partial' if result.get('status') != 'failed' else 'failed'
    result['case_status'] = 'complete' if result.get('status') == 'success' and not unresolved else 'incomplete'
    result['contract_validation'] = {'status': 'fail' if unresolved else 'pass', 'unresolved': unresolved}
    result['missing_information'] = [{'field': key, 'reason': 'Missing value or contract/type mismatch; explicit source-bound adapter required'} for key in unresolved]
    return result


def edit_svg(source, destination, changes, patches=None):
    """Exact text edits only. Keep geometry/IDs and original bytes untouched."""
    if Path(source).resolve() == Path(destination).resolve():
        raise ValueError('Output must differ from original')
    ET.register_namespace('', 'http://www.w3.org/2000/svg')
    tree = ET.parse(source)
    changed = []
    for old, new in changes.items():
        matches = [e for e in tree.iter() if e.tag.split('}')[-1] in {'text', 'tspan'} and e.text == old]
        if len(matches) != 1:
            raise ValueError('Text edit is absent or ambiguous; use an explicit SVG element ID: ' + old)
        matches[0].text = new
        changed.append({'old': old, 'new': new})
    for patch in patches or []:
        # ID-targeted edits preserve every untargeted element/attribute. Agent must
        # trace scientific changes to material, inspect SVG markers and preview.
        matches = [e for e in tree.iter() if e.get('id') == patch['id']]
        if len(matches) != 1:
            raise ValueError('SVG patch ID absent or ambiguous: ' + patch['id'])
        element = matches[0]
        if not patch.get('reason') or not patch.get('evidence'):
            raise ValueError('SVG structural/style patches need reason and evidence')
        if patch['action'] == 'set':
            for key, value in patch.get('attributes', {}).items():
                if key == 'id' or key.startswith('on') or key in {'href', 'xlink:href'}:
                    raise ValueError('ID/external-reference/executable attribute changes not supported')
                element.set(key, str(value))
            if 'text' in patch:
                if list(element):
                    raise ValueError('Patch a leaf text/tspan ID to retain existing child labels')
                element.text = patch['text']
        elif patch['action'] == 'remove':
            parents = [e for e in tree.iter() if element in list(e)]
            if len(parents) != 1:
                raise ValueError('Cannot remove root')
            parents[0].remove(element)
        else:
            raise ValueError('Patch action must be set or remove; add real SVG elements with source-bound agent adapter')
        changed.append(patch)
    tree.write(destination, encoding='utf-8', xml_declaration=True)
    # Every original non-text attribute/element is retained by the XML tree.
    return {'changes': changed, 'original_sha256': digest(source), 'edited_sha256': digest(destination)}


def export_edited_svg(svg, dpi=300):
    """Use real vector converter when present; never redraw the original diagram."""
    import shutil
    import subprocess
    svg = Path(svg)
    pdf, png = svg.with_suffix('.pdf'), svg.with_suffix('.png')
    inkscape = shutil.which('inkscape')
    if inkscape:
        for target in (pdf, png):
            subprocess.run([inkscape, str(svg), '--export-filename=' + str(target), '--export-dpi=' + str(dpi)], check=True, capture_output=True)
    else:
        try:
            # Standard system library discovery; never require the author's path.
            import os
            candidates=[os.environ.get('CAIRO_DLL_DIRECTORY','')]
            if os.name=='nt':
                candidates.append(str(Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Tesseract-OCR'))
                for directory in candidates:
                    if directory and Path(directory).is_dir():
                        os.environ['PATH']=directory+os.pathsep+os.environ.get('PATH','')
                        if hasattr(os,'add_dll_directory'):
                            os.add_dll_directory(directory)
            import cairosvg
            cairosvg.svg2pdf(url=str(svg), write_to=str(pdf))
            cairosvg.svg2png(url=str(svg), write_to=str(png), scale=dpi / 96)
        except ImportError:
            if 'stroke-dasharray' in svg.read_text(encoding='utf-8'):
                raise RuntimeError('Require Inkscape/CairoSVG to preserve dashed biological edges; MuPDF fallback is unsuitable')
            import fitz
            with fitz.open(str(svg)) as document:
                pdf.write_bytes(document.convert_to_pdf())
                page = document[0]
                page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72)).save(str(png))
    return {'svg': str(svg), 'pdf': str(pdf), 'png': str(png)}


def check_edit_exports(files):
    """Catch text loss and dashed-edge loss across actual SVG/PDF exports."""
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    from PIL import Image
    source=Path(files['svg']).read_text(encoding='utf-8')
    tree=ET.fromstring(source)
    labels=[e.text.strip() for e in tree.iter() if e.tag.split('}')[-1] in {'text','tspan'} and e.text and e.text.strip()]
    normalize=lambda s:re.sub(r'\s+','',s)
    with fitz.open(files['pdf']) as doc:
        text=' '.join(page.get_text() for page in doc)
        missing=[s for s in labels if normalize(s) not in normalize(text)]
        dashed=any(d.get('dashes') not in {None,'[] 0',''} for page in doc for d in page.get_drawings())
    with Image.open(files['png']) as im:
        nonempty=im.width>0 and im.height>0
    issues=[]
    if missing: issues.append('SVG text missing from PDF: '+str(missing))
    if 'stroke-dasharray' in source and not dashed: issues.append('Dashed SVG relationships lost during conversion')
    if not nonempty: issues.append('Empty PNG preview')
    return {'name':'source_preserving_edit_exports','status':'fail' if issues else 'pass','issues':issues,'missing_labels':missing}
