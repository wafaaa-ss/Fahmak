"""CLI validation, reporting measured statistics without mutating source data."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.dataset import ROOT, read_csv, validate, validate_challenge

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dataset', type=Path, default=ROOT/'data/synthetic/fahmak_synthetic_v0.1.csv')
    parser.add_argument('--generic', action='store_true', help='Disable exact pilot counts and provenance constraints')
    args = parser.parse_args()
    rows, columns = read_csv(args.dataset)
    result = validate(rows, columns, pilot=not args.generic)
    challenge, _ = read_csv(ROOT/'data/evaluation/challenge_questions_v0.1.csv')
    result['challenge'] = validate_challenge(challenge, rows)
    result['valid'] = result['valid'] and result['challenge']['valid']
    report = ROOT/'reports/metrics/dataset_validation_v0.1.json'
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    lines = ['# تقرير فحص البيانات v0.1', '', f"- اجتياز الفحص البنيوي: {result['valid']}",
             f"- عدد الأسئلة: {result['total']}", f"- توزيع اللهجات: {result['dialect_distribution']}",
             f"- المصادر: {result['source_distribution']}", f"- حالة المراجعة: {result['review_distribution']}",
             f"- عدد المجموعات: {result['group_count']}", f"- مجموعات التكرار الحرفي: {len(result['exact_duplicates'])}",
             f"- مجموعات التكرار بعد التطبيع: {len(result['normalized_duplicates'])}",
             f"- أزواج التشابه المحتمل: {len(result['near_duplicates'])} عند حد {result['near_duplicate_threshold']}",
             f"- مؤشرات PII الآلية: {len(result['potential_pii'])}", f"- عدد الكلمات: {result['question_word_lengths']}",
             f"- التحدي: {result['challenge']}", '',
             'الاجتياز البنيوي لا يثبت صحة طبية أو لغوية. الكاشف لا يفهم المعنى ولا يضمن اكتشاف كل المعلومات الشخصية أو التسرب الدلالي.', '',
             '| Intent | Count | PS | MSA |', '|---|---:|---:|---:|']
    for intent, count in result['intent_distribution'].items():
        dialects = result['dialect_by_intent'][intent]
        lines.append(f"| {intent} | {count} | {dialects.get('PS',0)} | {dialects.get('MSA',0)} |")
    lines += ['', '## أخطاء', '```json', json.dumps(result['errors'], ensure_ascii=False, indent=2), '```', '',
              '## تشابه يحتاج مراجعة بشرية', '', '| Sample IDs | Cosine | Same group |', '|---|---:|---|']
    for pair in result['near_duplicates']:
        lines.append(f"| {' / '.join(pair['ids'])} | {pair['score']} | {pair['same_group']} |")
    (ROOT/'reports/dataset_validation_v0.1.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    print(json.dumps({k: result[k] for k in ['valid','total','errors','warnings','dialect_distribution','question_word_lengths','challenge']}, ensure_ascii=True, indent=2))
    print('Near duplicate pairs:', len(result['near_duplicates']))
    return 0 if result['valid'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
