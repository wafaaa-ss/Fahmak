# تقرير فحص البيانات v0.1

- اجتياز الفحص البنيوي: True
- عدد الأسئلة: 400
- توزيع اللهجات: {'PS': 320, 'MSA': 80}
- المصادر: {'synthetic': 400}
- حالة المراجعة: {'pending': 400}
- عدد المجموعات: 160
- مجموعات التكرار الحرفي: 0
- مجموعات التكرار بعد التطبيع: 0
- أزواج التشابه المحتمل: 1 عند حد 0.82
- مؤشرات PII الآلية: 0
- عدد الكلمات: {'min': 2, 'max': 9, 'mean': 5.01, 'median': 5.0, 'histogram': {2: 8, 3: 48, 4: 87, 5: 117, 6: 81, 7: 47, 8: 11, 9: 1}}
- التحدي: {'valid': True, 'total': 100, 'distribution': {'compound': 25, 'unsupported': 25, 'ambiguous': 20, 'negated': 15, 'asr_error': 15}, 'errors': []}

الاجتياز البنيوي لا يثبت صحة طبية أو لغوية. الكاشف لا يفهم المعنى ولا يضمن اكتشاف كل المعلومات الشخصية أو التسرب الدلالي.

| Intent | Count | PS | MSA |
|---|---:|---:|---:|
| PAIN_PRESENCE | 20 | 16 | 4 |
| PAIN_LOCATION | 20 | 16 | 4 |
| PAIN_INTENSITY | 20 | 16 | 4 |
| PAIN_DURATION | 20 | 16 | 4 |
| PAIN_CHANGE | 20 | 16 | 4 |
| NAUSEA_PRESENCE | 20 | 16 | 4 |
| DIZZINESS_PRESENCE | 20 | 16 | 4 |
| BREATHING_DIFFICULTY | 20 | 16 | 4 |
| TEMPERATURE_FEELING | 20 | 16 | 4 |
| COMFORT_CHECK | 20 | 16 | 4 |
| WATER_REQUEST | 20 | 16 | 4 |
| FOOD_REQUEST | 20 | 16 | 4 |
| TOILET_REQUEST | 20 | 16 | 4 |
| SLEEP_REQUEST | 20 | 16 | 4 |
| POSITION_CHANGE | 20 | 16 | 4 |
| CONTACT_FAMILY | 20 | 16 | 4 |
| EMOTIONAL_STATE | 20 | 16 | 4 |
| UNDERSTANDING | 20 | 16 | 4 |
| GENERAL_NEEDS | 20 | 16 | 4 |
| OTHER | 20 | 16 | 4 |

## أخطاء
```json
[]
```

## تشابه يحتاج مراجعة بشرية

| Sample IDs | Cosine | Same group |
|---|---:|---|
| F-SYN-0387 / F-SYN-0400 | 0.8336 | True |
