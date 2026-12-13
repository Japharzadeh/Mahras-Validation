# بازتولیدپذیری

## محیط CI
- Python: 3.12
- وابستگی‌های عددی: NumPy، SciPy و Rasterio؛ نسخه واقعی نصب‌شده باید از لاگ اجرای Actions قابل استخراج باشد.
- SolTrace: CMake و کامپایلر C++17 روی Ubuntu؛ ساخت CPU core با GUI، Embree و OptiX خاموش.
- داده خام در Git commit نمی‌شود؛ خروجی‌ها در Artifact با ماندگاری 90 روز ذخیره می‌شوند.

## اجرای QUADPACK
    python scripts/fetch/fetch_quadpack.py
    python scripts/run/run_quadpack.py

Runner چهار انتگرال تحلیلی مرجع و 96 نمونه parent/child را اجرا می‌کند. فایل‌های upstream با اندازه و SHA-256 کنترل می‌شوند. ضریب Spearman بین اختلاف والد-فرزند و خطای واقعی فرزند گزارش می‌شود. این benchmark از scipy.integrate.quad با backend مبتنی بر QUADPACK استفاده می‌کند و هنوز adapter تولیدی TASER نیست.

## اجرای BSRN
    python scripts/fetch/fetch_bsrn.py
    python scripts/run/run_bsrn.py

مجموعه داده منتخب: Cabauw، دسامبر 2025، DOI 10.1594/PANGAEA.989868. تحلیل، با تقریب NOAA برای زاویه سمت‌الرأس خورشید، باقیمانده SWD - (DIR*cos(zenith)+DIF) را محاسبه می‌کند. این آزمون، کیفیت‌پرچم رسمی یا cloud-free screening را جایگزین نمی‌کند و shadow fraction محاسبه نمی‌کند.

## اجرای SolTrace
    python scripts/fetch/fetch_soltrace.py
    python scripts/run/run_soltrace.py

سورس tag v4.0.0-beta دریافت، هش و مجوز بررسی می‌شود؛ سپس CPU core ساخته و CTest اجرا می‌شود. این کار مقایسه matched-scene با TASER نیست.

## اجرای AHN3/AHN4
    python scripts/fetch/fetch_ahn.py
    python scripts/run/run_ahn.py

tile 38EZ1 شامل Cabauw انتخاب شده است. دو DSM نیم‌متری باید CRS، transform و ابعاد دقیقاً یکسان داشته باشند. در غیر این صورت مقایسه خودکار متوقف می‌شود. خروجی فعلی شاخص‌های اختلاف DSM است، نه اختلاف shadow fraction.

## PyUray
    python scripts/fetch/fetch_pyuray.py

مخزن اعلام‌شده 404 و DOI 10.5281/zenodo.22153465 مربوط به URAY v1.0 است. این دو منبع بدون تأیید مالک یک نرم‌افزار واحد فرض نمی‌شوند.

## محدودیت‌های باقی‌مانده
- دسترسی read-only به مخزن خصوصی Mahras از طریق GitHub Actions secret با نام MAHRAS_READ_TOKEN لازم است.
- adapter واقعی TASER برای اجرای مقایسه‌ها باید به CI متصل شود.
- finite solar disc/penumbra در نسخه عمومی فعلی TASER موجود نیست.
- اجرای PyUray تا احراز هویت و مجوز منبع متوقف است.

PASS فقط به معنای موفقیت آزمون مشخص‌شده در scope همان آزمون است؛ به معنای تأیید کلی TASER نیست. BLOCKED به معنی نبود ورودی/مجوز/adapter و عدم اجرای آزمون علمی است.
