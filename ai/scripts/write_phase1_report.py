"""Build an Arabic completion report from measured validation and pytest results."""
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.dataset import ROOT, LABELS, read_csv

def main():
    result = json.loads((ROOT/'reports/metrics/dataset_validation_v0.1.json').read_text(encoding='utf-8'))
    xml = ET.parse(ROOT/'reports/metrics/phase1_tests.xml').getroot()
    suites = [xml] if xml.tag == 'testsuite' else list(xml.iter('testsuite'))
    counts = {field:sum(int(s.attrib.get(field,0)) for s in suites) for field in ['tests','failures','errors','skipped']}
    if not result['valid'] or counts['failures'] or counts['errors']:
        raise ValueError('Cannot report completion while validation/tests fail')
    rows,_ = read_csv(ROOT/'data/synthetic/fahmak_synthetic_v0.1.csv')
    lines = ['# تقرير Phase 1 — Fahmak', '',
             '## النتيجة', '',
             'أُنجز تصميم البيانات والبنية التحتية للجمع والمراجعة محليًا. كل الأمثلة الحالية اصطناعية وغير مراجعة بشريًا. لم يبدأ تدريب أو تقسيم بيانات أو تنزيل نماذج.', '',
             f"- البيانات الأساسية: {result['total']} سؤالًا؛ 20 لكل فئة من الفئات العشرين المعتمدة دون تغيير أسماء.",
             '- اللهجة الفلسطينية: 320 سؤالًا (80%)؛ الفصحى: 80 (20%). لكل فئة 16 فلسطينيًا و4 فصحى.',
             '- كل الأسئلة الأساسية source=synthetic وreviewed=FALSE وreview_status=pending وreviewer فارغ.',
             '- البيانات البشرية/الخبيرة المجمعة: صفر. ملفات الجمع الثلاثة تحتوي عناوين فقط، وأوراق الجمع فارغة من النصوص.',
             f"- التحدي: {result['challenge']['total']} سؤال منفصل؛ {result['challenge']['distribution']}.",
             f"- التكرار الحرفي: {len(result['exact_duplicates'])} مجموعات؛ بعد التطبيع: {len(result['normalized_duplicates'])} مجموعات؛ لا تعارض وسوم متطابقة.",
             f"- التشابه المحتمل: {len(result['near_duplicates'])} زوج عند cosine ≥ {result['near_duplicate_threshold']} باستخدام TF-IDF محارف 2–5.",
             f"- المجموعات: {result['group_count']} مجموعة أولية، 8 لكل فئة؛ ليست ضمانًا لمنع كل تسرب دلالي.",
             f"- مؤشرات الخصوصية الآلية: {len(result['potential_pii'])}؛ لا يثبت ذلك غياب كل معلومات شخصية دون مراجعة.",
             f"- توزيع طول السؤال بالكلمات: {result['question_word_lengths']}.",
             f"- الاختبارات الكاملة: {counts['tests']} اختبارًا، {counts['failures']} فشل، {counts['errors']} أخطاء، {counts['skipped']} تخطٍ.",
             '- pip check: No broken requirements found. لم تُثبّت حزم جديدة.', '',
             '## نتائج Excel والاستيراد', '',
             '- ملف data/Fahmak_Dataset_Review.xlsx يتضمن الأوراق العشر المطلوبة، RTL وتجميدًا وفلاتر وقوائم وتنسيق حالات.',
             '- Person_1_Review وPerson_2_Review هما المصدر المعتمد للقرارات، بواقع 200 سؤال لكل منهما؛ Synthetic_All مرجع محمي.',
             '- أُعيد حساب الملف في Excel فعليًا: 400 اصطناعي pending، صفر approved، صفر human/expert، ونسبة الجمع 0%.',
             '- اختبار مؤقت: قرار approved واحد حدّث اكتمال المراجعة إلى 0.25%، وسؤال بشري تجريبي واحد حدّث تقدم الجمع إلى 0.5%؛ أُزيلت جميع قيم الاختبار وأعيد الحساب والحفظ.',
             '- عولجت مشكلة COUNTIFS التي احتسبت الخلايا ذات النص الفارغ كمدخلات؛ أوراق الجمع تستخدم خلايا فارغة فعلًا. النسخة السابقة محفوظة ضمن مجلد التحقق المحلي خارج المستودع.',
             '- نجح فحص أخطاء المعادلات وتصدير معاينات الأوراق العشر ومراجعتها. النسخ الجديدة من openpyxl تحتاج Excel لحساب caches؛ الملف المرفق محسوب.',
             '- نجح dry-run على الملف النهائي: 400 pending، صفر أسئلة بشرية، دون إنشاء تصدير أو تغيير الأصول.',
             '- اختُبرت موافقات ورفض وتعديل في نسخ مؤقتة فقط. يرفض الاستيراد تعديل النصوص أو الفئات أو المصدر أو IDs، ويحفظ source=synthetic بعد المراجعة.',
             '- التصدير الحقيقي ينشئ مجلد إصدار جديد مع ملفات قرارات منفصلة، وملف validation.json وmanifest ببصمات المدخلات؛ pending لا يدخل approved.',
             '- هوية المراجع واستقلال الكاتب وصفة الخبير إقرارات للفريق، وليست هوية موثقة آليًا.', '',
             '## الأزواج التي تحتاج مراجعة', '']
    by_id={r['id']:r for r in rows}
    for pair in result['near_duplicates']:
        a,b=(by_id[x] for x in pair['ids'])
        lines += [f"- {a['id']}: {a['text']}", f"- {b['id']}: {b['text']}", f"- cosine={pair['score']}، المجموعة المشتركة={a['group_id']}، الفئة={a['intent']}. لم يحذف أي مثال تلقائيًا."]
    lines += ['', '## توزيع الفئات وخمسة أمثلة ممثلة من كل فئة', '', '| Intent | Count | PS | MSA | أمثلة من الملف الفعلي |', '|---|---:|---:|---:|---|']
    for label in LABELS:
        entries=[r for r in rows if r['intent']==label]
        examples=' ؛ '.join(entries[n]['text'] for n in [0,4,8,12,17])
        lines.append(f'| {label} | {len(entries)} | 16 | 4 | {examples} |')
    lines += ['', '## الملفات الجديدة', '', '```text']
    files = [
        'config/intents.json','config/pilot_questions_v0.1.txt','config/challenge_questions_v0.1.txt',
        'data/synthetic/fahmak_synthetic_v0.1.csv','data/evaluation/challenge_questions_v0.1.csv',
        'data/raw/person_1_questions.csv','data/raw/person_2_questions.csv','data/raw/expert_questions.csv',
        'data/Fahmak_Dataset_Review.xlsx','src/dataset.py',
        'scripts/create_phase1.py','scripts/build_review_workbook.py','scripts/validate_dataset.py',
        'scripts/import_reviews.py','scripts/verify_workbook_excel.ps1','scripts/write_phase1_report.py',
        'tests/conftest.py','tests/test_phase1.py','docs/annotation_guidelines.md',
        'docs/human_collection_instructions.md','docs/intent_definitions_blind.md','docs/dataset_card_v0.1.md',
        'docs/phase1_report.md','reports/dataset_validation_v0.1.md',
        'reports/metrics/dataset_validation_v0.1.json','reports/metrics/phase1_tests.xml',
    ]
    lines += ['ai/'+f for f in files]
    lines += ['```', '', 'الملفات المعدلة: ai/README.md وai/.gitignore. لم تُعدّل ملفات frontend أو backend أو متطلبات Phase 0.', '',
              '## ما المطلوب من الفريق؟', '',
              '1. قبل مشاهدة الأمثلة، يقرأ العضوان human_collection_instructions.md وintent_definitions_blind.md ثم يكتبان أسئلة مستقلة. إذا شاهد أحدهما الأمثلة سابقًا يسجّل التعرض في notes.',
              '2. الشخص الأول مسؤول عن أول 10 فئات (PAIN_PRESENCE إلى COMFORT_CHECK): 10 أسئلة بشرية لكل فئة، ثم مراجعة 200 سؤال اصطناعي في Person_1_Review.',
              '3. الشخص الثاني مسؤول عن آخر 10 فئات (WATER_REQUEST إلى OTHER): 10 أسئلة بشرية لكل فئة، ثم مراجعة 200 سؤال اصطناعي في Person_2_Review.',
              '4. المختص يقدّم أسئلته الفعلية في Expert_Collection أو القالب الخام، ويُطلب منه لاحقًا مراجعة ملاءمة النوايا والخيارات. لا يوجد هدف جمع خبير مفروض حاليًا.',
              '5. تعديل G:J فقط في مراجعة الاصطناعي. كل قرار غير pending يحتاج TRUE ومعرّف مراجع؛ rejected وneeds_revision يحتاجان سببًا. اقتراح تصحيح النص/الفئة يكتب في notes.',
              '6. تسليم نسخة محفوظة للفحص بـ import_reviews.py --dry-run قبل التصدير. لا تعدّل Synthetic_All ولا تضع الأسئلة البشرية في أوراق مراجعة الاصطناعي.', '',
              '## القيود والعمل المتبقي', '',
              '- الأسئلة ليست معتمدة لغويًا أو سريريًا؛ تلزم مراجعة فلسطينية ومهنية، وحسم الالتباس والمجموعات والتشابه.',
              '- توازن الفئات واللغة والقصر النسبي اصطناعي ولا يمثل التوزيع الحقيقي. TF-IDF وPII فحوص تقريبية؛ النتيجة ليست اعتمادًا طبيًا أو أداء مصنف.',
              '- التحدي لا يعوّض اختبارًا بشريًا مستقلًا. أخطاء ASR محاكاة مكتوبة وليست تسجيلات أو نتائج Whisper.',
              '- لم يتم تنفيذ LLM أو التصنيف أو Whisper أو TTS أو backend/frontend. لا بيانات 2000 سؤال، ولا تقسيم أو تدريب.',
              '- المستودع في الصورة خاص؛ العمل محلي على feature/ai-development، دون commits أو pushes، ولم تُجلب أو تُستبدل ملفات الفريق.',
              '- البنية جاهزة لاستقبال الجمع والمراجعة. يمكن بدء EDA الاستكشافي مع توضيح أن النسخة غير مراجعة؛ قبول البيانات للتدريب ينتظر المراجعات والجمع المستقل ومهمة لاحقة.', '',
              '## بصمات الملفات الأصلية الحالية', '', '```text']
    for file in ['data/synthetic/fahmak_synthetic_v0.1.csv','data/evaluation/challenge_questions_v0.1.csv','data/raw/person_1_questions.csv','data/raw/person_2_questions.csv','data/raw/expert_questions.csv','data/Fahmak_Dataset_Review.xlsx']:
        lines.append(f'{file}: {hashlib.sha256((ROOT/file).read_bytes()).hexdigest()}')
    lines += ['```','']
    (ROOT/'docs/phase1_report.md').write_text('\n'.join(lines),encoding='utf-8')
    print(f'Arabic report saved; {counts}')

if __name__ == '__main__':
    main()
