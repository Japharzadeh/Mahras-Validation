# گزارش نهایی اعتبارسنجی منابع خارجی

تاریخ: 2026-12-13

## تغییرات اجرایی جدید
- QUADPACK: runner پیش‌نیازمحور با آزمون عددی جایگزین شد. چهار انتگرال تحلیلی مرجع و 96 نمونه parent/child به همراه Spearman correlation اجرا می‌شوند. فایل‌های upstream قبل از آزمون با اندازه و SHA-256 تأیید می‌شوند.
- BSRN: ایستگاه Cabauw و ماه دسامبر 2025 با DOI رسمی PANGAEA برابر 10.1594/PANGAEA.989868 انتخاب شد. اسکریپت دریافت و تحلیل closure بین SWD و DIR*cos(zenith)+DIF اضافه شد.
- AHN3/AHN4: tile مشترک 38EZ1 شامل Cabauw انتخاب شد. دریافت DSM نیم‌متری و تحلیل اختلاف ارتفاع پس از تأیید CRS، transform و ابعاد اضافه شد.
- SolTrace: اسکریپت build و CTest هسته CPU برای tag v4.0.0-beta اضافه شد؛ GUI، Embree و OptiX غیرفعال‌اند.
- PyUray: اختلاف هویت منبع همچنان مسدود است. DOI معرفی‌شده به URAY v1.0 با copyright اختصاصی اشاره دارد و نمی‌توان آن را PyUray فرض کرد.

## مرزهای علمی مهم
- QUADPACK benchmark از SciPy/QUADPACK و انتگرال‌های تحلیلی استفاده می‌کند. این آزمون، adapter تولیدی TASER را فراخوانی نمی‌کند.
- BSRN closure diagnostic از SWD/DIR/DIF استفاده می‌کند؛ این تحلیل معادل اعمال quality flags رسمی، انتخاب cloud-free data یا محاسبه shadow fraction نیست.
- AHN3/AHN4 اختلاف DSM را می‌سنجد؛ shadow fraction و حساسیت الگوریتم TASER هنوز محاسبه نشده‌اند.
- SolTrace build/CTest آزمون upstream است؛ matched-scene و مقایسه عددی با TASER هنوز انجام نشده است.
- PyUray تا زمانی که نویسنده/مالک هویت مخزن و مجوز را تأیید نکند، قابل جایگزینی با URAY نیست.

## CI
Workflow جدید هر چهار بخش قابل اجرا را اجرا می‌کند و تمام خروجی‌ها را در Artifact نگه می‌دارد. دریافت BSRN و AHN در صورت منع دسترسی به‌صورت BLOCKED ثبت می‌شود؛ خطای QUADPACK یا build/CTest SolTrace اجرای اصلی CI را ناموفق می‌کند. آخرین run و Artifact پس از تکمیل اجرای GitHub Actions باید به این گزارش افزوده شود.

## موانع باقیمانده برای اعتبارسنجی کامل TASER
1. secret خواندنی MAHRAS_READ_TOKEN برای دسترسی CI به مخزن خصوصی Mahras؛ این secret باید توسط مالک در GitHub Actions تنظیم شود.
2. adapterهای واقعی TASER برای اجرای مقایسه روی ورودی‌های QUADPACK، BSRN، AHN و SolTrace.
3. توسعه finite-solar-disc/penumbra برای مقایسه PyUray/URAY؛ مدل عمومی TASER فعلی خورشید نقطه‌ای است.
4. تأیید هویت و شرایط استفاده PyUray از منبع اصلی.
5. تکرار آزمون‌ها روی مجموعه‌های مستقل و گزارش uncertainty/ablation مناسب مقاله.

این شاخه اجرای CI و آزمون‌های مرجع مستقل را تکمیل می‌کند؛ اما تا رفع موانع بالا، عنوان «اعتبارسنجی علمی کامل TASER» صحیح نیست.
