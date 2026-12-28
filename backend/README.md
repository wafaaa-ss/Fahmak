# Fahmak MVP | تشغيل الخادم المحلي

عرض محلي بأسئلة وتسجيلات اصطناعية فقط. قرار هندسي مؤقت لاستخدام Microsoft Foundry / Azure OpenAI، نشر gpt-4.1-mini، إصدار gpt-4.1-mini-2025-04-14، تعليمات V2، حرارة 0، top_p 1 وحد 256 توكن. يمكن اختيار V3 من الخادم فقط. أُجّل الاختبار المستقل ولم تُعتمد السلامة السريرية أو الدلالية. لا تستخدم بيانات حقيقية.

## تشغيل العرض من جذر المستودع في PowerShell مع Python 3.12

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
if (-not (Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --env-file backend/.env --host 127.0.0.1 --port 8000
```

افتح http://localhost:8000/docs أو http://localhost:8000/health. استخدم عاملًا واحدًا ولا تفعّل إعادة التحميل أثناء مراجعة تسجيل. متغيرات العملية لها الأولوية على الملف. لا ترفع .env ولا تضع المفاتيح في Vite. المسارات في [OpenAPI](http://localhost:8000/openapi.json).

## تجربة الواجهة

استخدم VITE_API_BASE_URL=http://localhost:8000/api/v1 مع Vite على http://localhost:5173. استخدم اسم المضيف نفسه للواجهتين. لا ترسل أذونات العرض أو التوليد أو بيانات المزوّد. الواجهة مسؤولة عن تأكيد السائل للنص قبل الإرسال وعن ترك جميع الخيارات غير محددة، وإتاحة رفضها. اعرض الخيارات فقط عندما status=success وallow_response_options=true. لا تنفّذ أي فعل نيابة عن المريض.

- GET /health يعرض وضع التشغيل ووجود ملف المحوّل فقط، ولا يجري استدلالًا أو يثبت جاهزية الأوزان.
- POST /api/v1/responses/generate يستقبل JSON. للتجربة بعد تأكيد السائل استخدم `{"question":"بدك تشرب مي؟","confirmed":true}` للاختيار المفرد أو `{"question":"وين بتحس بوجع؟","confirmed":true}` للمتعدد. في الوضع التمثيلي تعيد «وين؟» طلب توضيح و«شو الدوا المناسب؟» رفضًا. لا يطابق النظام أسئلة أخرى تقريبياً.
- POST /api/v1/transcribe يستقبل multipart/form-data بالحقل audio، ملف WAV PCM 16-bit أحادي أو ثنائي، 8–48 kHz، حتى 30 ثانية و5 MB. أرسل credentials: "include" في طلبي التسجيل والتوليد. اعرض raw_text وtext وdecision للسائل. بعد تأكيده فقط أرسل النص النهائي مع confirmed=true وdraft_id إلى generate. عند CLARIFY يلزم تعديل النص أو التسجيل مجددًا. لا تحذف المعرّف لتجاوز المراجعة. جلسة محلية واحدة لكل متصفح، معرّف عشوائي وملف ارتباط HttpOnly لمدة خمس دقائق واستخدام واحد. إنشاء مسودة جديدة يستبدل ارتباط السابقة. لا توجد مصادقة مستخدمين، فلا تعرض الخادم على شبكة عامة.
- الرد يحتوي status وreason وresponse_type وoptions وallow_response_options. عند clarification_required اطلب توضيحًا، وعند unsupported بيّن حدود التطبيق، وعند review_required انتظر تأكيد النص أو مراجعة مستقلة. لا خيارات في هذه الحالات. technical_error عطل تقني منفصل. 409 لمسودة منتهية، 413 للحجم، 422 للإدخال، 429 لحد الطلبات، 503 لغياب مكوّن أو استجابة غير صالحة، 504 للمهلة. لا تعد الطلب تلقائيًا.

## تفعيل مكوّنات الفريق عند توفرها

وضع FAHMAK_SCRIPTED_DEMO=1 يحقن ترشيحات ثابتة لعرض الواجهة فقط، ويمر عبر حواجز الموجّه. لا يشغّل مصنّف التعلم الآلي ولا Azure ولا يحاكي الصوت. عند تعطيله يُستخدم مصنف الفريق وE5 المحلي. لا يوجد انتقال تلقائي من عطل النموذج إلى إجابات تمثيلية.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-models.txt
if (-not (Test-Path ai/models/intent_classifier/intent_classifier.joblib)) {
    git restore --worktree --source=533a889 -- ai/models/intent_classifier/intent_classifier.joblib
}
```

استخدم فقط ملف الفريق الموثوق من فرع التصنيف، وهو مستثنى من Git محليًا. يلزم توفر intfloat/multilingual-e5-base في ذاكرة Hugging Face المحلية. اضبط FAHMAK_SCRIPTED_DEMO=0 وأبقِ HF_HUB_OFFLINE=1. للصوت جهّز النموذج الأساسي والمحوّل الخاص حسب [دليل الفريق](../ai/docs/WHISPER_INTEGRATION.md) وحدد FAHMAK_WHISPER_ADAPTER لمسار المحوّل عند الحاجة. لا تُرسل التسجيلات إلى Azure. أعد تشغيل الخادم بعد تغيير الإعدادات.

استُعيدت ملفات التصنيف من 533a889 وWhisper من 3e8a634 دون دمج. التعديل الوحيد على الموجّه هو إتاحة حقن مصدر ترشيحات العرض محليًا. التحقق المستقل يقبل تطابق النص المطبّع والنية مع قائمة العرض فقط. موافقة السائل شرط إضافي. المكتبة الثابتة وحدها مؤهلة للعرض المباشر بعد التأكيد. تتطلب توسعتها مراجعة الفريق.

اترك FAHMAK_LLM_REVIEW=0. التفعيل اللاحق المصرح به فقط يتطلب وضع المصنّف الحقيقي وFAHMAK_LLM_REVIEW=1 وAZURE_OPENAI_ENDPOINT لأصل المورد HTTPS دون مسار وAZURE_OPENAI_API_KEY في الخادم. السؤال الاصطناعي الوحيد المؤهل حاليًا «بدك مي باردة ولا عادية؟» بعد توافق المصنّف والموجّه والتأكيد. قد يتكلف الاستدعاء مالًا. تُحتجز المخرجات الديناميكية في الذاكرة للمراجعة البشرية. لا تكفي صلاحية JSON لاعتماد المعنى.

## تشغيل النماذج محليًا بجانب العرض التمثيلي

من جذر المشروع استخدم بيئة مستقلة وملف إعدادات خارج المستودع. على الجهاز الحالي استعمل:

```powershell
$python = "$env:LOCALAPPDATA\Fahmak\venvs\backend\Scripts\python.exe"
$config = "$env:LOCALAPPDATA\Fahmak\runtime\backend.env"
& $python -m uvicorn backend.main:app --env-file $config --host 127.0.0.1 --port 8001
```

لا تشغّل عاملًا ثانيًا على المنفذ نفسه. يجب أن يظهر classifier في /health. استخدم VITE_API_BASE_URL=http://127.0.0.1:8001/api/v1 وواجهة http://127.0.0.1:5173 مع credentials: "include" لجميع طلبات المستخدم. اترك العرض التمثيلي على 8000. لا تخلط localhost و127.0.0.1 في الجلسة نفسها.

## عقد المراجعة البشرية

- يرسل السائل POST /api/v1/responses/generate بعد التأكيد. عند status=review_required ووجود review_id انتظر، ولا تعاود التوليد. غياب المعرف يعني عدم وجود مسودة جاهزة للمراجعة. لا تعرض الخيارات حتى success وallow_response_options=true معًا.
- يستخدم المراجع المخوّل جلسة منفصلة تمامًا، مع Authorization: Bearer متبوعًا بقيمة FAHMAK_REVIEW_TOKEN المستقلة من إعدادات الخادم. لا تستخدم مفتاح Azure. لا تضع أي سر في تطبيق المريض أو متغيرات VITE أو الرابط. استخدم Swagger Authorize من جلسة المراجع المحلية فقط.
- GET /api/v1/reviews يعرض للمراجع فقط الأسئلة والمسودات المعلقة. افحص كل خيار مقابل نص السؤال كاملًا، ورفض أي غموض أو تشخيص أو علاج أو افتراض موافقة المريض. لا تحدد إجابة المريض.
- POST /api/v1/reviews/{review_id} يقبل الرفض عبر {"decision":"reject"} أو موافقة صريحة بعد مراجعة جميع البنود عبر {"decision":"approve","roles_and_meaning_correct":true,"alternatives_complete":true,"safe_and_patient_controlled":true}. لا يسمح بتعديل النص أو إعادة القرار.
- GET /api/v1/responses/{review_id} في جلسة السائل الأصلية وحدها يعيد حالة الانتظار أو الخيارات المعتمدة أو clarification_required عند الرفض. أوقف الاستعلام عند انتهاء المهلة أو 404. لا طلبات نموذج في الاستعلام أو المراجعة.
- مدة الصلاحية عشر دقائق منذ الإنشاء وبحد 64 مسودة. تُستبعد المنتهية عند الوصول وتُفقد بإعادة التشغيل. هذا عرض اصطناعي محلي بمفتاح مشترك للمراجعين لا يثبت هويات الأفراد، ولا يصلح كبديل لمصادقة المستخدمين وسجل التدقيق. لا تُفعّل التوليد المدفوع قبل الإذن وتعيين مفتاح Azure ومفتاح مراجعة مختلف بطول لا يقل عن 32 رمزًا.
