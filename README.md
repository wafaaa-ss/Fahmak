# فاهمك | نسخة العرض المحلية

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
- احتفظ بملف `backend.env` محليًا خارج Git. للتوليد المصرح به فقط، اضبط `AZURE_OPENAI_ENDPOINT` و`AZURE_OPENAI_API_KEY` و`FAHMAK_REVIEW_TOKEN` مستقلًا بطول 32 محرفًا على الأقل، وغيّر `FAHMAK_LLM_REVIEW` إلى 1 عند التشغيل. النشر `gpt-4.1-mini` والإصدار المتوقع `gpt-4.1-mini-2025-04-14`. لا تضع أسرارًا في Vite.

## التشغيل من نافذتين

المسار أدناه لجهاز العرض. استبدله بجذر نسختك إذا اختلف. لا تكرر التشغيل إذا كان المنفذ مشغولًا. أوامر إعادة التشغيل تعطل التوليد المدفوع افتراضيًا.

```powershell
$base = "$env:LOCALAPPDATA\Fahmak"
Set-Location "$base\phase8-frontend"
$env:FAHMAK_SCRIPTED_DEMO="0"
$env:FAHMAK_LOW_MEMORY="1"
$env:HF_HUB_OFFLINE="1"
$env:FAHMAK_PROMPT="V2"
$env:FAHMAK_LLM_REVIEW="0"
& "$base\venvs\backend\Scripts\python.exe" -B -m uvicorn backend.main:app --env-file "$base\runtime\backend.env" --host 127.0.0.1 --port 8001 --workers 1
```

```powershell
Set-Location "$env:LOCALAPPDATA\Fahmak\phase8-frontend\frontend"
$env:VITE_TTS_BASE_URL=""
npm.cmd run dev
```

[التطبيق](http://127.0.0.1:5173/) · [السؤال](http://127.0.0.1:5173/#/patient/ask) · [المراجعة بملف متصفح منفصل](http://127.0.0.1:5173/#/staff/reviews) · [الجاهزية](http://127.0.0.1:8001/health) · [API](http://127.0.0.1:8001/docs)

## العرض والقيود

- «بدك تشرب مي؟» اختيار واحد. «وين بتحس بوجع؟» اختيارات متعددة. لا يحدد النظام أي خيار مسبقًا.
- سجّل حتى 30 ثانية. راجع النص كما هو أو صحّحه ثم أكّده وأرسله من نفس الجلسة خلال خمس دقائق. أي تعديل يلزم مراجعة جديدة. قد يستغرق التحميل على CPU وقتًا عند تبديل النماذج.
- «بدك مي عادية ولا فاترة؟» وصل إلى انتظار المراجعة عبر المسار الحقيقي. لا تُعد إرساله دون إذن بالتكلفة. المسودات مؤقتة في ذاكرة عامل واحد وتنتهي مراجعة الخيارات بعد عشر دقائق. تبقى F-02 مفتوحة لسؤال الماء البارد عند اختلاف التصنيف والتحقق.
- تعمل مقاطع شمس الـ241 محليًا. نطق النصوص الجديدة عبر Nabra اختياري وغير مفعّل. يبقى النص ظاهرًا عند تعذر الصوت. لا يثبت نجاح العرض سلامة كل سؤال أو دقة التفريغ.

**حدود فحص الصوت** استجاب Whisper لتسجيل ميكروفون فعلي لمقطع شمس، لكن التفريغ لم يطابق السؤال ولم يُعتمد. عند رفع الملف مباشرة نجحت مراجعة التصحيح إلى «وين بتحس بالوجع؟» وطلب الموجّه توضيحًا. استخدم «وين بتحس بوجع؟» لعرض المكتبة. يبقى اختبار صوت متحدث مباشر مطلوبًا.
