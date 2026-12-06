# گزارش نهایی بازبینی TASER — ۳ دسامبر ۲۰۲۶

## ۱. دامنه و نتیجه کلی

بازبینی مستقیم مخزن خصوصی Japharzadeh/Mahras روی شاخه feature/solar-structures انجام شد. وضعیت اولیه در Commit زیر ثبت شده بود:

- Commit اولیه: fe37c94c2733541644232dfd0c0e693334858a56
- مخزن اولیه private؛ دسترسی GitHub برای خواندن و نوشتن برقرار بود.
- وضعیت فایل‌های uncommitted در clone محلی کاربر از طریق GitHub قابل مشاهده نیست؛ این گزارش فقط remote branch را پوشش می‌دهد.

در این دور ۲۲ فایل/مسیر مرتبط با TASER تغییر کرده یا افزوده شده است. پایگاه داده، schema، تنظیمات سرور و production energy-yield pipeline تغییر داده نشدند. ماژول مشترک ray geometry به‌صورت backward-compatible توسعه یافت و Workflow هندسه موجود آن را آزمون کرد.

**نتیجه نهایی:** هسته محاسباتی افقی TASER از نظر اولویت‌بندی، کنترل بودجه، reuse کردن BVH، batch کردن ray queries، تشخیص هندسی بخشی از موانع باریک و آزمون‌های تحلیلی اصلاح شد. مقایسه مصنوعی واقعی اجرا و ذخیره شده است. با این حال، LiDAR و field validation انجام نشده‌اند؛ بنابراین پروژه هنوز مقاله پژوهشی دارای اعتبارسنجی تجربی یا آماده ارسال نهایی به مجله نیست.

## ۲. تعداد مشکلات

از ۲۰ مسئله و محدودیت ممیزی‌شده:

| وضعیت | تعداد |
|---|---:|
| اصلاح نرم‌افزاری مستقیم با تست | ۶ |
| رسیدگی جزئی، شفاف‌سازی یا کاهش ریسک | ۸ |
| باقی‌مانده و نیازمند توسعه/داده مستقل | ۶ |
| **کل** | **۲۰** |

این اعداد فقط یافته‌های جدول ممیزی TASER هستند و به معنی حل همه مشکلات هندسه یا تمام برنامه Mahras نیستند. جدول کامل در docs/TASER_technical_audit_2026-12-03.md موجود است.

## ۳. اصلاحات انجام‌شده در کد

### ۳.۱ اولویت تطبیقی

تابع اولویت با معادله اجرایی زیر هم‌راستا شد:

[
S_C=w_UU_C+w_BB_C+w_DD_C+w_II_C
]

[
Pi_C=rac{widehat E_C^{shadow}S_C}{180}
]

- عبارت قبلی 1+combined حذف شد.
- اثر جبری خنثی‌کننده direct_energy_weight حذف شد.
- score indicatorها در [0,1] اعتبارسنجی می‌شوند.
- وزن‌ها باید غیرمنفی و مجموعشان برابر یک باشد.
- آزمون مستقل نشان می‌دهد تغییر I می‌تواند ترتیب اولویت دو سلول را تغییر دهد.

**محدودیت:** I در prototype فقط یک scalar نرمال‌شده اهمیت انرژی است، نه مشتق حساسیت واقعی QoI. U فعلاً صفر است.

### ۳.۲ کنترل پالایش و بودجه

- max_depth برای همان سلول pop‌شده از heap بررسی می‌شود.
- رکوردهای stale از heap نادیده گرفته می‌شوند.
- max_rays قبل از split کنترل می‌شود.
- max_cells سقف برگ‌های فعال را کنترل می‌کند؛ هر split تعداد برگ‌ها را سه واحد افزایش می‌دهد.
- سلول غیرقابل تقسیم از نظر دقت floating-point split نمی‌شود.
- ورودی‌های نامعتبر، NaN، Infinity و بودجه نامعتبر با ValueError رد می‌شوند.
- وضعیت‌های توقف غیرهمگرایی به تفکیک گزارش می‌شوند.

### ۳.۳ تخمین خطا و موانع باریک

اختلاف coarse/fine صریحاً به‌عنوان a-posteriori estimator تعریف شد، نه guaranteed bound.

برای گیرنده افقی z=0، footprint هندسی تصویرشده مثلث‌های مانع افزوده شد تا در شرایطی که همه نمونه‌های quadrature روشن هستند، خطر از دست‌رفتن یک مانع باریک نادیده نماند. آزمون دیوار باریک و آزمون ترتیب مکانی چند مانع اضافه شدند.

**محدودیت:** مساحت‌های تصویرشده مثلث‌ها بدون polygon union جمع می‌شوند؛ هم‌پوشانی ممکن است بیش‌برآورد بسازد. این cue فقط برای گیرنده افقی و موانع مثلثی کدر است.

### ۳.۴ عملکرد رهگیری پرتو

- API آماده‌سازی BVH اضافه شد.
- trace_parallel_shadow_rays اکنون می‌تواند prepared_bvh را دریافت کند؛ API قدیمی همچنان کار می‌کند.
- TASER BVH موانع ثابت را یک‌بار در شروع آماده می‌کند و reuse می‌کند.
- نقاط والد و چهار فرزند از پنج فراخوانی کوچک ray tracing در هر ارزیابی سلول به یک batch تبدیل شدند.

برابری خروجی مسیر BVH آماده با مسیر قبلی و عدم فراخوانی مجدد builder آزمون شده است. Benchmark تک‌اجرا کاهش زمان مشاهده‌شده را نشان می‌دهد؛ اما شتاب آماری یا تعمیم‌یافته ادعا نمی‌شود.

## ۴. تست‌ها و GitHub Actions

### ۴.۱ Workflow اختصاصی TASER

[Run #17 — موفق](https://github.com/Japharzadeh/Mahras/actions/runs/47090463188)

- ۱۷ آزمون هندسی TASER: موفق
- ۶ آزمون downloader: موفق
- benchmark تحلیلی مصنوعی: اجرا شد
- Artifact CSV/JSON/SVG ساخته و قابل دانلود شد.

### ۴.۲ Workflow هندسه Mahras

[Run #120 — موفق](https://github.com/Japharzadeh/Mahras/actions/runs/47090463255)

- ۱۰ آزمون ray geometry: موفق
- ۲۷ آزمون rooftop/obstacle geometry: موفق
- ۱۷ آزمون TASER: موفق

در مجموع ۶۰ آزمون متمایز در مجموعه‌های این بازبینی پوشش داده شده‌اند؛ آزمون‌های TASER در هر دو Workflow اجرا شده‌اند. زمان‌های درج‌شده در log، زمان اجرای تست‌ها روی GitHub-hosted runner هستند، نه زمان benchmark.

موفقیت این دو Workflow، regression در مسیرهای هندسی آزمون‌شده را نشان می‌دهد؛ کل برنامه مهراس، UI، database، سرور و همه integrationهای محصول در این دور full-suite تست نشده‌اند.

## ۵. Benchmark واقعی اجراشده (فقط SYNTHETIC_ANALYTIC)

Benchmark در GitHub Actions روی Python 3.12.16 و NumPy 2.5.5 اجرا شد. Receiver برابر مربع افقی ۱×۱ متر، seed پایه 20261203 و بودجه fixed-method برابر ۱۵٬۸۷۶ نمونه بود.

### ۵.۱ دیوار تحلیلی

کسر سایه مرجع: 0.03867513459481292

| روش | خطای مطلق | خطای نسبی | تعداد sample-ray | زمان (s) |
|---|---:|---:|---:|---:|
| TASER | 0.0003873654 | 1.0016% | 5,265 | 0.631582 |
| Uniform midpoint | 0.0016372867 | 4.2334% | 15,876 | 0.070822 |
| Monte Carlo با seed ثابت | 0.0008192515 | 2.1183% | 15,876 | 0.006762 |
| Adaptive Quadtree ساده | 0.0386751346 | 100% | 9 | 0.000808 |

در این اجرای تک‌باره، TASER از Uniform خطای کمتر با حدود ۶۶٫۸٪ نمونه کمتر داشت؛ اما ۸٫۹۲ برابر کندتر از Uniform و ۹۳٫۴ برابر کندتر از Monte Carlo بود.

### ۵.۲ مانع باریک

کسر سایه مرجع: 0.0023205080756887753

| روش | خطای مطلق | خطای نسبی | تعداد sample-ray | زمان (s) |
|---|---:|---:|---:|---:|
| TASER | 0.0000961157 | 4.1420% | 765 | 0.066150 |
| Uniform midpoint | 0.0001990183 | 8.5765% | 15,876 | 0.074739 |
| Monte Carlo با seed ثابت | 0.0000730419 | 3.1477% | 15,876 | 0.004896 |
| Adaptive Quadtree ساده | 0.0023205081 | 100% | 9 | 0.000799 |

در این اجرا TASER با ۹۵٫۲٪ نمونه کمتر از روش‌های fixed، از Uniform خطای کمتری داشت و حدود ۱۱٫۵٪ سریع‌تر از Uniform بود. Monte Carlo برای seed منتخب خطای کمتری داشت و حدود ۱۳٫۵ برابر سریع‌تر اجرا شد.

baseline quadtree ساده در هر دو صحنه غیرtrivial با ۹ نمونه دیوار را ندید و اشتباهاً همگرا شد. این نتیجه منفی حفظ شده است؛ این baseline نماینده تمام روش‌های adaptive quadtree نیست.

در صحنه خالی و سقف کامل، هر چهار روش جواب دقیق صفر و یک تولید کردند. خطای نسبی برای مرجع صفر تعریف نشده است.

### ۵.۳ حدود اعتبار Benchmark

- فقط چهار صحنه هندسی مصنوعی و یک اجرا برای هر روش بررسی شده است.
- فاصله اطمینان، seed sweep، repeated trials و آزمون آماری اجرا نشده‌اند.
- حافظه CSV از tracemalloc است و همه تخصیص‌های native NumPy یا RSS کل فرایند را پوشش نمی‌دهد.
- runtime متعلق به GitHub-hosted runner است و برای ادعای عملکرد تولیدی کافی نیست.
- هیچ‌یک از اعداد، درصد خطای LiDAR، سایه میدانی، POA، توان PV یا انرژی سالانه نیستند.

گزارش و داده‌های خام:
- validation/taser/results/analytic/REPORT_SYNTHETIC_ANALYTIC.md
- validation/taser/results/analytic/taser_analytic_benchmark_SYNTHETIC.csv
- validation/taser/results/analytic/taser_analytic_benchmark_SYNTHETIC.json
- validation/taser/results/analytic/taser_analytic_error_SYNTHETIC.svg

## ۶. دیتاست‌ها و ground truth

H3D، AHN4، USGS 3DEP و DALES از نظر نوع داده، کاربرد، CRS، کیفیت/تراکم، شرایط دسترسی و محدودیت‌ها بررسی و در docs/TASER_dataset_register_2026-12-03.md ثبت شدند.

**داده‌هایی که واقعاً استفاده شدند: هیچ‌کدام.**

در این بازبینی:
- هیچ فایل خام H3D دانلود نشده است؛ دسترسی نیازمند ثبت‌نام رسمی است.
- AHN4 metadata و مسیرهای دسترسی بررسی شدند، اما هیچ tile دانلود نشده است.
- هیچ tile از USGS 3DEP دریافت نشده است.
- DALES از طریق فرم درخواست داده و شرایط non-commercial بررسی شد، اما دریافت نشده است.
- هیچ ground truth زمان‌مند تصویر سایه، POA، pyranometer یا PV DC/AC استفاده نشد.

Downloader در validation/taser/dataset_fetch.py اضافه شده است؛ فقط URL صریح HTTPS در manifest کاربر را می‌پذیرد، retry/checksum/cache/metadata را فراهم می‌کند و آزمون‌های آن از mock استفاده می‌کنند. این ابزار downloader واقعی فایل از یک URL عمومی مشخص را پشتیبانی می‌کند، اما این مأموریت هیچ dataset tile را دریافت نکرد.

LiDAR به‌تنهایی ground truth زمانی سایه نیست. برای validation فیزیکی به تصاویر زمان‌مهرشده و/یا سنسور POA/pyranometer مستقل و همگام با موقعیت خورشید و هندسه نیاز است.

## ۷. فایل‌های تغییرکرده

### کد و آزمون
- solar/taser_adaptive.py
- view/solar_shadow_geometry.py
- tests/test_taser_analytic.py
- tests/test_3d_solar_shadow_geometry.py
- tests/test_taser_dataset_fetch.py

### اعتبارسنجی و CI
- .github/workflows/taser-analytic-tests.yml
- validation/taser/README.md
- validation/taser/dataset_fetch.py
- validation/taser/benchmark_analytic.py
- validation/taser/results/analytic/REPORT_SYNTHETIC_ANALYTIC.md
- validation/taser/results/analytic/taser_analytic_benchmark_SYNTHETIC.csv
- validation/taser/results/analytic/taser_analytic_benchmark_SYNTHETIC.json
- validation/taser/results/analytic/taser_analytic_error_SYNTHETIC.svg

### مستندات و مقاله
- docs/TASER_technical_audit_2026-12-03.md
- docs/TASER_dataset_register_2026-12-03.md
- docs/TASER_mathematical_model.md
- docs/TASER_methodology.md
- docs/TASER_research_manuscript_fa_v1.1.md
- docs/TASER_research_manuscript_fa_v1.1.html
- docs/TASER_research_manuscript_fa_v1.2.md
- docs/TASER_research_manuscript_fa_v1.2.html
- docs/TASER_research_manuscript_en_v1.2.md

GitHub compare بین Commit اولیه و شاخه نهایی قبل از درج این گزارش، ۴۶ Commit جلو و ۲۲ فایل تغییرکرده را نشان داد. این‌ها همگی تغییرات مرتبط با TASER بودند.

## ۸. موارد باقی‌مانده

۱. تعمیم گیرنده به پنل مایل، سطوح دلخواه، polygon و mesh.
۲. پیاده‌سازی pipeline واقعی LAS/LAZ/DEM با CRS و vertical datum audit.
۳. مدل همبستگی مکانی خطاهای ارتفاع/ثبت و Monte Carlo uncertainty propagation.
۴. finite solar disc و penumbra.
۵. diffuse sky-view و ground-reflected irradiance.
۶. مدل vegetation transmittance.
۷. اتصال به پاسخ الکتریکی module/string/bypass diode و inverter.
۸. Benchmark قوی‌تر adaptive quadtree و fixed-resolution ray tracing.
۹. repeated trials حداقل ۲۰ بار با hardware مشخص، warm-up و روش آماری مناسب.
۱۰. ثبت process RSS، تعداد triangle tests و BVH node visits.
۱۱. ablation کامل U/B/D/I؛ فعلاً U غیرفعال است و I فیزیکی نیست.
۱۲. validation با ground truth تصویری/تابشی مستقل و هم‌زمان.
۱۳. full test suite کل Mahras؛ این دور فقط regressionهای مربوط به هندسه و TASER اجرا شدند.

## ۹. امتیاز ارزیابی علمی و فنی (از ۱۰۰)

این امتیازها ارزیابی کیفی وضعیت فعلی prototype و مقاله‌اند، نه امتیاز داور رسمی یا نتیجه اعتبارسنجی بیرونی.

| معیار | امتیاز | علت |
|---|---:|---|
| نوآوری | 55 | ترکیب تطبیق هندسی و اولویت‌محور معقول است، ولی تازگی در برابر روش‌های موجود هنوز با ادبیات جامع و benchmark قوی ثابت نشده |
| صحت ریاضی | 70 | اولویت و budget هم‌راستا شده‌اند؛ estimator هنوز کران تضمینی نیست و مدل U/I کامل نشده |
| صحت فیزیکی | 35 | point-Sun و opaque obstacles؛ پنل مایل، diffuse، penumbra و PV electrical model اجرا نشده |
| کیفیت الگوریتم | 62 | adaptive refinement، narrow-footprint cue و توقف‌ها اصلاح شده‌اند؛ projected overlap و هزینه proxy محدودیت‌اند |
| کیفیت پیاده‌سازی | 75 | تست‌های deterministic، BVH reuse، batching، budget و downloader وجود دارند؛ coverage عمومی/فیزیکی ناقص است |
| اعتبارسنجی تجربی | 22 | آزمون تحلیلی مصنوعی موجود است؛ LiDAR و field ground truth وجود ندارد |
| تحلیل آماری | 15 | یک اجرای تک‌باره و بدون inferential statistics |
| بازتولیدپذیری | 68 | manifest، seed، commit، CSV/JSON/SVG و CI ذخیره شده‌اند؛ اجراهای تکراری و سخت‌افزار pinned لازم است |
| کیفیت مقاله | 75 | مقاله فارسی/HTML/انگلیسی و مستندات روش‌شناختی تکمیل شده‌اند؛ ادعاهای کامل تجربی هنوز قابل درج نیست |

**میانگین ساده این ارزیابی: ۵۳ از ۱۰۰.**

## ۱۰. طبقه‌بندی علمی فعلی

- چارچوب نظری: بله، همراه با مرز روشن قابلیت‌های پیشنهادی و اجرایی.
- مقاله روش‌شناختی: بله.
- مقاله پژوهشی دارای اعتبارسنجی محاسباتی: در سطح محدود analytic/synthetic prototype، بله؛ اما نه benchmark کامل و robust.
- مقاله پژوهشی دارای اعتبارسنجی تجربی: خیر.
- آماده ارسال به مجله علمی: خیر؛ لازم است LiDAR/field validation، مدل فیزیکی کامل‌تر، benchmark تکرارشونده و تحلیل آماری اجرا شود.

## ۱۱. منابع و مسیر بازبینی

- شاخه کاری: https://github.com/Japharzadeh/Mahras/tree/feature/solar-structures
- ممیزی فنی: docs/TASER_technical_audit_2026-12-03.md
- روش ریاضی: docs/TASER_mathematical_model.md
- پروتکل آزمایش: docs/TASER_methodology.md
- ثبت دیتاست: docs/TASER_dataset_register_2026-12-03.md
- نسخه فارسی: docs/TASER_research_manuscript_fa_v1.2.md
- نسخه HTML: docs/TASER_research_manuscript_fa_v1.2.html
- نسخه انگلیسی: docs/TASER_research_manuscript_en_v1.2.md
- نتایج Benchmark: validation/taser/results/analytic/

این گزارش فقط بر اساس فایل‌های ثبت‌شده در GitHub و اجرای workflowهای فوق است. وضعیت clone محلی، داده‌های بیرون از مخزن و تنظیمات runtime production را پوشش نمی‌دهد.
