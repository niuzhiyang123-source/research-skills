"""Audit route-based literature synthesis, bounded gaps and source-grounded contributions."""
import argparse
from collections import Counter
import difflib
import json
from pathlib import Path
import re

from source_checks import load_source, numbers, QUALIFICATION, verify


KINDS = {'background','prior_work','synthesis','gap','contribution','transition'}
ROLES = {'literature','context','own_method','own_result','own_plan','search_log'}
NOVELTY = re.compile(r'\b(?:first ever|no prior work|no previous studies|all existing|unprecedented|state.of.the.art)\b|首次|所有现有|从未|填补.{0,12}空白', re.I)
RESULT_CLAIM = re.compile(r'\boutperform\w*\b|\breduc\w*\s+(?:the\s+)?(?:error|cost|runtime)|\bachiev\w*\s+\d|性能优于|降低.{0,8}(?:成本|误差|耗时)',re.I)
CITE = re.compile(r'\[[^\]\n]*@[^\]\n]*\]')


def index(rows, name):
    result = {}
    for row in rows:
        key = row['id']
        if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9_.:-]+', key) or key in result:
            raise ValueError(name+' require unique safe IDs')
        result[key] = row
    return result


def audit(root, job):
    root = root.resolve()
    if not isinstance(job.get('case_id'), str) or not job['case_id']:
        raise ValueError('Keep the original case_id')
    sources, groups = index(job['sources'],'Sources'), index(job['groups'],'Groups')
    cards, sections = index(job['cards'],'Cards'), index(job['sections'],'Sections')
    paragraphs = index(job['paragraphs'],'Paragraphs')
    sentences = index([s for p in paragraphs.values() for s in p['sentences']], 'Sentences')
    if not paragraphs or not sentences:
        raise ValueError('Supply actual editable paragraphs and sentences')
    cache = {}
    for source in sources.values():
        if source['role'] not in ROLES:
            raise ValueError('Unknown source role')
        cache[source['id']] = load_source(root, source)
    writing_scope = job.get('writing_scope')
    required_roles = {'background','synthesis','gap','contribution'}
    scope_evidence = []
    if writing_scope is not None:
        roles = writing_scope.get('required_roles')
        if (not isinstance(roles, list) or not roles or any(role not in KINDS - {'transition'} for role in roles)
                or not isinstance(writing_scope.get('reason'), str) or not writing_scope['reason'].strip()):
            raise ValueError('Writing scope requires nonempty actual task roles and a reason')
        scope_evidence, errors = verify(root, sources, writing_scope.get('task_evidence', []), cache)
        if errors or not scope_evidence or any(sources[e['source_id']]['role'] != 'context' for e in scope_evidence):
            raise ValueError('Writing scope must cite the actual task instruction as a context source')
        required_roles = set(roles)
    for group in groups.values():
        if not group.get('title') or not group.get('basis'):
            raise ValueError('Groups need a readable title and a problem/method-based grouping reason')
    section_order = {key: position for position,key in enumerate(sections)}
    orders = [section_order[p['section_id']] for p in paragraphs.values()]
    if orders != sorted(orders):
        raise ValueError('Keep paragraphs in the declared section order')
    card_issues, card_evidence, sentence_issues, sentence_evidence = {}, {}, {}, {}
    for key, card in cards.items():
        issues = {}
        if card['source_id'] not in sources or sources[card['source_id']]['role'] != 'literature' or card['group_id'] not in groups:
            issues['identity'] = 'Cards require a literature source and an actual group'
        for field in ('problem','method','setting','evaluation','finding'):
            if not card.get(field):
                issues[field] = 'Record the actual value or explicitly mark not_reported'
        checked, errors = verify(root, sources, card.get('evidence', []), cache)
        limit = card['limitation']
        if limit['status'] not in {'reported','not_reported','unavailable','not_applicable'} or not limit.get('text'):
            issues['limitation'] = 'Separate reported limitations from missing/unavailable information'
        limit_checked, limit_errors = verify(root, sources, limit.get('evidence', []), cache)
        if limit['status'] == 'reported' and not limit_checked:
            issues['limitation'] = 'A reported limitation needs its own original excerpt'
        if errors or limit_errors or not checked:
            issues['evidence'] = errors+limit_errors or 'Missing source evidence'
        all_evidence = checked+limit_checked
        if any(item['source_id'] != card['source_id'] for item in all_evidence):
            issues['source_binding'] = 'Do not attach another paper’s methods or limits to this card'
        card_evidence[key] = all_evidence
        if issues:
            card_issues[key] = issues
    for key, sentence in sentences.items():
        issues = {}
        if sentence['kind'] not in KINDS or not isinstance(sentence['text'],str) or not sentence['text'].strip():
            raise ValueError('Sentence needs a supported kind and nonempty actual prose')
        citations = sentence.get('citations', [])
        printed = [key for group in CITE.findall(sentence['text']) for key in re.findall(r'@([A-Za-z0-9_.:-]+)', group)]
        if not isinstance(citations,list) or set(printed) != set(citations) or set(citations)-set(sources):
            issues['citations'] = 'Every actual @ID citation must map to its declared original source'
        checked, errors = verify(root, sources, sentence.get('evidence', []), cache)
        if errors:
            issues['evidence'] = errors
        kind = sentence['kind']
        premise_ids = sentence.get('premises', []) if kind == 'gap' else sentence.get('card_ids', [])
        premises = [cards[k] for k in premise_ids if k in cards]
        if kind in {'synthesis','gap'}:
            if not premises or len(premises) != len(premise_ids) or any(k in card_issues for k in premise_ids) or not sentence.get('reason'):
                issues['premises'] = 'Synthesis and gaps require verified cards and an explicit inference reason'
            checked += [e for card_id in premise_ids if card_id in card_evidence for e in card_evidence[card_id]]
        source_ids = {item['source_id'] for item in checked}
        if set(citations)-source_ids:
            issues['citation_evidence'] = 'Each cited paper needs its own evidence for this sentence'
        if kind in {'background','prior_work','synthesis','gap','contribution'} and not checked:
            issues['missing_evidence'] = 'A substantive statement needs actual source evidence'
        if kind == 'prior_work' and (not citations or any(sources[c]['role'] != 'literature' for c in citations if c in sources)):
            issues['prior_work'] = 'Prior-work claims must refer to the original literature'
        if kind == 'synthesis':
            if len({card['source_id'] for card in premises}) < 2:
                issues['comparison'] = 'A cross-paper synthesis needs at least two actual papers'
            if sentence.get('comparison') not in {'descriptive','quantitative'}:
                issues['comparison'] = 'Declare the comparison as descriptive or quantitative'
            if sentence.get('comparison') == 'quantitative':
                required = ('dataset','split','metric','metric_direction','protocol')
                values = [card.get('evaluation',{}) for card in premises]
                if not values or any(not isinstance(v,dict) or any(not v.get(f) or v[f]=='not_reported' for f in required) for v in values) or any(any(v.get(f)!=values[0].get(f) for f in required) for v in values[1:]):
                    issues['comparability'] = 'Do not rank results with different or unreported datasets, splits, metrics or protocols'
        if kind == 'gap':
            if sentence.get('scope') not in {'provided_corpus','documented_search'} or not sentence.get('scope_text') or sentence['scope_text'] not in sentence['text']:
                issues['gap_scope'] = 'State the actual corpus/search boundary in the prose'
            if sentence.get('scope') == 'documented_search' and not any(sources[e['source_id']]['role']=='search_log' for e in checked):
                issues['gap_scope'] = 'A wider search claim needs an actual recorded search source'
            gap_type = sentence.get('gap_type')
            if gap_type not in {'reported_limitation','reporting','inconsistency'}:
                issues['gap_premises'] = 'Distinguish reported scientific limits, reporting gaps and conflicting evidence'
            elif gap_type == 'reported_limitation' and any(c['limitation']['status'] != 'reported' for c in premises):
                issues['gap_premises'] = 'Not reported is not evidence that prior work cannot handle a problem'
            elif gap_type == 'inconsistency' and len({c['source_id'] for c in premises}) < 2:
                issues['gap_premises'] = 'An inconsistency requires separately sourced statements'
        if kind == 'contribution':
            stage = sentence.get('stage')
            expected = {'planned':'own_plan','implemented':'own_method','measured':'own_result'}.get(stage)
            if expected is None or not any(sources[e['source_id']]['role']==expected for e in checked):
                issues['contribution_source'] = 'Match planned methods, implemented methods and observed results to their actual own-work sources'
            if stage == 'planned' and not re.search(r'\b(?:plan|aim|intend|will|propose to)\b|计划|拟|预期', sentence['text'],re.I):
                issues['contribution_stage'] = 'Planned work cannot be stated as an achieved result'
            if stage != 'planned' and RESULT_CLAIM.search(sentence['text']) and not any(sources[e['source_id']]['role']=='own_result' for e in checked):
                issues['contribution_source'] = 'An observed performance claim needs actual own-result evidence'
            if not sentence.get('addresses') or any(g not in sentences or sentences[g]['kind']!='gap' for g in sentence.get('addresses', [])) or not sentence.get('alignment_reason'):
                issues['contribution_gap'] = 'Link each contribution to an actual gap and explain the correspondence'
        if NOVELTY.search(sentence['text']):
            issues['novelty'] = 'Absolute novelty/superiority claims need a bounded, evidence-supported rewrite or explicit author review'
        missing_numbers = numbers(sentence['text']) - numbers(' '.join(e['quote'] for e in checked))
        if missing_numbers:
            issues['unsupported_numbers'] = dict(missing_numbers)
        if checked and any(QUALIFICATION.search(e['quote']) for e in checked) and not sentence.get('conditions') and not sentence.get('reason') and not sentence.get('alignment_reason'):
            issues['qualification_review'] = 'Record how the original limitations/conditions are retained'
        if kind == 'transition' and (citations or numbers(sentence['text'])):
            issues['transition'] = 'Factual or quantitative material is not a source-free transition'
        sentence_evidence[key] = checked
        if issues:
            sentence_issues[key] = issues
    for key,sentence in sentences.items():
        if sentence['kind']=='contribution' and any(g in sentence_issues for g in sentence.get('addresses', [])):
            sentence_issues.setdefault(key,{})['gap_dependency'] = 'The claimed gap is still unresolved'
    excluded = {}
    required = set(job.get('required_sources',[]))
    for item in job.get('excluded_sources',[]):
        if item['source_id'] not in sources or not item.get('reason') or item['source_id'] in required:
            raise ValueError('Exclusions need actual sources, reasons and cannot remove task-required papers')
        excluded[item['source_id']] = item['reason']
    represented = {c['source_id'] for k,c in cards.items() if k not in card_issues}
    cited = {c for key,s in sentences.items() if key not in sentence_issues for c in s.get('citations',[])}
    expected_literature = {key for key,s in sources.items() if s['role']=='literature'} - set(excluded)
    roles = {s['kind'] for key,s in sentences.items() if key not in sentence_issues}
    metadata_gaps = {key:[f for f in ('title','authors','year') if not sources[key].get(f)] for key in expected_literature|cited if key in sources}
    metadata_gaps = {key:fields for key,fields in metadata_gaps.items() if fields}
    coverage = {'unrepresented_sources':sorted((expected_literature|{r for r in required if r not in excluded})-(represented&cited)),
                'missing_roles':sorted(required_roles-roles),
                'empty_groups':[key for key in groups if not any(c['group_id']==key for c in cards.values())],
                'metadata_gaps':metadata_gaps,'excluded_sources':excluded}
    status = 'needs_review' if card_issues or sentence_issues or any(coverage[k] for k in ('unrepresented_sources','missing_roles','empty_groups','metadata_gaps')) else 'passed'
    if writing_scope is not None:
        coverage['writing_scope'] = {'required_roles':sorted(required_roles), 'reason':writing_scope['reason'],
                                     'task_evidence':scope_evidence}
    return {'case_id':job['case_id'],'status':status,'source_hashes':{key:v[2] for key,v in cache.items()},
            'card_issues':card_issues,'sentence_issues':sentence_issues,'coverage':coverage,
            'card_evidence':card_evidence,'sentence_evidence':sentence_evidence,
            'counts':{'papers':len(expected_literature),'cards':len(cards),'sentences':len(sentences)},
            'scope':'Source existence, citations, recorded premises, selected numbers and role separation. Scientific meaning, grouping validity, gap logic and contribution strength require actual source review.'}


def render_with_map(job, report, proposed=False):
    sections = {s['id']:s for s in job['sections']}
    parts, spans, previous, offset = [], [], None, 0
    for paragraph in job['paragraphs']:
        if paragraph['section_id'] != previous:
            previous = paragraph['section_id']
            heading = '# '+sections[previous]['title']+'\n\n'
            parts.append(heading)
            offset += len(heading)
        for index, sentence in enumerate(paragraph['sentences']):
            if index:
                joiner = paragraph.get('joiner',' ')
                parts.append(joiner)
                offset += len(joiner)
            checked = sentence['id'] not in report['sentence_issues']
            text = sentence['text'] if proposed or checked else '<!-- AUTHOR QUERY '+sentence['id']+': see audit.json -->'
            spans.append({'sentence_id':sentence['id'], 'paragraph_id':paragraph['id'], 'section_id':previous,
                          'start':offset, 'end':offset+len(text), 'text':text,
                          'status':'checks_passed' if checked else 'needs_review',
                          'evidence':report['sentence_evidence'].get(sentence['id'],[])})
            parts.append(text)
            offset += len(text)
        parts.append('\n\n')
        offset += 2
    return ''.join(parts)[:-1], spans


def render(job, report, proposed=False):
    return render_with_map(job, report, proposed)[0]


def author_issues(job, report):
    rows = ['# Author questions', '']
    for paragraph in job['paragraphs']:
        for sentence in paragraph['sentences']:
            issues = report['sentence_issues'].get(sentence['id'])
            if issues:
                rows += ['## '+sentence['id'], '', sentence['text'], '',
                         json.dumps(issues, ensure_ascii=False, indent=2), '']
    for card, issues in report['card_issues'].items():
        rows += ['## Literature card '+card, '', json.dumps(issues,ensure_ascii=False,indent=2), '']
    rows += ['## Coverage', '', json.dumps(report['coverage'],ensure_ascii=False,indent=2), '']
    return '\n'.join(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('root','job','out'):
        parser.add_argument('--'+name,required=True,type=Path)
    args = parser.parse_args()
    root,out = args.root.resolve(),args.out.resolve()
    if not root.is_dir() or out.exists() or out.is_relative_to(root):
        parser.error('Use an existing source directory and a new output outside it')
    try:
        job = json.loads(args.job.read_text(encoding='utf-8-sig'))
        report = audit(root,job)
    except (KeyError,TypeError,ValueError,OSError) as error:
        parser.error(str(error))
    out.mkdir(parents=True)
    for name,content in [('manuscript.md',render(job,report)),('proposed.md',render(job,report,True))]:
        (out/name).write_bytes(content.encode('utf-8'))
        assert (out/name).read_bytes().decode('utf-8') == content
    manuscript, spans = render_with_map(job, report)
    for span in spans:
        if manuscript[span['start']:span['end']] != span['text']:
            raise ValueError('Rendered sentence offset differs from the actual manuscript')
    (out/'manuscript-map.json').write_text(json.dumps({'case_id':job['case_id'], 'file':'manuscript.md',
        'offset_unit':'Unicode characters, zero-based half-open offsets', 'sentences':spans},
        ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (out/'author-issues.md').write_text(author_issues(job,report),encoding='utf-8')
    references = []
    cited_ids = {key for p in job['paragraphs'] for s in p['sentences'] for key in s.get('citations',[])}
    for source in job['sources']:
        if source['role']=='literature' or source['id'] in cited_ids:
            row = {'id':source['id'],'title':source.get('title',''),'author':[{'literal':a} for a in source.get('authors',[])]}
            if source.get('year'):
                row['issued'] = {'date-parts':[[source['year']]]}
            for field in ('DOI','URL','container-title','type'):
                if source.get(field):
                    row[field] = source[field]
            references.append(row)
    for name,data in [('audit.json',report),('evidence-matrix.json',job),('references.json',references)]:
        raw = json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
        (out/name).write_text(raw,encoding='utf-8')
        assert json.loads((out/name).read_text(encoding='utf-8')) == data
    rows = ['| Group | Source | Problem | Method | Setting | Evaluation | Finding | Limitation status | Limitation | Check status |','|---|---|---|---|---|---|---|---|---|---|']
    groups = {g['id']:g for g in job['groups']}
    for card in job['cards']:
        evaluation = json.dumps(card['evaluation'],ensure_ascii=False) if isinstance(card['evaluation'],dict) else card['evaluation']
        values = [groups.get(card['group_id'],{}).get('title',card['group_id']),card['source_id'],card['problem'],card['method'],card['setting'],evaluation,card['finding'],card['limitation']['status'],card['limitation']['text'],'needs_review' if card['id'] in report['card_issues'] else 'checks_passed']
        rows.append('| '+' | '.join(str(v).replace('|','\\|').replace('\n',' ') for v in values)+' |')
    (out/'comparison-matrix.md').write_text('\n'.join(rows)+'\n',encoding='utf-8')
    sentences = [s for p in job['paragraphs'] for s in p['sentences']]
    mapping = ['| Gap | Scope | Premise cards | Contribution | Stage | Own evidence |','|---|---|---|---|---|---|']
    for gap in (s for s in sentences if s['kind']=='gap'):
        contributions = [s for s in sentences if s['kind']=='contribution' and gap['id'] in s.get('addresses',[])]
        for contribution in contributions or [{}]:
            own = '; '.join(e['source_id']+' @ '+str(e['location']) for e in contribution.get('evidence',[]))
            values = [gap['id'],gap.get('scope_text',''),', '.join(gap.get('premises',[])),contribution.get('id','unaddressed'),contribution.get('stage',''),own]
            mapping.append('| '+' | '.join(str(v).replace('|','\\|').replace('\n',' ') for v in values)+' |')
    (out/'argument-map.md').write_text('\n'.join(mapping)+'\n',encoding='utf-8')
    if job.get('original_draft'):
        path,raw,digest = load_source(root,job['original_draft'])
        delta = ''.join(difflib.unified_diff(raw.decode('utf-8-sig').splitlines(keepends=True),render(job,report).splitlines(keepends=True),fromfile=path.name,tofile='manuscript.md'))
        (out/'revision.diff').write_text(delta,encoding='utf-8')
        (out/'revision-source.json').write_text(json.dumps({'sha256':digest,'file':job['original_draft']['file']})+'\n',encoding='utf-8')
    print(json.dumps({'status':report['status'],**report['counts']}))
    return int(report['status']!='passed')


if __name__=='__main__':
    raise SystemExit(main())
