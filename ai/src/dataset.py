"""Versioned dataset IO and lightweight validation. No model downloads/training."""
import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLUMNS = ['id', 'text', 'intent', 'dialect', 'source', 'group_id', 'reviewed', 'reviewer', 'review_status', 'notes']
CHALLENGE_COLUMNS = ['id', 'text', 'challenge_type', 'expected_intents', 'expected_route', 'expected_behavior', 'source', 'review_status', 'notes']
LABELS = ['PAIN_PRESENCE', 'PAIN_LOCATION', 'PAIN_INTENSITY', 'PAIN_DURATION', 'PAIN_CHANGE', 'NAUSEA_PRESENCE', 'DIZZINESS_PRESENCE', 'BREATHING_DIFFICULTY', 'TEMPERATURE_FEELING', 'COMFORT_CHECK', 'WATER_REQUEST', 'FOOD_REQUEST', 'TOILET_REQUEST', 'SLEEP_REQUEST', 'POSITION_CHANGE', 'CONTACT_FAMILY', 'EMOTIONAL_STATE', 'UNDERSTANDING', 'GENERAL_NEEDS', 'OTHER']
STATUSES = {'pending', 'approved', 'rejected', 'needs_revision'}
ARABIC = re.compile(r'[\u0621-\u063A\u0641-\u064A\u066E-\u06D3]')
GROUP = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.:-]{2,100}$')

def read_csv(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        return list(reader), reader.fieldnames

def write_csv(path, rows, columns=COLUMNS):
    """Exclusive creation protects both raw and generated originals."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

def normalize(text):
    text = unicodedata.normalize('NFKC', text)
    text = re.sub(r'[\u064B-\u065F\u0670\u0640]', '', text)
    text = re.sub('[أإآٱ]', 'ا', text).replace('ى', 'ي')
    return ' '.join(re.sub(r'[^\w\s]', ' ', text, flags=re.UNICODE).split())

def pii_flags(text):
    """Heuristic flags only; cannot establish absence of personal information."""
    patterns = {'email': r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}',
                'phone_or_identifier': r'(?:\+?\d[\d\s()-]{6,}\d)',
                'identity_context': r'(?:اسمي|رقم هويتي|رقم الهوية|عنواني|رقم ملفي|تاريخ ميلادي)',
                'url': r'https?://\S+'}
    return [name for name, pattern in patterns.items() if re.search(pattern, text)]

def is_arabic_text(text):
    return bool(ARABIC.search(text)) and not any(
        char.isalpha() and 'ARABIC' not in unicodedata.name(char, '') for char in text
    )

def validate(rows, columns=COLUMNS, pilot=False, near_threshold=0.82):
    errors, warnings = [], []
    missing = sorted(set(COLUMNS) - set(columns or []))
    if missing:
        errors.append({'kind': 'missing_columns', 'columns': missing})
    ids, exact, normalized, groups = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
    pii = []
    for index, row in enumerate(rows, 2):
        identifier = row.get('id', '')
        def error(kind, **extra):
            errors.append({'row': index, 'id': identifier, 'kind': kind, **extra})
        for field in ['id', 'text', 'intent', 'dialect', 'source', 'group_id', 'reviewed', 'review_status']:
            if not str(row.get(field) or '').strip():
                error('missing_value', field=field)
        ids[identifier].append(index)
        text = row.get('text') or ''
        exact[text].append(row)
        normalized[normalize(text)].append(row)
        groups[row.get('group_id', '')].append(row)
        if row.get('intent') not in LABELS:
            error('invalid_intent')
        if row.get('dialect') not in {'PS', 'MSA'}:
            error('invalid_dialect')
        if row.get('source') not in {'human', 'synthetic', 'expert'}:
            error('invalid_source')
        status, reviewed, reviewer = row.get('review_status'), row.get('reviewed'), row.get('reviewer', '')
        if status not in STATUSES:
            error('invalid_review_status')
        if reviewed not in {'TRUE', 'FALSE'}:
            error('invalid_reviewed')
        if status == 'pending':
            if reviewed != 'FALSE' or reviewer:
                error('pending_review_inconsistent')
        elif status in STATUSES and (reviewed != 'TRUE' or not reviewer.strip()):
            error('decision_requires_human_reviewer')
        if not GROUP.fullmatch(row.get('group_id') or ''):
            error('invalid_group_id')
        if not is_arabic_text(text):
            error('non_arabic_text')
        flags = pii_flags(text + ' ' + (row.get('notes') or ''))
        if flags:
            pii.append({'id': identifier, 'flags': flags})
    duplicates = lambda mapping: [[r['id'] for r in values] for values in mapping.values() if len(values) > 1]
    exact_dups, norm_dups = duplicates(exact), duplicates(normalized)
    for identifier, indices in ids.items():
        if len(indices) > 1:
            errors.append({'kind': 'duplicate_id', 'id': identifier, 'rows': indices})
    for name, mapping in [('exact', exact), ('normalized', normalized)]:
        for values in mapping.values():
            if len(values) > 1:
                errors.append({'kind': name + '_duplicate', 'ids': [r['id'] for r in values]})
                if len({r.get('intent') for r in values}) > 1:
                    errors.append({'kind': 'conflicting_labels', 'ids': [r['id'] for r in values]})
    for group, values in groups.items():
        if len({r.get('intent') for r in values}) > 1:
            errors.append({'kind': 'group_crosses_labels', 'group_id': group})
    distribution = Counter(r.get('intent') for r in rows)
    dialects = Counter(r.get('dialect') for r in rows)
    by_intent = {label: dict(Counter(r.get('dialect') for r in rows if r.get('intent') == label)) for label in LABELS}
    if pilot:
        if len(rows) != 400 or any(distribution[label] != 20 or by_intent[label] != {'PS': 16, 'MSA': 4} for label in LABELS):
            errors.append({'kind': 'pilot_distribution'})
        if any(r.get('source') != 'synthetic' or r.get('reviewed') != 'FALSE' or r.get('review_status') != 'pending' or r.get('reviewer') for r in rows):
            errors.append({'kind': 'pilot_provenance'})
        for label in LABELS:
            if len({r.get('group_id') for r in rows if r.get('intent') == label}) < 2:
                errors.append({'kind': 'intent_has_single_group', 'intent': label})
    near = []
    if len(rows) > 1 and any(normalize(r.get('text') or '') for r in rows):
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
        matrix = TfidfVectorizer(analyzer='char', ngram_range=(2, 5), preprocessor=normalize).fit_transform([r.get('text') or '' for r in rows])
        scores = cosine_similarity(matrix)
        for a in range(len(rows)):
            for b in range(a + 1, len(rows)):
                if scores[a, b] >= near_threshold:
                    near.append({'ids': [rows[a]['id'], rows[b]['id']], 'score': round(float(scores[a, b]), 4), 'same_group': rows[a].get('group_id') == rows[b].get('group_id'), 'same_intent': rows[a].get('intent') == rows[b].get('intent')})
    if near:
        warnings.append('Potential near duplicates require human review; nothing removed automatically.')
    if pii:
        warnings.append('Potential PII requires manual review; heuristic detection is incomplete.')
    lengths = sorted(len((r.get('text') or '').split()) for r in rows)
    return {'valid': not errors, 'total': len(rows), 'errors': errors, 'warnings': warnings,
            'intent_distribution': dict(distribution), 'dialect_distribution': dict(dialects),
            'dialect_by_intent': by_intent, 'source_distribution': dict(Counter(r.get('source') for r in rows)),
            'review_distribution': dict(Counter(r.get('review_status') for r in rows)),
            'group_count': len(groups), 'exact_duplicates': exact_dups, 'normalized_duplicates': norm_dups,
            'near_duplicate_threshold': near_threshold, 'near_duplicates': near, 'potential_pii': pii,
            'question_word_lengths': {'min': min(lengths, default=0), 'max': max(lengths, default=0), 'mean': round(sum(lengths) / len(lengths), 2) if lengths else 0, 'median': (lengths[(len(lengths)-1)//2] + lengths[len(lengths)//2])/2 if lengths else 0, 'histogram': dict(sorted(Counter(lengths).items()))}}

def validate_challenge(rows, training):
    errors = []
    expected = {'compound': 25, 'unsupported': 25, 'ambiguous': 20, 'negated': 15, 'asr_error': 15}
    if Counter(r.get('challenge_type') for r in rows) != expected:
        errors.append('Challenge category distribution mismatch')
    ids, texts = set(), {normalize(r['text']) for r in training}
    for row in rows:
        if set(row) != set(CHALLENGE_COLUMNS) or any(not row.get(k) for k in CHALLENGE_COLUMNS if k != 'notes'):
            errors.append('Challenge schema or required field failure')
        if row['id'] in ids:
            errors.append('Duplicate challenge ID')
        ids.add(row['id'])
        normalized = normalize(row['text'])
        if normalized in texts:
            errors.append('Challenge duplicate or overlap: ' + row['id'])
        texts.add(normalized)
        if row['expected_route'] not in {'classifier', 'llm', 'clarification'}:
            errors.append('Invalid challenge route')
        try:
            labels = json.loads(row['expected_intents'])
            if not isinstance(labels, list) or any(x not in LABELS for x in labels):
                errors.append('Invalid expected intents')
        except (ValueError, TypeError):
            errors.append('Expected intents must be a JSON array')
        if row['source'] != 'synthetic' or row['review_status'] != 'pending':
            errors.append('Challenge provenance failure')
        if not is_arabic_text(row['text']) or pii_flags(row['text']):
            errors.append('Challenge language or privacy flag')
    return {'valid': not errors, 'total': len(rows), 'distribution': dict(Counter(r['challenge_type'] for r in rows)), 'errors': errors}
