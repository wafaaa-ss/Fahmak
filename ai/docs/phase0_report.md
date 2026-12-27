# تقرير Phase 0 — Fahmak AI

اكتمل تجهيز بيئة التطوير المحلية واختبارها. لم يبدأ توليد بيانات Fahmak أو تدريب نموذجها.

## Python والبيئة

- Python 3.11.9، بنية 64-bit، تثبيت رسمي لكل مستخدم بواسطة winget.
- Python الأساسي: `%LOCALAPPDATA%/Programs/Python/Python311/python.exe`.
- البيئة: `%LOCALAPPDATA%/Fahmak/venvs/ai` خارج OneDrive.
- Python المستخدم للاختبارات: `C:\Users\FarhanMahmoud\AppData\Local\Fahmak\venvs\ai\Scripts\python.exe`.
- Python Launcher متاح عبر `%WINDIR%/py.exe`؛ قد تحتاج الطرفيات المفتوحة قبل التثبيت إلى إعادة فتح لتحديث PATH.
- أدوات الحزم: pip 26.3.1, setuptools 84.2.1, wheel 0.48.0.

## GitHub وGit

- origin: https://github.com/wafaaa-ss/Fahmak.git
- فشل الوصول برسالة Repository not found؛ لا يمكن تحديد إن كان المستودع خاصًا أو غير موجود، ولا تحديد فروعه أو بنيته.
- الفرع الحالي: `feature/ai-development` دون أول commit بعد؛ لا يوجد مرجع main محفوظ بعد.
- لم يحدث push أو commit أو تعديل لأي تنفيذ frontend/backend.

## المكتبات المطلوبة المثبتة

| Package | Version |
|---|---|
| numpy | 2.4.6 |
| pandas | 2.3.3 |
| scipy | 1.17.1 |
| matplotlib | 3.11.2 |
| seaborn | 0.13.2 |
| openpyxl | 3.1.5 |
| scikit-learn | 1.9.1 |
| joblib | 1.6.0 |
| torch | 2.16.0+cpu |
| transformers | 4.57.6 |
| sentence-transformers | 5.7.0 |
| datasets | 4.8.5 |
| huggingface-hub | 0.36.2 |
| arabic-reshaper | 3.1.0 |
| python-bidi | 0.6.12 |
| jupyterlab | 4.7.0 |
| ipykernel | 7.4.0 |
| fastapi | 0.168.5 |
| uvicorn | 0.58.0 |
| pydantic | 2.14.4 |
| python-multipart | 0.0.37 |
| python-dotenv | 1.2.5 |
| requests | 2.34.2 |
| httpx | 0.29.0 |
| pytest | 9.2.0 |
| tqdm | 4.70.2 |

يسجل requirements-lock.txt جميع الاعتماديات الفعلية. PyTorch من فهرس CPU الرسمي وبقية الحزم من PyPI. لا توجد حزم NVIDIA/CUDA.

## نتائج التحقق

- نجح 33/33 فحصًا في check_environment.py، دون أخطاء.
- نجح pip check: No broken requirements found.
- نجحت استيرادات المكتبات، NumPy، UTF-8 CSV بالعربية، مسارات المشروع، وصلاحية الدفاتر الستة.
- نجح تسجيل وتشغيل kernel باسم Fahmak AI (Python 3.11) وتنفيذ كود عربي فعليًا.
- نجح تدريب Logistic Regression على Iris المدمجة وحفظه وإعادة تحميله وتطابق تنبؤاته.
- دقة Iris على 38 عينة اختبار: 0.947368؛ ليست نتيجة Fahmak.
- تم حذف بيانات الاختبار المؤقتة تلقائيًا. لم يتم تنزيل أوزان نماذج أو إنشاء بيانات المشروع.
- torch.cuda.is_available() = False وtorch.version.cuda = None؛ الجهاز CPU.
- نجح اختبار المسارات الافتراضية وتجاوزها بمتغيرات البيئة وفحص قواعد Gitignore.
- أثناء اختبار kernel ظهرت تحذيرات TCP دون تشفير وتحذير Proactor/selector في Windows؛ اكتمل التنفيذ والإغلاق بنجاح. لم يتم تشغيل خادم دائم.

## الملفات والبنية النهائية

جميع ملفات المشروع الجديدة ضمن ai/. التغيير الآخر هو إعداد origin واسم الفرع في Git. لم يتم تعديل ملفات فريق موجودة.

```text
ai/.env.example
ai/.gitignore
ai/README.md
ai/config/.gitkeep
ai/data/approved/.gitkeep
ai/data/audio/.gitkeep
ai/data/evaluation/.gitkeep
ai/data/external/.gitkeep
ai/data/processed/.gitkeep
ai/data/raw/.gitkeep
ai/data/synthetic/.gitkeep
ai/docs/.gitkeep
ai/docs/development_plan.md
ai/models/embeddings/.gitkeep
ai/models/intent_classifier/.gitkeep
ai/notebooks/.gitkeep
ai/notebooks/01_data_exploration.ipynb
ai/notebooks/02_data_preprocessing.ipynb
ai/notebooks/03_text_embeddings.ipynb
ai/notebooks/04_model_training.ipynb
ai/notebooks/05_model_evaluation.ipynb
ai/notebooks/06_model_comparison.ipynb
ai/reports/figures/.gitkeep
ai/reports/metrics/.gitkeep
ai/reports/metrics/environment.json
ai/requirements-colab.txt
ai/requirements-lock.txt
ai/requirements.txt
ai/scripts/activate.ps1
ai/scripts/check_environment.py
ai/scripts/setup.ps1
ai/src/__init__.py
ai/src/classification/.gitkeep
ai/src/classification/__init__.py
ai/src/embeddings/.gitkeep
ai/src/embeddings/__init__.py
ai/src/llm/.gitkeep
ai/src/llm/__init__.py
ai/src/preprocessing/.gitkeep
ai/src/preprocessing/__init__.py
ai/src/speech/.gitkeep
ai/src/speech/__init__.py
ai/src/utils/__init__.py
ai/src/utils/paths.py
ai/tests/.gitkeep
ai/docs/phase0_report.md
```

## قرارات العمل والخطوة التالية

- البيئة الخارجية تمنع مزامنة آلاف ملفات venv داخل OneDrive.
- ملف Colab منفصل دون طلب torch؛ لم يتم اختبار runtime فعلي في Google Colab خلال هذه الجلسة.
- البيانات والأوزان والأسرار محمية بقواعد التجاهل؛ data/approved مخصص فقط لبيانات تمت مراجعتها ومسموح بتتبّعها.
- البيئة المحلية جاهزة لبدء Phase 1 عند طلبها؛ ما يزال الوصول إلى مستودع الفريق بحاجة إلى رابط صالح أو صلاحية وصول.
- لا حاجة إلى CUDA أو Anaconda. لم يتم تنفيذ frontend أو backend أو تدريب نموذج Fahmak.
