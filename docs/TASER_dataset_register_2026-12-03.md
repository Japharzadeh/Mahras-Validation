# ثبت منابع داده برای اعتبارسنجی TASER — ۳ دسامبر ۲۰۲۶

## وضعیت دریافت

تا تاریخ ۳ دسامبر ۲۰۲۶، در این دور **هیچ‌یک از H3D، AHN4، USGS 3DEP یا DALES دانلود یا وارد pipeline مهراس نشده است**. اطلاعات زیر از صفحه‌های اصلی/فراداده رسمی و مقاله‌های معرفی بررسی شده‌اند. این سند register انتخاب داده است، نه گزارش آزمایش اجراشده.

برای TASER باید سه هدف داده‌ای جدا بماند:

1. **هندسه مانع/زمین:** برای ساخت DSM/DTM/mesh و ray tracing.
2. **برچسب یا مرجع هندسی:** برای سنجش کیفیت استخراج ساختمان، درخت یا سطح.
3. **مرجع زمانی سایه/تابش:** برای آزمون اینکه پیش‌بینی در زمان واقعی با سایه و POA اندازه‌گیری‌شده منطبق است.

داده‌های point-cloud معمولاً مورد ۱ و گاهی مورد ۲ را پشتیبانی می‌کنند؛ به‌تنهایی مورد ۳ نیستند.

## ۱. Hessigheim 3D (H3D)

- **منبع اصلی:** [Hessigheim 3D benchmark — University of Stuttgart](https://ifpwww.ifp.uni-stuttgart.de/benchmark/hessigheim/default.aspx)
- **صفحه جزئیات:** [Dataset details](https://ifpwww.ifp.uni-stuttgart.de/benchmark/hessigheim/details.aspx)
- **دسترسی:** ثبت‌نام لازم است تا اطلاعات محل دانلود در اختیار قرار گیرد: [Subscribe](https://ifpwww.ifp.uni-stuttgart.de/benchmark/hessigheim/subscribe.aspx).
- **داده:** UAV LiDAR، تصاویر مایل و مش‌های سه‌بعدی بافت‌دار؛ میانگین تراکم point cloud حدود ۸۰۰ نقطه بر مترمربع و GSD تصاویر متنی حدود ۲ تا ۳ سانتی‌متر گزارش شده است.
- **زمان برداشت:** سه epoch اصلی در مارس ۲۰۱۸، نوامبر ۲۰۱۸ و مارس ۲۰۱۹. صفحه benchmark اعلام می‌کند از نوامبر ۲۰۲۴ ground truth مجموعه آزمون برای epochها و modalityها در بسته دانلود قرار گرفته است.
- **کاربرد TASER:** مش‌ها و point cloud متراکم برای ساخت هندسه دقیق ساختمان/زمین/پوشش؛ داده چندزمانه برای بررسی تغییرات هندسه؛ برچسب‌های کلاس برای sanity check طبقه‌بندی.
- **محدودیت:** ground truth طبقه‌بندی/هندسه معادل ground truth سایه زمان‌مند نیست. داده benchmark به‌صورت «as is» ارائه می‌شود.
- **مجوز:** صفحه عمومی ثبت‌نام/benchmark مجوز باز و عمومی روشنی برای استفاده تجاری را نشان نمی‌دهد؛ شرایط کامل باید از بسته دانلود/توافق دسترسی بررسی شود. تا پیش از آن، استفاده تجاری یا بازتوزیع فرض نشود.
- **CRS/دقت:** باید از متادیتای epoch و فایل اصلی استخراج شود؛ CRS، datum عمودی و عدم‌قطعیت ثبت را در manifest واقعی ثبت کنید. از حدس EPSG بر پایه مکان جلوگیری شود.
- **دسترسی داده:** ثبت‌نام رسمی لازم است تا محل دانلود و به‌روزرسانی‌ها ارائه شود؛ در نوامبر ۲۰۲۴ ground truth مجموعه آزمون برای epochها و modalityها در بسته داده قرار گرفته و تیم H3D دیگر ارزیابی ارسالی انجام نمی‌دهد؛ داده و metadata از آن زمان «as is» تحویل می‌شوند.
- **نسخه/تاریخ دسترسی در این ممیزی:** صفحه benchmark و شرایط ثبت‌نام بررسی شدند؛ فایل داده دانلود نشده است؛ نسخه داده مورد استفاده هنوز تعیین نشده است.

مقاله مرجع: *The Hessigheim 3D (H3D) benchmark on semantic segmentation of high-resolution 3D point clouds and textured meshes from UAV LiDAR and Multi-View-Stereo*, ISPRS Open Journal of Photogrammetry and Remote Sensing, 2021. DOI: [10.1016/j.ophoto.2021.100001](https://doi.org/10.1016/j.ophoto.2021.100001).

## ۲. AHN4 — Actueel Hoogtebestand Nederland

- **منبع داده:** [AHN4 dataset catalogue](https://developers.google.com/earth-engine/datasets/catalog/AHN_AHN4) و [OpenTopography metadata record](https://portal.opentopography.org/datasetMetadata?otCollectionID=OT.012026.28992.1).
- **نوع داده:** عمدتاً محصول raster ارتفاعی DSM و DTM با اندازه سلول ۰٫۵ متر؛ AHN4 نباید بدون بررسی محصول/فایل با point cloud خام یکسان فرض شود.
- **دوره برداشت:** حدود ۲۰۲۰ تا ۲۰۲۲؛ فراداده OpenTopography بازه survey را از ۲۲ نوامبر ۲۰۱۹ تا ۲۵ مارس ۲۰۲۲ ثبت کرده است.
- **پوشش:** سراسر هلند، با وسعت ثبت‌شده حدود ۳۶٬۷۵۳ کیلومترمربع.
- **CRS فراداده OpenTopography:** افقی Amersfoort / RD New، EPSG:28992؛ عمودی NAP، EPSG:5709؛ واحد متر.
- **دقت:** کاتالوگ Earth Engine دقت ارتفاعی حدود ۵ سانتی‌متر را ذکر می‌کند؛ پیش از استفاده علمی باید مشخص شود این عدد در چه محصول و روش ارزیابی گزارش شده و با epoch/منطقه منتخب سازگار است.
- **مجوز و دسترسی:** کاتالوگ Earth Engine و فراداده OpenTopography مجوز CC0 را ثبت کرده‌اند. با این حال، در زمان بررسی ۳ دسامبر ۲۰۲۶ صفحه سرویس OpenTopography دسترسی پردازش/دانلود را برای برخی حساب‌ها به دانشگاه‌های آمریکا، درخواست تأیید برای دانشگاهیان بین‌المللی یا عضویت OpenTopography+ محدود می‌کند؛ محدودیت دسترسی سرویس را با مجوز حقوقی داده اشتباه نگیرید. مسیر Earth Engine یا دانلود رسمی AHN را جداگانه بررسی کنید و مجوز/terms همان asset و provider را در manifest ذخیره کنید.
- **کاربرد TASER:** benchmark سطح زمین و سطح بالای اشیاء در raster 0.5 m؛ بررسی اینکه خطای DSM/DTM و کاهش رزولوشن چگونه footprint سایه را تغییر می‌دهد.
- **محدودیت:** به‌دلیل raster بودن، برای دیوار باریک/درختان ظریف ممکن است جزئیات کمتر از H3D point cloud داشته باشد. داده AHN4 هم به‌تنهایی حقیقت سایه در زمان تصویربرداری نیست.
- **نسخه/تاریخ دسترسی در این ممیزی:** فراداده بررسی شد؛ asset واقعی دانلود نشده است.

## ۳. USGS 3D Elevation Program (3DEP)

- **منبع:** [USGS 3DEP](https://www.usgs.gov/3d-elevation-program)، [Lidar Explorer/Data Delivery](https://www.usgs.gov/the-national-map-data-delivery/gis-data-download)، [Lidar Quality Levels](https://www.usgs.gov/3d-elevation-program/topographic-data-quality-levels-qls)، [2025 Lidar Base Specification tables](https://www.usgs.gov/ngp-standards-and-specifications/lidar-base-specification-tables).
- **نوع داده:** point cloud در قالب LAZ/LAS و محصولات DEM با تفکیک‌های گوناگون. فایل point cloud مختصات و واحد مکانی اصلی پروژه را حفظ می‌کند؛ EPSG واحد مشترک برای همه پروژه‌ها وجود ندارد.
- **دسترسی/مجوز:** محصولات 3DEP طبق USGS رایگان و public domain هستند. دانلود مستقیم از درگاه‌های staged/cloud و LidarExplorer امکان‌پذیر است؛ حجم‌های زیاد ممکن است از مسیرهای requester-pays در AWS هزینه انتقال داشته باشند.
- **کیفیت اسمی بر اساس جدول‌های 3DEP:**

| Quality Level | تراکم اسمی حداقل | فاصله پالس اسمی حداکثر | RMSE عمودی غیرپوشیده (NVA) | اندازه سلول DEM |
|---|---:|---:|---:|---:|
| QL0 | ۸ pulse/m² | ۰٫۳۵ m | ۰٫۰۵۰ m | ۰٫۵ m |
| QL1 | ۸ pulse/m² | ۰٫۳۵ m | ۰٫۱۰۰ m | ۰٫۵ m |
| QL2 | ۲ pulse/m² | ۰٫۷۱ m | ۰٫۱۰۰ m | ۱ m |
| QL3 | ۰٫۵ pulse/m² | ۱٫۴۱ m | ۰٫۲۰۰ m | ۲ m |

این مشخصه‌ها حداقل/معیار کیفیت collection هستند، نه تضمین دقت همه فایل‌های موجود در هر منطقه. مشخصات هر پروژه و تاریخ برداشت باید جداگانه بررسی شوند.
- **کاربرد TASER:** انتخاب چند پروژه با QLهای مختلف برای حساسیت نسبت به تراکم و دقت، مش‌سازی DSM/DTM و مقایسه وضوح.
- **محدودیت:** پوشش زمانی، QL و CRS از پروژه‌ای به پروژه دیگر تفاوت دارد؛ برای benchmark باید AOI، تاریخ survey، vertical datum، classification و metadata هر tile ثابت و مستند شوند.
- **نسخه/تاریخ دسترسی در این ممیزی:** صفحات مشخصات/دسترسی بررسی شدند؛ tile مشخصی دانلود نشده است.

## ۴. DALES — Dayton Annotated LiDAR Earth Scan

- **صفحه رسمی داده:** [DALES — University of Dayton](https://sites.google.com/a/udayton.edu/vasari1/research/earth-vision/dales).
- **مقاله معرفی:** Varney, N., Asari, V. K., & Graehling, Q. (2020), *DALES: A Large-scale Aerial LiDAR Data Set for Semantic Segmentation*, CVPR Workshops. [Open-access paper](https://openaccess.thecvf.com/content_CVPRW_2020/papers/w11/Varney_DALES_A_Large-Scale_Aerial_LiDAR_Data_Set_for_Semantic_Segmentation_CVPRW_2020_paper.pdf).
- **داده:** حدود ۵۰۵ میلیون نقطه برچسب‌خورده؛ ۴۰ tile با مساحت ۰٫۵ کیلومترمربع (مجموع حدود ۱۰ کیلومترمربع)؛ میانگین تراکم حدود ۵۰ نقطه بر مترمربع برای تمام returnها پس از فیلتر اولیه و حداقل ۲۰ نقطه/پالس‌مترمربع برای first return طبق مقاله.
- **کلاس‌ها:** ground، vegetation، cars، trucks، poles، power lines، fences و buildings؛ کلاس unknown نیز در فایل‌های داده وجود دارد و نباید در شمارش ۸ کلاس اصلی بی‌دقت ادغام شود.
- **CRS:** UTM Zone 10N، horizontal datum NAD83، vertical datum CGVD28 با Metro Vancouver Geoid. برای برخی فرمت‌های آماده‌شده، مختصات به گوشه tile انتقال یافته‌اند؛ استفاده از LAS اصلی ارجح است.
- **DEM همراه:** محصول bare-earth در مقاله با تفکیک یک متر ذکر شده است.
- **دسترسی:** فرم درخواست دانلود از صفحه رسمی؛ دانلود خودکار عمومی بدون درخواست/دریافت لینک تضمین‌شده نیست.
- **مجوز:** صفحه رسمی می‌گوید نسخه برچسب‌خورده تحت Creative Commons 3.0 با منع استفاده تجاری منتشر شده و برای استفاده تجاری باید با دانشگاه/مسئول مجموعه مکاتبه شود. متن دقیق مجوز و نسخه آن را پیش از بازتوزیع یا استفاده تجاری از خود بسته و صاحب داده تأیید کنید.
- **کاربرد TASER:** طبقه‌بندی و ساخت هندسه عوارض هوایی، به‌ویژه buildings و vegetation؛ تراکم متوسط برای بررسی کاهش چگالی و اشیای باریک.
- **محدودیت:** benchmark اصلی segmentation است، نه سایه خورشیدی؛ داده به یک منطقه و شرایط برداشت خاص محدود است؛ تصویرهای زمینه‌ای مقاله زمان‌هم‌زمان با LiDAR نیستند.
- **نسخه/تاریخ دسترسی در این ممیزی:** مقاله و صفحه رسمی بررسی شد؛ داده دانلود نشده است.

## اولویت پیشنهادی برای validation

1. **H3D** برای هندسه متراکم و mesh سه‌بعدی، مشروط به پذیرش شرایط دسترسی/مجوز.
2. **AHN4** برای یک benchmark raster ملی با تفکیک ۰٫۵ متر و کنترل CRS مشخص؛ مناسب برای آزمون حساسیت رزولوشن، نه جایگزین point-cloud خام.
3. **USGS 3DEP** برای sweep رسمی کیفیت‌های QL و کنترل پروژه‌محور؛ انتخاب AOI فقط بعد از بررسی metadata دقیق.
4. **DALES** برای طبقه‌بندی/ساخت هندسه عوارض و تحلیل اثر تراکم/کلاس‌ها، مشروط به شرایط غیرتجاری یا مجوز مستقل.

این چهار مجموعه مکمل یکدیگرند و نباید با یکدیگر «ground truth سایه» معرفی شوند.

## ابزار دریافت و ثبت منشأ داده

اسکریپت مستقل و بدون API Key:

- `validation/taser/dataset_fetch.py`
- تست‌ها: `tests/test_taser_dataset_fetch.py`
- اجرا با manifest کاربرساخته:
  `python validation/taser/dataset_fetch.py --manifest validation/taser/datasets/manifest.json --output-dir validation/taser/datasets/raw`

ویژگی‌ها: HTTPS، retry با backoff خطی، نوشتن موقت و atomic replace، SHA-256 اختیاری، اندازه مورد انتظار، cache بر اساس checksum/metadata، رد کردن فایل موجودِ تأییدنشده، و ثبت source URL، version، زمان UTC، حجم و checksum در sidecar JSON.

این downloader **کشف‌کننده خودکار داده نیست** و دسترسی ثبت‌نامی/درخواستی H3D یا DALES را دور نمی‌زند. URL دقیق asset باید از ارائه‌دهنده دریافت و به manifest وارد شود. در این دور manifest واقعی برای dataset عمومی تنظیم و دانلودی اجرا نشده است؛ بنابراین پوشه dataset حاوی داده پژوهشی دریافت‌شده نیست.

## پروتکل لازم پیش از ادعای LiDAR validation

برای هر asset، حداقل موارد زیر باید ثبت شوند:

- provider، نام مجموعه، ورژن/epoch، URL و زمان دانلود UTC؛
- license/access conditions و citation؛
- نام فایل، حجم، SHA-256؛
- فرمت LAS/LAZ/GeoTIFF/mesh و نسخه فرمت؛
- CRS افقی، vertical CRS/datum، واحدها و تبدیل‌ها؛
- survey date/time، sensor/platform و point density؛
- classification/return fields و قواعد حذف noise؛
- NoData handling و روش تولید DSM/DTM/mesh؛
- registration/checkpoint accuracy و covariances، در صورت وجود؛
- tile/AOI boundary و split ثابت train/validation/test؛
- provenance کد و commit پردازش.

برای validation فیزیکی سایه، در کنار هندسه باید تصاویر زمان‌مهرشده، وضعیت خورشید، اندازه‌گیری POA/pyranometer و در صورت ادعای توان، داده DC/AC هم‌زمان و مستقل جمع‌آوری شود.
