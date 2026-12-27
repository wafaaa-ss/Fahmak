"""Materialize manually authored pilot questions and empty collection templates.

Never generates text by templates; existing outputs are checked, never overwritten.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.dataset import ROOT, LABELS, COLUMNS, CHALLENGE_COLUMNS, read_csv, write_csv

# name, descriptions, inclusion, exclusion, confusions, response type, options
DEFINITIONS = [
('وجود الألم', 'Whether pain is present', 'السؤال عن وجود الألم أو غيابه، ولو ارتبط بحركة أو وقت.', 'وجود ألم الآن أو في سياق محدد؛ لا يطلب موضعًا أو مقدارًا.', 'ذكر الألم وحده لا يكفي إذا كان المطلوب مكانه أو قوته.', ['PAIN_LOCATION','PAIN_INTENSITY'], 'yes_no', ['نعم','لا']),
('مكان الألم', 'Location or spatial spread of pain', 'تحديد موضع الألم أو جهته أو امتداده في الجسم.', 'أين، أي جهة، الإشارة إلى مكان، موضع بداية الانتشار.', 'من متى بداية الألم زمنيًا هو PAIN_DURATION؛ وجوده فقط PAIN_PRESENCE.', ['PAIN_PRESENCE','PAIN_DURATION'], 'body_map', ['تحديد موضع على صورة الجسم','عدة مواضع']),
('شدة الألم', 'Current or specified pain intensity', 'مقدار قوة الألم أو درجة تحمله، دون مقارنة تغيره.', 'درجة رقمية، خفيف أو شديد، مستوى التحمل، أعلى شدة في فترة.', 'خف أم زاد مقارنة بوقت أو نشاط هو PAIN_CHANGE.', ['PAIN_CHANGE','PAIN_PRESENCE'], 'intensity', ['خفيف','متوسط','شديد','اختيار درجة من صفر إلى عشرة']),
('مدة الألم', 'Onset, duration or temporal pattern of pain', 'متى بدأ الألم وكم يستمر وهل هو متقطع.', 'وقت البداية، مدة النوبة، الاستمرار والتقطع، دون مقارنة الشدة.', 'التحسن والتفاقم عبر الزمن PAIN_CHANGE؛ من وين بداية الألم مكانيًا PAIN_LOCATION.', ['PAIN_CHANGE','PAIN_LOCATION'], 'duration', ['منذ قليل','منذ ساعات','منذ أيام','يأتي ويذهب','تحديد وقت آخر']),
('تغير الألم', 'Improvement, worsening or stability of pain', 'مقارنة الألم بحالته السابقة أو تغيره مع وضع أو نشاط.', 'خف، زاد، بقي كما كان، عوامل تغير الشدة؛ المقارنة قد تكون ضمنية.', 'وقت البداية دون مقارنة PAIN_DURATION؛ الشدة المطلقة PAIN_INTENSITY.', ['PAIN_DURATION','PAIN_INTENSITY'], 'change', ['أخف','أشد','كما هو']),
('وجود الغثيان', 'Presence of nausea or urge to vomit', 'وجود الغثيان أو لعية النفس أو الرغبة في التقيؤ.', 'الإحساس بالرغبة في الترجيع ولو ارتبط برائحة أو جلوس.', 'الدوخة أو دوران الغرفة وحدهما DIZZINESS_PRESENCE؛ لا تشخّص سبب الغثيان.', ['DIZZINESS_PRESENCE','FOOD_REQUEST'], 'yes_no', ['نعم','لا']),
('وجود الدوخة', 'Presence of dizziness or spinning sensation', 'الدوخة والدوار ودوران المكان أو خفة الرأس الموصوفة كدوخة.', 'السؤال عن الدوخة في الراحة أو بعد الوقوف أو حركة الرأس.', 'الرغبة بالترجيع وحدها NAUSEA_PRESENCE؛ فقد السمع موضوع OTHER.', ['NAUSEA_PRESENCE','OTHER'], 'yes_no', ['نعم','لا']),
('صعوبة التنفس', 'Presence of breathing difficulty', 'وجود ضيق نفس أو صعوبة أو جهد في التنفس.', 'سهولة التنفس، كفاية الهواء، الجهد لإدخال النفس أو إخراجه.', 'ألم مع النفس مع سؤال عن وجود الألم PAIN_PRESENCE؛ لا تستنتج مرضًا.', ['PAIN_PRESENCE','OTHER'], 'yes_no', ['نعم','لا']),
('الإحساس بالحرارة', 'Subjective feeling of cold, warmth or heat', 'إحساس المريض بالبرد أو الحر أو ملاءمة حرارة الغرفة.', 'بردان، حران، دفء، سخونة محسوسة؛ حرارة ذاتية وليست قياسًا.', 'الراحة العامة COMFORT_CHECK؛ طلب فتح الشباك دون ذكر الشعور OTHER.', ['COMFORT_CHECK','OTHER'], 'temperature', ['برد','حر','مناسب']),
('الراحة الجسدية', 'Physical comfort in the current setup', 'مدى الراحة الجسدية في الوضع الحالي دون طلب تغييره.', 'هل القعدة أو السرير أو المخدة أو الغطاء مريح؛ إزعاج جسدي عام.', 'هل تريد تغيير وضعك POSITION_CHANGE؛ برد أو حر صريح TEMPERATURE_FEELING؛ الشعور النفسي EMOTIONAL_STATE.', ['POSITION_CHANGE','TEMPERATURE_FEELING','EMOTIONAL_STATE'], 'comfort', ['مرتاح','غير مرتاح']),
('الرغبة بالشرب', 'Desire for water or another drink', 'سؤال مقدم الرعاية عن رغبة المريض بالشرب.', 'عرض الماء أو الشراب، العطش المقترن بالرغبة، كمية أو توقيت الشرب.', 'الجوع FOOD_REQUEST؛ لا يعني تأكيد الرغبة السماح الطبي بالشرب.', ['FOOD_REQUEST','GENERAL_NEEDS'], 'yes_no', ['نعم','لا','لاحقًا']),
('الرغبة بالأكل', 'Desire for food', 'سؤال عن الرغبة بالطعام أو وجبة أو الاستمرار في الأكل.', 'عرض الطعام، الجوع المقترن بالرغبة، وجبة خفيفة أو توقيت الأكل.', 'الشراب WATER_REQUEST؛ الغثيان NAUSEA_PRESENCE؛ الرغبة ليست إذنًا بالتغذية.', ['WATER_REQUEST','NAUSEA_PRESENCE'], 'yes_no', ['نعم','لا','لاحقًا']),
('الحاجة للحمام', 'Need to use the toilet', 'حاجة للحمام أو التبول أو التبرز أو مساعدة للوصول إليه.', 'الهدف الأساسي استخدام الحمام بما فيه كرسي الحمام.', 'مجرد تغيير وضع الجسم POSITION_CHANGE؛ تفاصيل الأعراض البولية خارج النطاق OTHER.', ['POSITION_CHANGE','OTHER'], 'yes_no', ['نعم','لا','أحتاج مساعدة']),
('الرغبة بالنوم', 'Desire to sleep or nap', 'الرغبة بالنوم أو غفوة أو استكمال النوم.', 'نعاس مع رغبة بالنوم أو توقيت النوم أو تأجيل الحديث للنوم.', 'مدى راحة السرير COMFORT_CHECK؛ تاريخ اضطرابات النوم OTHER.', ['COMFORT_CHECK','OTHER'], 'yes_no', ['نعم','لا','لاحقًا']),
('تغيير الوضعية', 'Desire for a different body position', 'الرغبة بتعديل وضع الجسم أو أحد أطرافه أو رفع رأس السرير.', 'التحول بين جلوس واستلقاء، التقلب، تعديل مكان الطرف.', 'الراحة في الوضع الحالي COMFORT_CHECK؛ نقل غرض خارجي OTHER؛ الذهاب للحمام TOILET_REQUEST.', ['COMFORT_CHECK','TOILET_REQUEST','OTHER'], 'position', ['نعم','لا','تحديد الوضعية المطلوبة']),
('التواصل مع الأهل', 'Desire to contact or have family present', 'الاتصال أو الرسائل أو الزيارة أو حضور أحد أفراد العائلة.', 'الرغبة في التواصل، اختيار قريب، ترتيب مكالمة أو حضور.', 'تاريخ مرضي للعائلة OTHER؛ إحساس الوحدة دون طلب تواصل EMOTIONAL_STATE.', ['EMOTIONAL_STATE','OTHER'], 'family_contact', ['نعم','لا','تحديد قريب أو طريقة تواصل']),
('الحالة العاطفية', 'Current emotional state', 'الحالة النفسية والمشاعر مثل الخوف والقلق والحزن والطمأنينة.', 'المزاج والشعور بالأمان أو الوحدة أو الإحباط، دون تشخيص نفسي.', 'الراحة الجسدية COMFORT_CHECK؛ طلب الاتصال بالأهل CONTACT_FAMILY.', ['COMFORT_CHECK','CONTACT_FAMILY'], 'emotion', ['خوف','قلق','حزن','طمأنينة','غضب','شعور آخر']),
('فهم الشرح', 'Understanding of a question or explanation', 'هل فهم المريض الكلام أو السؤال أو التعليمات.', 'وضوح المعنى، إعادة الشرح للتوضيح، فهم طريقة استخدام.', 'سماع الصوت أو رؤية الرموز دون فهم OTHER؛ لا تستنتج الفهم من الموافقة.', ['OTHER','GENERAL_NEEDS'], 'understanding', ['فهمت','لم أفهم','أعد الشرح']),
('احتياجات عامة', 'Open-ended request for patient needs', 'دعوة مفتوحة ليعبّر المريض عن احتياجاته دون تحديد موضوع.', 'شو محتاج، كيف أساعدك، هل لديك أي طلب آخر.', 'سؤال محدد غير مدعوم OTHER؛ احتياج محدد له فئة يصنّف فيها.', ['OTHER','WATER_REQUEST'], 'open_needs', ['تحديد احتياج','لا أحتاج شيئًا الآن']),
('موضوع آخر', 'Meaningful healthcare communication outside supported topics', 'أسئلة تواصل ذات معنى عن موضوع محدد خارج الفئات التسع عشرة.', 'الإضاءة، الأصوات، الرؤية، السمع، الخصوصية، الوصول للأجهزة، أشياء شخصية عامة دون هوية.', 'ليس فئة لكل الغموض أو الأخطاء أو سؤال متعدد النوايا؛ GENERAL_NEEDS دعوة مفتوحة غير محددة.', ['GENERAL_NEEDS','UNDERSTANDING','COMFORT_CHECK'], 'clarification', ['توضيح السؤال أو عرض خيارات مؤكدة بعد مراجعتها']),
]

def blocks(path):
    result, key = {}, None
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'):
            continue
        if line.startswith('['):
            key = line[1:-1]
            if key in result:
                raise ValueError('Repeated block ' + key)
            result[key] = []
        else:
            result[key].append(line.split('|'))
    return result

def ensure_csv(path, rows, columns=COLUMNS):
    if path.exists():
        old, old_columns = read_csv(path)
        if old != rows or old_columns != columns:
            raise FileExistsError(f'Refusing to replace existing data: {path}')
    else:
        write_csv(path, rows, columns)

def main():
    authored = blocks(ROOT / 'config/pilot_questions_v0.1.txt')
    if list(authored) != LABELS or any(len(v) != 20 for v in authored.values()):
        raise ValueError('Expected exactly 20 manually authored examples per approved label')
    rows, intents = [], []
    for number, (label, definition) in enumerate(zip(LABELS, DEFINITIONS), 1):
        for j, (family, text) in enumerate(authored[label]):
            rows.append(dict(zip(COLUMNS, [f'F-SYN-{len(rows)+1:04}', text, label, 'PS' if j < 16 else 'MSA', 'synthetic', f'SYN-{number:02}-F{int(family):02}', 'FALSE', '', 'pending', 'AI-authored pilot; human review pending.'])))
        arabic_name, desc, ardesc, inclusion, exclusion, confusions, response_type, options = definition
        intents.append({'intent_id': f'{number:02}', 'intent_name': label, 'arabic_name': arabic_name,
                        'english_description': desc, 'arabic_description': ardesc,
                        'inclusion_rules': [inclusion], 'exclusion_rules': [exclusion, 'افصل الأسئلة متعددة النوايا ولا تجبرها على فئة واحدة.'],
                        'positive_examples': [entry[1] for entry in authored[label][:3]],
                        'confusing_examples': [{'text': authored[other][0][1], 'correct_intent': other, 'reason': 'المطلوب مختلف؛ طبّق حدود الإدراج والاستبعاد للفئتين.'} for other in confusions],
                        'commonly_confused_intents': confusions, 'response_type': response_type,
                        'expected_answer_options': options + ['لا أعرف','لا أستطيع الإجابة','إجابة أخرى']})
    ensure_csv(ROOT/'data/synthetic/fahmak_synthetic_v0.1.csv', rows)
    target = ROOT/'config/intents.json'
    content = json.dumps(intents, ensure_ascii=False, indent=2) + '\n'
    if target.exists() and target.read_text(encoding='utf-8') != content:
        raise FileExistsError('Refusing to replace intent definitions')
    if not target.exists():
        target.write_text(content, encoding='utf-8')
    behaviors = {
        'compound': 'افصل المقاصد واسأل سؤالًا واحدًا في كل مرة؛ لا تختَر جوابًا نيابة عن المريض.',
        'unsupported': 'اعرض مسار LLM مقيدًا لصياغة سؤال وخيارات فقط، مع تأكيد المريض؛ لا تشخيص أو علاج أو تنفيذ إجراء.',
        'ambiguous': 'اطلب تحديد المرجع والمعنى دون تخمين أو افتراض جواب.',
        'negated': 'حافظ على نفي السؤال وحدد نوعه فقط؛ وضّح خيارات النفي والإثبات وأكّد معنى اختيار المريض.',
        'asr_error': 'اعرض النص المحتمل للتصحيح واطلب تأكيد السؤال قبل التصنيف؛ لا تعتمد على التخمين.',
    }
    challenge = []
    for category, entries in blocks(ROOT/'config/challenge_questions_v0.1.txt').items():
        for route, labels, text in entries:
            challenge.append(dict(zip(CHALLENGE_COLUMNS, [f'F-CH-{len(challenge)+1:04}', text, category, json.dumps(labels.split(',') if labels != '-' else []), route, behaviors[category], 'synthetic', 'pending', 'Simulated ASR error; not an actual Whisper transcript.' if category == 'asr_error' else 'Synthetic challenge; route is a proposed policy, not an implemented model result.'])))
    ensure_csv(ROOT/'data/evaluation/challenge_questions_v0.1.csv', challenge, CHALLENGE_COLUMNS)
    for name in ['person_1_questions','person_2_questions','expert_questions']:
        path = ROOT/f'data/raw/{name}.csv'
        if not path.exists():
            write_csv(path, [])
        else:
            _, header = read_csv(path)
            if header != COLUMNS:
                raise ValueError(f'Existing human file has unexpected header: {path}')
    print(f'Pilot: {len(rows)}; challenge: {len(challenge)}. Existing raw files preserved.')

if __name__ == '__main__':
    main()
