from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class WeatherPdfReportSourceTests(unittest.TestCase):
    def test_report_builder_contains_project_metadata_and_chart(self):
        source = (ROOT / "weather" / "report.py").read_text(encoding="utf-8")
        self.assertIn("گزارش فنی هواشناسی و تحلیل آماری", source)
        self.assertIn("مختصات UTM مرکز", source)
        self.assertIn("data:image/png;base64,", source)
        self.assertIn("QTextDocument.ResourceType.ImageResource", source)
        self.assertIn("QPageSize.PageSizeId.A4", source)
        self.assertIn("font-size:12pt", source)
        self.assertIn("font-size:18pt", source)
        self.assertIn("page-break-before:always", source)
        self.assertIn("max-height:170mm", source)
        self.assertIn('QFont("Noto Sans Arabic", 11)', source)

    def test_weibull_report_explains_estimation_and_goodness_of_fit(self):
        source = (ROOT / "weather" / "report.py").read_text(encoding="utf-8")
        self.assertIn("بیشینه‌سازی درست‌نمایی (MLE)", source)
        self.assertIn("بوت‌استرپ پارامتری", source)
        self.assertIn("تابع توزیع تجمعی", source)
        self.assertIn("نمونه‌های صفر", source)
        self.assertIn("اثبات‌کنندهٔ Weibull بودن داده نیست", source)

    def test_dialog_exports_the_current_analysis_and_selected_date_range(self):
        source = (ROOT / "weather" / "dialog.py").read_text(encoding="utf-8")
        self.assertIn('QPushButton("گزارش فنی PDF")', source)
        self.assertIn("start_date=start", source)
        self.assertIn("end_date=end", source)
        self.assertIn("chart_pngs=charts", source)
        self.assertIn("write_weather_pdf(path, html)", source)
        self.assertIn("axis.title.set_fontsize(17)", source)
        self.assertIn("axis.tick_params(axis=\"both\", labelsize=12)", source)
        self.assertIn("Figure(figsize=(9,6),tight_layout=True)", source)
        self.assertIn("analyze_wind_sectors(", source)
        self.assertIn("wind_energy_kwh_m2", source)
        self.assertIn("تحلیل جهت باد و انرژی به تفکیک", source)


if __name__ == "__main__":
    unittest.main()
