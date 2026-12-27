"""Validate review decisions and export a new immutable snapshot. Never edits inputs."""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from openpyxl import load_workbook
from src.dataset import ROOT, COLUMNS, LABELS, STATUSES, read_csv, write_csv, validate

IMMUTABLE = [c for c in COLUMNS if c not in {'reviewed','reviewer','review_status','notes'}]

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def sheet_rows(ws):
    header = [cell.value for cell in ws[1]]
    if header != COLUMNS:
        raise ValueError(f'{ws.title}: headers must exactly match dataset schema')
    rows = []
    for cells in ws.iter_rows(min_row=2):
        if any(cell.data_type == 'f' for cell in cells):
            raise ValueError(f'{ws.title}: formulas are not accepted as submitted data')
        values = ['TRUE' if c.value is True else 'FALSE' if c.value is False else '' if c.value is None else str(c.value) for c in cells]
        if any(values):
            rows.append(dict(zip(COLUMNS, values)))
    return rows

def decisions(row):
    status = row['review_status']
    if status not in STATUSES:
        raise ValueError(f"{row['id']}: invalid review status")
    if row['reviewed'] not in {'TRUE','FALSE'}:
        raise ValueError(f"{row['id']}: reviewed must be TRUE/FALSE")
    if status == 'pending':
        if row['reviewed'] != 'FALSE' or row['reviewer'].strip():
            raise ValueError('Pending rows must be FALSE with empty reviewer')
    elif row['reviewed'] != 'TRUE' or not row['reviewer'].strip():
        raise ValueError('A review decision requires TRUE and a human reviewer identifier')
    if status in {'rejected','needs_revision'} and not row['notes'].strip():
        raise ValueError('Rejected/revision decisions require an explanatory note')

def import_reviews(workbook, dataset=None, output_dir=None, dry_run=False):
    workbook = Path(workbook)
    dataset = Path(dataset or ROOT/'data/synthetic/fahmak_synthetic_v0.1.csv')
    initial_hashes = {'synthetic': digest(dataset), 'workbook': digest(workbook)}
    originals, header = read_csv(dataset)
    if header != COLUMNS or len(originals) != 400 or len({r['id'] for r in originals}) != 400:
        raise ValueError('Unexpected or non-unique pilot baseline')
    if not validate(originals, header, pilot=True)['valid']:
        raise ValueError('Pilot baseline validation failed')
    baseline = {r['id']: r for r in originals}
    wb = load_workbook(workbook, data_only=False)
    try:
        reference = sheet_rows(wb['Synthetic_All'])
        if len(reference) != len(originals) or {r['id']: r for r in reference} != baseline:
            raise ValueError('Synthetic_All reference was changed; restore the original reference')
        reviewed, seen = [], set()
        for name, labels in [('Person_1_Review',set(LABELS[:10])), ('Person_2_Review',set(LABELS[10:]))]:
            entries = sheet_rows(wb[name])
            if len(entries) != 200:
                raise ValueError(f'{name}: expected 200 rows')
            for row in entries:
                identifier = row['id']
                if identifier not in baseline or identifier in seen:
                    raise ValueError('Unknown or duplicated synthetic sample ID')
                if baseline[identifier]['intent'] not in labels:
                    raise ValueError('Sample moved to an unauthorized reviewer worksheet')
                if any(row[c] != baseline[identifier][c] for c in IMMUTABLE):
                    raise ValueError(f'{identifier}: unauthorized original text, label or provenance edit')
                decisions(row)
                seen.add(identifier)
                reviewed.append(row)
        if seen != set(baseline):
            raise ValueError('Missing synthetic IDs')
        human = []
        for name, prefix, source, labels in [('Human_Collection_1','F-H1','human',set(LABELS[:10])), ('Human_Collection_2','F-H2','human',set(LABELS[10:])), ('Expert_Collection','F-EX','expert',set(LABELS))]:
            slots = {f'{prefix}-{n:04}' for n in range(1,101)}
            slot_seen = set()
            for row in sheet_rows(wb[name]):
                if row['id'] not in slots or row['id'] in slot_seen:
                    raise ValueError('Unexpected or repeated human collection slot ID')
                slot_seen.add(row['id'])
                if not row['text'].strip():
                    if any(row[c] for c in COLUMNS if c != 'id'):
                        raise ValueError('Incomplete human collection row: ' + row['id'])
                    continue
                if row['id'] in seen or row['source'] != source or row['intent'] not in labels:
                    raise ValueError('Invalid human/expert provenance, assignment or ID')
                decisions(row)
                seen.add(row['id'])
                human.append(row)
        combined = reviewed + human
        result = validate(combined)
        if not result['valid'] or result['potential_pii']:
            raise ValueError('Imported dataset validation failed: ' + json.dumps(result['errors'] or result['potential_pii'], ensure_ascii=False))
        summary = {'synthetic_rows': len(reviewed), 'human_or_expert_rows': len(human),
                   'approved': sum(r['review_status'] == 'approved' for r in combined),
                   'rejected': sum(r['review_status'] == 'rejected' for r in combined),
                   'needs_revision': sum(r['review_status'] == 'needs_revision' for r in combined),
                   'pending': sum(r['review_status'] == 'pending' for r in combined),
                   'near_duplicate_pairs': len(result['near_duplicates']), 'dry_run': dry_run,
                   'input_hashes': initial_hashes,
                   'provenance_note': 'Human/expert authorship and reviewer identity are team attestations, not independently authenticated by this script.'}
        if initial_hashes != {'synthetic': digest(dataset), 'workbook': digest(workbook)}:
            raise ValueError('Inputs changed during import; no export created')
        if dry_run:
            return summary
        output = Path(output_dir) if output_dir else ROOT/'data/processed'/('reviews_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '_' + uuid4().hex[:8])
        # mkdir is exclusive: previous exports can never be overwritten.
        output.mkdir(parents=True, exist_ok=False)
        write_csv(output/'synthetic_reviewed.csv', reviewed)
        write_csv(output/'human_expert_collected.csv', human)
        write_csv(output/'approved.csv', [r for r in combined if r['review_status'] == 'approved'])
        write_csv(output/'rejected.csv', [r for r in combined if r['review_status'] == 'rejected'])
        write_csv(output/'needs_revision.csv', [r for r in combined if r['review_status'] == 'needs_revision'])
        (output/'validation.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        (output/'manifest.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
        summary['output_dir'] = str(output)
        return summary
    finally:
        wb.close()

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--workbook', type=Path, default=ROOT/'data/Fahmak_Dataset_Review.xlsx')
    parser.add_argument('--output-dir', type=Path)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    try:
        print(json.dumps(import_reviews(args.workbook, output_dir=args.output_dir, dry_run=args.dry_run), ensure_ascii=True, indent=2))
    except (ValueError, KeyError, FileExistsError) as error:
        parser.exit(1, str(error)+'\n')
