# گزارش اعتبارسنجی سایه‌اندازی خورشیدی مهراس با دیتاست FHC

> زمان اجرای UTC: 2026-12-06T00:45:09.740742+00:00

## ۱. دامنه و نتیجه اعتبارسنجی

این اجرا واکنش الکتریکی نیروگاه به رخدادهای فیزیکی سایه و mismatch در دیتاست FHC را می‌سنجد و در همان CI، تست‌های هندسی ray/triangle مهراس را جداگانه اجرا می‌کند. دیتاست FHC مرجع درصد سطح سایه‌گرفته پنل نیست.

## ۲. منبع و داده خام

- دیتاست: **FHC Twin-Plant Photovoltaic Anomaly Detection Dataset**
- شناسه رکورد Zenodo: 18979877
- DOI رکورد: 10.5281/zenodo.18979877
- مجوز: cc-by-4.0
- ردیف خام train: 72,000
- ردیف خام test: 72,000
- timestamp معتبر train: 72,000
- timestamp معتبر test: 72,000
- بازه نمونه‌برداری اصلی: 30 ثانیه
- فایل‌های خام train.csv و test.csv بدون تغییر نگهداری می‌شوند؛ پاک‌سازی فقط روی نسخه تحلیلی انجام می‌شود.

## ۳. روش محاسباتی

- هر timestamp به چهار مشاهده مستقل رشته‌ای S1 تا S4 گسترش داده می‌شود.
- توان DC هر رشته از رابطه P = V × I محاسبه می‌شود.
- برای کاهش وابستگی به شدت تابش، I/SolRad و P/SolRad نیز محاسبه می‌شوند.
- ویژگی‌ها: جریان نرمال‌شده، توان نرمال‌شده، ولتاژ، تابش و دمای محیط.
- RobustScaler و IsolationForest فقط با train.csv سالم fit می‌شوند.
- امتیاز هر timestamp برابر بیشینه امتیاز ناهنجاری چهار رشته است؛ آستانه از صدک ۹۹ داده سالم آموزش تعیین می‌شود.
- ارزیابی اصلی روی کلاس‌های ۰ تا ۳ انجام می‌شود؛ کلاس‌های مصنوعی ۴ تا ۹ از ارزیابی فیزیکی کنار گذاشته می‌شوند.
- کلاس ۳ (mismatch) جداگانه گزارش می‌شود و با سایه جزئی یکی فرض نمی‌شود.

## ۴. نتایج عددی

| شاخص | رخدادهای فیزیکی ۱–۳ | سایه جزئی ۱–۲ | mismatch کلاس ۳ |
|---|---:|---:|---:|
| نمونه | 34532 | 33873 | 33139 |
| Precision | 0.0053 | 0.0053 | 0.0000 |
| Recall | 0.0010 | 0.0014 | 0.0000 |
| Specificity | 0.9884 | 0.9884 | 0.9884 |
| F1 | 0.0016 | 0.0023 | 0.0000 |
| ROC-AUC | 0.8015 | 0.8247 | 0.7524 |
| Average precision | 0.1282 | 0.1006 | 0.0373 |

آستانه ناهنجاری: 0.65402731 (صدک ۹۹ امتیازهای train سالم).

### تفکیک کلاس‌ها

| کلاس | تعداد نمونه | تشخیص‌داده‌شده | Recall | میانگین امتیاز |
|---|---:|---:|---:|---:|
| Normal | 32480 | 377 | 0.0116 | 0.4397 |
| Partial shading A4 | 565 | 0 | 0.0000 | 0.4926 |
| Partial shading A5 | 828 | 2 | 0.0024 | 0.4715 |
| Induced mismatch | 659 | 0 | 0.0000 | 0.4636 |

## ۵. تحلیل حساسیت آستانه

برای جلوگیری از انتخاب آستانه با استفاده از برچسب‌های test، پنج آستانه فقط از توزیع امتیاز timestampهای train سالم (صدک‌های ۹۵، ۹۷٫۵، ۹۹، ۹۹٫۵ و ۹۹٫۹) استخراج شده‌اند. سپس همه آستانه‌ها بدون بازتنظیم روی مجموعه test ثابت ارزیابی شده‌اند. این جدول تحلیل trade-off است و هیچ آستانه‌ای بر اساس عملکرد test به‌عنوان آستانه نهایی انتخاب نشده است.

| صدک train سالم | آستانه | Precision سایه | Recall سایه | F1 سایه | Specificity سایه |
|---:|---:|---:|---:|---:|---:|
| 95.0% | 0.589879 | 0.0122 | 0.0115 | 0.0118 | 0.9601 |
| 97.5% | 0.624033 | 0.0099 | 0.0050 | 0.0067 | 0.9785 |
| 99.0% | 0.654027 | 0.0053 | 0.0014 | 0.0023 | 0.9884 |
| 99.5% | 0.682548 | 0.0053 | 0.0007 | 0.0013 | 0.9942 |
| 99.9% | 0.732191 | 0.0000 | 0.0000 | 0.0000 | 0.9993 |

## ۶. نمودارها

![01_anomaly_timeline](figures/01_anomaly_timeline.png)

![02_confusion_matrix](figures/02_confusion_matrix.png)

![03_class_distribution](figures/03_class_distribution.png)

![04_train_score_distribution](figures/04_train_score_distribution.png)

![05_score_by_physical_class](figures/05_score_by_physical_class.png)

![06_class_recall](figures/06_class_recall.png)

![07_threshold_sensitivity](figures/07_threshold_sensitivity.png)

## ۷. فایل‌های خروجی

- timestamp_scores_30s.csv: امتیاز و برچسب هر timestamp در تفکیک اصلی ۳۰ ثانیه.
- hourly_summary.csv: خلاصه ساعتی؛ خروجی کمکی و جایگزین داده ۳۰ ثانیه‌ای نیست.
- class_metrics.csv: معیارهای تفکیک‌شده کلاس‌ها.
- threshold_sensitivity.csv: معیارهای عملکرد در آستانه‌های کالیبره‌شده فقط از train سالم.
- string_summary.csv: خلاصه الکتریکی هر رشته.
- metrics.json: خروجی ماشین‌خوان و تنظیمات مدل.
- dataset_manifest_snapshot.json: فراداده و هش فایل‌های دیتاست.
- figures/: نمودارهای PNG.

## ۸. محدودیت‌های علمی و تفسیر

- The public FHC release has no module-plane coordinates, obstacle geometry, obstacle dimensions, shadow mask, or per-module shaded-area ground truth.
- Therefore this benchmark validates electrical anomaly response to physical shading/mismatch, not Mahras geometric shade_fraction or shaded_area_m2 directly.
- Class 3 is induced mismatch, not partial shading; it is reported separately and only included in the broader physical-fault metric.
- The dataset anomaly_class is timestamp-level; it does not identify which of the four strings was physically affected.
- This is an unsupervised anomaly-detection benchmark, not a direct simulation of DC/AC energy yield or inverter conversion.
- Only daylight rows with SolRad >= 50 W/m2 and non-negative string current/voltage are used for analysis; raw CSV files remain unchanged.
- Threshold sensitivity quantiles are calibrated exclusively from healthy training scores; the fixed test labels are used only for evaluation, never threshold selection.

برای اعتبارسنجی مستقیم درصد سایه هندسی (shade_fraction، shade_percent و shaded_area_m2) باید دیتاستی با مختصات سه‌بعدی پنل و مانع یا ماسک تصویری سایه در زمان‌های متناظر وجود داشته باشد. FHC چنین مرجع هندسی‌ای منتشر نمی‌کند؛ بنابراین گزارش حاضر هیچ درصد سایه هندسی ساختگی تولید نمی‌کند.

## ۹. ارجاع

Bradl, H., Hofer-Schmitz, K., Grippa, P., & Hofer, G. (2026). Benchmarking Time-Series Anomaly Detection Algorithms for Photovoltaic Plants. Proceedings of the European Conference of the Prognostics and Health Management Society 2026. https://doi.org/10.36001/phme.2026.v9i1.4977

Dataset: FHC Twin-Plant Photovoltaic Anomaly Detection Dataset. Zenodo, CC BY 4.0. DOI/record information is preserved in dataset_manifest_snapshot.json.
