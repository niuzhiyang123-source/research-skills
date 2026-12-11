"""Biological constraints, separate from evidence existence and rendering."""
BIOLOGICAL_KINDS = {'gene', 'protein', 'complex', 'receptor', 'cell', 'rna', 'compound', 'entity', 'process', 'output'}
RELATIONS = {'activation', 'inhibition', 'binding', 'association', 'phosphorylation',
             'ubiquitination', 'translocation', 'conversion', 'recruitment', 'transcription'}


def group_key(group):
    return group.get('id', group.get('label'))


def check_biological_plan(plan):
    errors, warnings, review_gaps = [], [], []
    entities = {e.get('id'): e for e in plan.get('entities', [])}
    groups = {group_key(g): g for g in plan.get('groups', [])}
    if len(entities)!=len(plan.get('entities',[])) or any(not e.get('id') or not e.get('label') for e in plan.get('entities',[])):
        errors.append('Missing or duplicate entity IDs/labels')
    if len(groups)!=len(plan.get('groups',[])):
        errors.append('Duplicate compartment IDs')
    if not entities:
        errors.append('No entities')
    for eid, e in entities.items():
        if e.get('kind') not in BIOLOGICAL_KINDS:
            errors.append('Unknown biological type: ' + str(eid))
        if e.get('compartment') and e['compartment'] not in groups:
            errors.append('Unknown compartment for ' + str(eid))
        elif e.get('compartment') and eid not in groups[e['compartment']].get('members',[]):
            errors.append('Entity compartment differs from group membership: ' + str(eid))
        if e.get('kind') == 'complex' and not e.get('members'):
            warnings.append('Complex composition not declared: ' + str(eid))
        if e.get('species') is None:
            warnings.append('Species unreported/unspecified: ' + str(eid))
        if e.get('kind') in {'gene', 'protein'} and not e.get('standard_id'):
            warnings.append('No canonical ID reported: ' + str(eid))
    for gid, g in groups.items():
        for eid in g.get('members', []):
            if eid not in entities:
                errors.append('Unknown compartment member: ' + str(eid))
        region = g.get('region', {})
        if region and (region.get('width_mm', 0) <= 0 or region.get('height_mm', 0) <= 0):
            errors.append('Invalid compartment region: ' + str(gid))
    for i, r in enumerate(plan.get('relations', [])):
        key = 'edge:' + str(i)
        if r.get('relation') not in RELATIONS:
            errors.append(key + ': use a biological relation; feedback is a role, not an effect')
        if r.get('source') not in entities or r.get('target') not in entities:
            errors.append(key + ': unknown endpoint')
            continue
        start, end = entities[r['source']], entities[r['target']]
        if not r.get('evidence', {}).get('quote'):
            review_gaps.append(key + ': missing mechanism quote')
        review = r.get('review', {})
        if review.get('supports_relation') is not True or review.get('supports_direction') is not True:
            review_gaps.append(key + ': relation/direction requires source review')
        if not isinstance(r.get('conditions'), list) or not r.get('evidence_type'):
            review_gaps.append(key + ': preserve conditions and evidence_type')
        if r.get('evidence_type') in {'hypothesis', 'inference'} and r.get('certainty') != 'uncertain':
            errors.append(key + ': inferred/hypothetical relation must be visually uncertain')
        if start.get('species') and end.get('species') and start['species'] != end['species'] and not r.get('cross_species_basis'):
            review_gaps.append(key + ': cross-species interaction needs source justification')
        if r.get('relation') == 'translocation':
            a, b = r.get('compartment_from'), r.get('compartment_to')
            if not a or not b or a == b or a not in groups or b not in groups:
                errors.append(key + ': invalid translocation compartments')
            else:
                if r['source'] not in groups[a].get('members', []) or r['target'] not in groups[b].get('members', []):
                    errors.append(key + ': transported state not in declared endpoint compartments')
            identity_a = start.get('identity', start.get('standard_id'))
            identity_b = end.get('identity', end.get('standard_id'))
            if not identity_a or not identity_b:
                review_gaps.append(key + ': transported identity unverified')
            elif identity_a != identity_b or start.get('kind') != end.get('kind') or start.get('state') != end.get('state'):
                errors.append(key + ': transport changes molecular identity/type/state')
    for i, m in enumerate(plan.get('data_mappings', [])):
        channel = m.get('visual_channel')
        required = {'source', 'row', 'field', 'visual_channel', 'unit'}
        required.add('edge_index' if channel == 'width' else 'node')
        if channel != 'text':
            required.add('domain')
        if required - m.keys() or channel not in {'color', 'width', 'size', 'text'}:
            errors.append('Incomplete data mapping: ' + str(i))
        if m.get('renderer_implemented') is False:
            errors.append('Data mapping explicitly has no renderer: ' + str(i))
    return {'name': 'biological_semantics', 'status': 'fail' if errors else 'warn' if review_gaps else 'pass',
            'issues': errors, 'review_gaps': review_gaps, 'nomenclature_warnings': warnings,
            'scope': 'Structural constraints do not prove scientific truth.'}
