"""Behavioral tests use disposable workbooks/CSVs; no real human data is created."""
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path
import pytest
from openpyxl import load_workbook
from src.dataset import ROOT, COLUMNS, LABELS, normalize, read_csv, write_csv, validate, validate_challenge
from scripts.build_review_workbook import create_workbook, SHEETS
from scripts.import_reviews import import_reviews

DATA = ROOT/'data/synthetic/fahmak_synthetic_v0.1.csv'
WORKBOOK = ROOT/'data/Fahmak_Dataset_Review.xlsx'

@pytest.fixture(scope='module')
def pilot():
    return read_csv(DATA)[0]

@pytest.fixture
def workbook(tmp_path):
    target = tmp_path/'review.xlsx'
    create_workbook(target)
    return target

def mutate(path, sheet, cell, value):
    wb = load_workbook(path)
    wb[sheet][cell] = value
    wb.save(path)
    wb.close()

def test_schema_labels_ids_and_distribution(pilot):
    assert len(pilot) == 400
    assert len({r['id'] for r in pilot}) == 400
    assert set(pilot[0]) == set(COLUMNS)
    assert Counter(r['intent'] for r in pilot) == {label:20 for label in LABELS}
    assert Counter(r['dialect'] for r in pilot) == {'PS':320,'MSA':80}
    assert all(Counter(r['dialect'] for r in pilot if r['intent']==label) == {'PS':16,'MSA':4} for label in LABELS)
    assert all(r['source']=='synthetic' and r['reviewed']=='FALSE' and r['review_status']=='pending' and not r['reviewer'] for r in pilot)

def test_real_pilot_validation(pilot):
    result = validate(pilot, pilot=True)
    assert result['valid'] and not result['potential_pii']
    assert not result['exact_duplicates'] and not result['normalized_duplicates']
    assert result['near_duplicates']  # Known translated hearing question; flagged, not removed.
    assert result['group_count'] == 160
    assert sum(result['question_word_lengths']['histogram'].values()) == 400

@pytest.mark.parametrize('field,value,kind', [
    ('intent','UNKNOWN','invalid_intent'), ('dialect','EG','invalid_dialect'),
    ('source','web','invalid_source'), ('review_status','complete','invalid_review_status'),
    ('reviewed','yes','invalid_reviewed'), ('text','','missing_value'),
    ('text','English question?','non_arabic_text'), ('group_id','bad group!','invalid_group_id'),
    ('text','سؤال Привет','non_arabic_text'),
    ('review_status','approved','decision_requires_human_reviewer'),
    ('reviewer','reviewer_x','pending_review_inconsistent'),
])
def test_invalid_fields(pilot, field, value, kind):
    rows = [dict(pilot[0])]
    rows[0][field] = value
    result = validate(rows)
    assert not result['valid']
    assert kind in {e['kind'] for e in result['errors']}

def test_missing_schema(pilot):
    assert not validate(pilot[:1], columns=['id','text'])['valid']

def test_exact_and_normalized_conflicts(pilot):
    rows = [dict(pilot[0]),dict(pilot[0])]
    rows[1]['intent'] = LABELS[1]
    result = validate(rows)
    kinds = {e['kind'] for e in result['errors']}
    assert {'duplicate_id','exact_duplicate','normalized_duplicate','conflicting_labels','group_crosses_labels'} <= kinds
    rows[1].update(id='TEST-002', text=rows[0]['text'].replace('إ','ا').replace('؟',''))
    result = validate(rows)
    assert not result['exact_duplicates'] and result['normalized_duplicates']

def test_arabic_roundtrip_and_exclusive_writer(tmp_path, pilot):
    path = tmp_path/'arabic.csv'
    write_csv(path, pilot[:2])
    assert path.read_bytes().startswith(b'\xef\xbb\xbf')
    assert read_csv(path) == (pilot[:2], COLUMNS)
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        write_csv(path, [])
    assert path.read_bytes() == before

def test_groups_match_translations_and_are_not_intent_wide(pilot):
    assert pilot[0]['group_id'] == pilot[16]['group_id']
    for label in LABELS:
        groups = {r['group_id'] for r in pilot if r['intent']==label}
        assert len(groups) == 8

def test_pii_flags(pilot):
    rows = [dict(pilot[0], notes='contact@example.org 0591234567')]
    assert {'email','phone_or_identifier'} <= set(validate(rows)['potential_pii'][0]['flags'])

def test_challenge_separation_and_expected_routes(pilot):
    challenge, _ = read_csv(ROOT/'data/evaluation/challenge_questions_v0.1.csv')
    assert validate_challenge(challenge, pilot)['valid']
    assert len(challenge) == 100
    bad = copy.deepcopy(challenge)
    bad[0]['text'] = pilot[0]['text']
    assert not validate_challenge(bad, pilot)['valid']

def test_intent_definition_contract():
    intents = json.loads((ROOT/'config/intents.json').read_text(encoding='utf-8'))
    required = {'intent_id','intent_name','arabic_name','english_description','arabic_description','inclusion_rules','exclusion_rules','positive_examples','confusing_examples','commonly_confused_intents','response_type','expected_answer_options'}
    assert [r['intent_name'] for r in intents] == LABELS
    assert all(set(r)==required and all(r.values()) for r in intents)

def test_workbook_controls_and_formula_sources(workbook):
    wb = load_workbook(workbook)
    assert wb.sheetnames == SHEETS
    assert wb['Synthetic_All'].max_row == 401
    assert wb['Person_1_Review'].max_row == wb['Person_2_Review'].max_row == 201
    assert all(ws.sheet_view.rightToLeft and ws.freeze_panes and ws.auto_filter.ref for ws in wb)
    for name in ['Person_1_Review','Person_2_Review']:
        ws = wb[name]
        assert ws.data_validations.count == 2
        assert len(ws.conditional_formatting) > 0
        assert ws['A2'].protection.locked and not ws['I2'].protection.locked
    for name in ['Human_Collection_1','Human_Collection_2','Expert_Collection']:
        assert all(wb[name].cell(r,2).value is None for r in range(2,102))
        assert wb[name].data_validations.count == 5
    assert 'Person_1_Review' in wb['Statistics']['B3'].value
    assert 'Synthetic_All' not in wb['Statistics']['B3'].value
    assert wb['Statistics']['B7'].value == '=IF(B2=0,0,SUM(B3:B5)/B2)'
    wb.close()
    with pytest.raises(FileExistsError):
        create_workbook(workbook)

def test_dry_run_creates_nothing_and_preserves_originals(workbook, tmp_path):
    hashes = [hashlib.sha256(p.read_bytes()).hexdigest() for p in [DATA,workbook]]
    target = tmp_path/'not-created'
    result = import_reviews(workbook, output_dir=target, dry_run=True)
    assert result['approved']==0 and result['pending']==400
    assert not target.exists()
    assert hashes == [hashlib.sha256(p.read_bytes()).hexdigest() for p in [DATA,workbook]]

@pytest.mark.parametrize('sheet,cell,value', [
    ('Person_1_Review','B2','نص تم تغييره؟'),
    ('Person_1_Review','C2','PAIN_LOCATION'),
    ('Person_1_Review','E2','human'),
    ('Person_1_Review','F2','CHANGED-GROUP'),
    ('Person_1_Review','A3','F-SYN-0001'),
    ('Person_1_Review','I2','approved'),
    ('Synthetic_All','B2','تعديل المرجع؟'),
    ('Person_2_Review','J2','=1+1'),
])
def test_unauthorized_or_inconsistent_review_rejected(workbook, sheet, cell, value, tmp_path):
    mutate(workbook,sheet,cell,value)
    target = tmp_path/'rejected-export'
    with pytest.raises(ValueError):
        import_reviews(workbook,output_dir=target)
    assert not target.exists()

def test_review_export_provenance_decisions_and_no_overwrite(workbook, tmp_path):
    original_bytes = DATA.read_bytes()
    wb = load_workbook(workbook)
    for row, status in [(2,'approved'),(3,'rejected'),(4,'needs_revision')]:
        ws = wb['Person_1_Review']
        ws.cell(row,7,'TRUE'); ws.cell(row,8,'TEST_REVIEWER')
        ws.cell(row,9,status); ws.cell(row,10,'Temporary simulated reviewer decision for testing only.')
    ws = wb['Human_Collection_2']
    # Disposable test fixture, not a claim of collected human data.
    values = ['F-H2-0001','ما الذي ترغب بطلبه من الفريق الآن؟','GENERAL_NEEDS','MSA','human','TEST-HUMAN-GROUP','FALSE','','pending','TEST FIXTURE ONLY; not collected human data.']
    for column, value in enumerate(values,1):
        ws.cell(2,column,value)
    wb.save(workbook); wb.close()
    before = workbook.read_bytes()
    output = tmp_path/'versioned-output'
    summary = import_reviews(workbook,output_dir=output)
    assert summary['approved']==1 and summary['human_or_expert_rows']==1
    approved, _ = read_csv(output/'approved.csv')
    assert len(approved)==1 and approved[0]['source']=='synthetic'
    assert approved[0]['id']=='F-SYN-0001'
    assert len(read_csv(output/'rejected.csv')[0])==1
    assert len(read_csv(output/'needs_revision.csv')[0])==1
    assert read_csv(output/'human_expert_collected.csv')[0][0]['source']=='human'
    assert json.loads((output/'validation.json').read_text(encoding='utf-8'))['valid']
    assert DATA.read_bytes()==original_bytes and workbook.read_bytes()==before
    with pytest.raises(FileExistsError):
        import_reviews(workbook,output_dir=output)

def test_human_wrong_assignment_or_source_rejected(workbook):
    wb = load_workbook(workbook)
    values = ['F-H1-0001','سؤال عربي للاختبار فقط؟','WATER_REQUEST','PS','synthetic','TEST-GROUP','FALSE','','pending','TEST ONLY']
    for column,value in enumerate(values,1):
        wb['Human_Collection_1'].cell(2,column,value)
    wb.save(workbook); wb.close()
    with pytest.raises(ValueError):
        import_reviews(workbook,dry_run=True)

def test_raw_templates_are_header_only():
    for name in ['person_1_questions','person_2_questions','expert_questions']:
        rows, header = read_csv(ROOT/f'data/raw/{name}.csv')
        assert not rows and header == COLUMNS

def test_delivered_workbook_native_cached_metrics():
    wb = load_workbook(WORKBOOK, data_only=True)
    stats = wb['Statistics']
    assert stats['B2'].value == 400
    assert stats['B3'].value == 0
    assert stats['B6'].value == 400
    assert stats['B8'].value == stats['B10'].value == stats['B11'].value == 0
    assert stats['B14'].value == 320 and stats['B15'].value == 80
    assert all(stats.cell(r,2).value == 20 for r in range(21,41))
    assert all(stats.cell(r,3).value == 0 for r in range(21,41))
    wb.close()

@pytest.mark.parametrize('sheet,identifier,source,intent', [
    ('Human_Collection_1','F-H1-0001','human','PAIN_PRESENCE'),
    ('Expert_Collection','F-EX-0001','expert','GENERAL_NEEDS'),
])
def test_simulated_approved_collection_provenance(workbook, tmp_path, sheet, identifier, source, intent):
    wb = load_workbook(workbook)
    values = [identifier,'سؤال عربي تجريبي لفحص الاستيراد فقط؟',intent,'MSA',source,'TEST-INDEPENDENT-001','TRUE','TEST_REVIEWER','approved','TEMPORARY TEST FIXTURE, NOT REAL HUMAN DATA']
    for column,value in enumerate(values,1):
        wb[sheet].cell(2,column,value)
    wb.save(workbook); wb.close()
    output=tmp_path/'collection-export'
    summary=import_reviews(workbook,output_dir=output)
    assert summary['approved']==1
    approved,_=read_csv(output/'approved.csv')
    assert len(approved)==1 and approved[0]['id']==identifier and approved[0]['source']==source
