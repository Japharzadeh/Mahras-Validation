# بازتولیدپذیری

- نسخه Python هدف CI: 3.12.
- اسکریپت‌های intake از کتابخانه استاندارد Python استفاده می‌کنند.
- تحلیل نهایی ممکن است به NumPy، SciPy، pandas، matplotlib، rasterio، laspy و adapterهای Mahras/SolTrace نیاز داشته باشد؛ نسخه‌ها باید در اجرای موفق قفل و ثبت شوند.
- clone و اجرای محلی در این نوبت ممکن نشد؛ DNS محیط در دسترس نبود. نسخه واقعی Python و کتابخانه‌های نصب‌شده برای اجرای آزمایش گزارش نمی‌شود.

## اجرای دریافت
    python scripts/fetch/fetch_quadpack.py
    python scripts/fetch/fetch_bsrn.py --help
    python scripts/fetch/fetch_soltrace.py
    python scripts/fetch/fetch_ahn.py --help
    python scripts/fetch/fetch_pyuray.py

BSRN به DOI ماهانه مشخص، AHN به tile مشترک و URL رسمی دو epoch نیاز دارد. PyUray در نبود منبع هم‌هویت متوقف می‌شود.

## اجرای آزمون‌ها
    python scripts/run/run_external_validation.py --all

در نبود داده یا adapterهای تولیدی TASER/SolTrace، وضعیت BLOCKED ثبت می‌شود و عدد جایگزین تولید نمی‌شود. زمان اجرا تا اجرای CI واقعی نامعلوم است.

## محدودیت‌ها
- BSRN: تطبیق GHI/DNI/DHI، پرچم‌های کیفیت/آسمان و موقعیت گیرنده لازم است؛ وجود پرچم cloud-free برای هر LR مفروض نیست.
- SolTrace: beta است؛ قرارداد مختصات جدید X شرق، Y شمال، Z بالا باید رعایت شود.
- AHN: سرویس‌های قدیمی AHN3 از PDOK خارج شده‌اند؛ tile تاریخی هم‌مکان لازم است.
- PyUray: مخزن 404 و DOI متعلق به رکورد URAY است؛ مقایسه تا تأیید هویت متوقف است.
- TASER عمومی در مشخصات فعلی خورشید نقطه‌ای و گیرنده افقی دارد؛ مدل قرص خورشید محدود موجود نیست.
- کد Mahras خصوصی است؛ CI به secret خواندنی MAHRAS_READ_TOKEN نیاز دارد.

PASS فقط برای اجرای واقعی با ورودی معتبر و خروجی قابل ردیابی صادر می‌شود. BLOCKED به معنی اجرا نشدن آزمون علمی است؛ FAIL فقط پس از اجرای واقعی و نقض معیار از پیش تعیین‌شده صادر می‌شود.
