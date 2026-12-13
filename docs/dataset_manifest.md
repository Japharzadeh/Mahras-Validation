# مانیفست منابع داده

تاریخ: 2026-12-13. داده‌های خام حجیم فقط در Artifactهای CI نگهداری می‌شوند و به Git commit نمی‌شوند.

| منبع | مرجع/انتخاب | روش دریافت | وضعیت و محدودیت |
|---|---|---|---|
| QUADPACK | John Burkardt QUADPACK test package | سه فایل upstream با URL نهایی، اندازه و SHA-256 | در CI دریافت و هش‌ها پیش از آزمون عددی بررسی می‌شوند. آزمون مرجع مستقل است و هنوز adapter خصوصی TASER نیست. |
| BSRN | Cabauw، دسامبر 2025، DOI: 10.1594/PANGAEA.989868 | PANGAEA tab-delimited export با Accept: text/tab-separated-values | دریافت در CI امتحان می‌شود. مجموعه شامل SWD/DIR/DIF است؛ flags کیفیت/ابر در آزمون closure فعلی ادعا نمی‌شود. مجوز BSRN-1.0 و استناد DOI الزامی است. |
| SolTrace | NLR-SolTrace، tag v4.0.0-beta | GitHub source archive، SHA-256، سپس CMake CPU build و CTest | build upstream مستقل؛ مقایسه matched-scene با TASER هنوز انجام نشده. مجوز سفارشی NREL/Alliance؛ بندهای redistribution و پژوهشگر باید رعایت شوند. |
| AHN3/AHN4 | tile 38EZ1 شامل Cabauw، DSM نیم‌متری | آرشیوهای AHN3 و AHN4 از basisdata.nl؛ استخراج GeoTIFF و بررسی CRS/transform/shape | دریافت در CI امتحان می‌شود. اگر رسترها دقیقاً هم‌مرجع نباشند، محاسبه متوقف می‌شود. مقایسه فعلی DSM sensitivity است، نه shadow fraction. AHN3/4 با CC0 معرفی شده‌اند. |
| PyUray | مخزن اعلامی sj-mei/PyUray در برابر DOI 10.5281/zenodo.22153465 | بررسی هویت/مجوز | هویت تطبیق ندارد: GitHub قبلاً 404 و DOI مربوط به URAY v1.0 با copyright اختصاصی است. جایگزینی خودکار یا ادعای مجوز باز مجاز نیست. |

## مرجع جغرافیایی
- Cabauw BSRN: 51.968°N, 4.928°E.
- GeoTiles tile 38EZ1 فهرست شهرها و نواحی شامل Cabauw را نشان می‌دهد.
- AHN3/AHN4 در نسخه‌های اصلی از محصولات 2014–2019 و 2020–2022 هستند؛ نسخه‌های تاریخی AHN3 از سرویس قدیمی PDOK خارج شده‌اند، بنابراین مسیر archive استفاده می‌شود.

هر اجرای موفق باید URL نهایی، timestamp UTC، حجم بایت، SHA-256 و شناسه منبع را در manifest ذخیره کند. نبود داده/مجوز/adapter با BLOCKED ثبت می‌شود و هیچ عدد ساختگی تولید نمی‌شود.
