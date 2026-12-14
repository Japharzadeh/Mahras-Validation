# فرهنگ داده Stage 04

## stage04_case_summary.csv

هر سطر یک صحنه LiDAR است (شش سطر). فیلدهای اصلی:

- `scene_id`: شناسه ثابت صحنه/جهت خورشید.
- `triangles`: تعداد مثلث‌های ساخته‌شده از DSM.
- `cell_size_m`: تفکیک مکانی DSM.
- `stage02_uniform_reference_fraction`: کسر سایه مرجع عددی Stage 02.
- `naive_footprint_sum_fraction`: جمع مساحت footprintهای clipped قبل از union، تقسیم بر مساحت گیرنده؛ ممکن است به‌دلیل هم‌پوشانی از 1 بیشتر شود.
- `A_geos_union_fraction`: مساحت اجتماع GEOS تقسیم بر مساحت گیرنده.
- `A_abs_difference_vs_stage02`: اختلاف مطلق A با مرجع Stage 02.
- `A_overlap_reduction_percent`: سهم بیش‌شماری هم‌پوشانی که union حذف کرده است.
- `AplusB_quadtree_fraction`: برآورد چهاردرختی مرزمحور از اجتماع A.
- `AplusB_abs_difference_vs_A`: اختلاف مطلق برآورد A+B با GEOS.
- `AplusB_unresolved_area_bound_fraction`: کران محافظه‌کارانه مساحت سلول‌های مرزی حل‌نشده، نرمال‌شده بر مساحت گیرنده.
- `AplusB_max_depth`, `AplusB_indicator_evaluations`, `AplusB_runtime_seconds`: عمق، تعداد ارزیابی indicator و زمان اجرای چهاردرختی.
- `boundary_samples`, `boundary_switches`, `boundary_membership_mismatches`: تعداد نمونه‌های دو سوی مرز، تغییر وضعیت‌ها و ناسازگاری membership داخلی.
- `GenzMalik_fraction`, `GenzMalik_status`, `GenzMalik_abs_difference_vs_A`: خروجی cubature، وضعیت و اختلاف با GEOS.
- `GenzMalik_estimated_error_fraction`, `GenzMalik_function_evaluations`, `GenzMalik_subdivisions`: برآورد خطای داخلی، تعداد ارزیابی تابع و subdivisions.
- `GenzMalik_runtime_median_seconds`, `GenzMalik_runtime_repetitions`: میانه زمان و تعداد تکرار.
- `GEOS_project_clip_union_runtime_median_seconds`, `GEOS_runtime_repetitions`: میانه زمان end-to-end روش A و تعداد تکرار.

## stage04_raw_measurements.csv

هر سطر یک مشاهده خام زمان‌گیری/تشخیصی است (67 ردیف داده):
- `scene_id`, `method`, `repetition`: صحنه، روش و شماره تکرار.
- `runtime_seconds`: زمان ثبت‌شده بر حسب ثانیه.
- `estimate_fraction`: برآورد کسر سایه در صورت وجود.
- `secondary_fraction`: کمیت ثانویه؛ برای GEOS جمع خام footprint، برای boundary probe نرخ تغییر وضعیت.
- `function_evaluations`, `subdivisions`: شمار ارزیابی و subdivision/cell count، بسته به روش.
- `estimated_error_fraction`: کران/برآورد خطای ثبت‌شده برای روش.
- `status`: اعتبار GEOS، عمق quadtree، وضعیت همگرایی یا diagnostic شمارش mismatch.

## stage04_aggregate_metrics.json

معیارهای تجمیعی MAE/RMSE/max، تعداد نمونه‌های مرزی و تعداد تکرارهای زمان‌گیری را نگه می‌دارد. MAE/RMSE برای هر مقایسه فقط روی دامنه‌های اعلام‌شده محاسبه شده‌اند؛ دامنه خالی Genz–Malik وارد مجموعه پنج‌تایی غیرتهی نشده است.

## stage04_input_manifest.json

برای 13 ورودی موردنیاز، مسیر نسبی، SHA-256 و اندازه بایت ثبت شده است: شش JSON هندسه، شش NPZ پردازش‌شده DSM و یک CSV مرجع Stage 02. این فایل hashها را ثبت می‌کند؛ خود NPZها در مخزن عمومی منتشر نشده‌اند.
