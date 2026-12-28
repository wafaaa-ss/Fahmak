# فاهمك | نسخة العرض المحلية

[تشغيل النسخة المدمجة مع التفريغ المباشر وNabra على GPU أو CPU](frontend/README.md)

[نتائج القبول وحدود العرض وخطوات إعادة الفحص](RELEASE_ACCEPTANCE.md)

للتواصل ببيانات اصطناعية فقط. يراجع السائل التفريغ ويختار المريض إجابته بنفسه. تتطلب خيارات GPT موافقة مراجع مستقل قبل عرضها. هذه النسخة غير معتمدة سريريًا.

## تجهيز جهاز Windows مرة واحدة

استخدم PowerShell وGit وPython 3.11 ‏64-bit وNode.js 24 مع npm ومتصفح يدعم الميكروفون. شغّل الأوامر من جذر المشروع. على جهاز العرض الحالي البيئات والملفات جاهزة، فتجاوز التثبيت.

```powershell
$base = "$env:LOCALAPPDATA\Fahmak"
py -3.11 -m venv "$base\venvs\backend"
$p = "$base\venvs\backend\Scripts\python.exe"
& $p -m pip install -r backend/requirements-models.txt
npm.cmd ci --prefix frontend
New-Item -ItemType Directory -Force "$base\runtime" | Out-Null
if (!(Test-Path "$base\runtime\backend.env")) { Copy-Item backend/.env.example "$base\runtime\backend.env" }
```

- اطلب من الفريق `intent_classifier.joblib` الموثوق وضعه في `ai/models/intent_classifier/`. استخدم scikit-learn 1.6.1. جهّز في مخزن Hugging Face المحلي نماذج `intfloat/multilingual-e5-base` و`oddadmix/whisper-large-v3-turbo-arabic-dialectal-v2` قبل التشغيل دون اتصال.
- اطلب أرشيف Fahmak V1 الخاص وشغّل `& $p -m ai.src.speech.install_adapter "$HOME\Downloads\fahmak_lora_pilot.zip"` أو اضبط `FAHMAK_WHISPER_ADAPTER` على مجلد المحوّل الكامل. يستخدم الصوت FFmpeg أو imageio-ffmpeg.
- احتفظ بملف `backend.env` محليًا خارج Git. للتوليد المصرح به فقط، اضبط `AZURE_OPENAI_ENDPOINT` و`AZURE_OPENAI_API_KEY` و`FAHMAK_REVIEW_TOKEN` مستقلًا بطول 32 محرفًا على الأقل، واضبط `FAHMAK_LLM_REVIEW` على 1 و`FAHMAK_AZURE_REQUEST_LIMIT` على الرصيد المتبقي المصرح به فقط في نافذة التشغيل. النشر `gpt-4.1-mini` والإصدار المتوقع `gpt-4.1-mini-2025-04-14`. لا تضع أسرارًا في Vite.

## التشغيل من نافذتين

ابدأ من جذر المشروع في كل نافذة. لا تكرر التشغيل إذا كان المنفذ مشغولًا. أوامر إعادة التشغيل تعطل التوليد المدفوع افتراضيًا.

```powershell
$base = "$env:LOCALAPPDATA\Fahmak"
$env:FAHMAK_SCRIPTED_DEMO="0"
$env:FAHMAK_LOW_MEMORY="0"
$env:FAHMAK_PRELOAD_SPEECH="1"
$env:HF_HUB_OFFLINE="1"
$env:FAHMAK_PROMPT="V2"
$env:FAHMAK_LLM_REVIEW="0"
$env:FAHMAK_AZURE_REQUEST_LIMIT="0"
& "$base\venvs\backend\Scripts\python.exe" -B -m uvicorn backend.main:app --env-file "$base\runtime\backend.env" --host 127.0.0.1 --port 8001 --workers 1
```

```powershell
Set-Location frontend
$env:VITE_TTS_BASE_URL=""
npm.cmd run dev
```

[التطبيق](http://127.0.0.1:5173/) · [السؤال](http://127.0.0.1:5173/#/patient/ask) · [المراجعة بملف متصفح منفصل](http://127.0.0.1:5173/#/staff/reviews) · [الجاهزية](http://127.0.0.1:8001/health) · [API](http://127.0.0.1:8001/docs)

## العرض والقيود

- «بدك تشرب مي؟» اختيار واحد. «وين بتحس بوجع؟» اختيارات متعددة. لا يحدد النظام أي خيار مسبقًا.
- سجّل حتى 30 ثانية. راجع النص كما هو أو صحّحه ثم أكّده وأرسله من نفس الجلسة خلال خمس دقائق. أي تعديل يلزم مراجعة جديدة. قد يستغرق التحميل على CPU وقتًا عند تبديل النماذج.
- «بدك مي عادية ولا فاترة؟» وصل إلى انتظار المراجعة عبر المسار الحقيقي. لا تُعد إرساله دون إذن بالتكلفة. المسودات مؤقتة في ذاكرة عامل واحد وتنتهي مراجعة الخيارات بعد عشر دقائق. تبقى F-02 مفتوحة لسؤال الماء البارد عند اختلاف التصنيف والتحقق.
- تعمل مقاطع شمس الـ241 محليًا. نطق النصوص الجديدة عبر Nabra اختياري وغير مفعّل. يبقى النص ظاهرًا عند تعذر الصوت. لا يثبت نجاح العرض سلامة كل سؤال أو دقة التفريغ.

## مراجعة الخيارات المولدة

- «بدك مي؟» و«وين بتحس بالوجع؟» تعرضان خيارات محلية عند اتفاق التصنيف والتحقق. «بدك مساعدة؟» قد يستخدم GPT. «تعبان؟» و«بدك ترتاح؟» خارج النطاق المدعوم حاليًا.
- انتظر وصول المسودة ثم افتح رابط المراجع في ملف متصفح منفصل عن المريض. التبويب العادي الثاني يشارك ملفات الجلسة. أدخل رمز المراجعة محليًا وحدّث القائمة إن كانت مفتوحة. راجع كل بديل وارفض المسودة عند الشك. لا يمكن اعتمادها إلا بعد التحقق من الشروط الثلاثة.
- تظهر الخيارات بعد الموافقة في جلسة المريض عند التحديث التلقائي التالي. تبقى الإجابة للمريض وحده. الرفض أو انتهاء المهلة يستلزم مراجعة السؤال أو بدء سؤال جديد.
- الرصيد في ذاكرة عامل واحد. سجّل المتبقي قبل إيقافه، ولا تُعِد تشغيله بالسقف الأول. كل محاولة توليد تخصم طلبًا حتى عند فشل الاتصال أو تقييد Azure. لا توجد إعادة تلقائية. راجع `/health` للتشخيص.
- أكّد التفريغ بعد قراءته. اختبار المتحدث المباشر ما زال مطلوبًا. استخدم النص إذا تعذّر التسجيل.
