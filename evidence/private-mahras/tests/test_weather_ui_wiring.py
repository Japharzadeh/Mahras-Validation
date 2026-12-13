from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class WeatherGuiWiringTests(unittest.TestCase):
    def test_toolbar_has_visible_weather_ai_button(self):
        source = (ROOT / "wind" / "main_ui.py").read_text(encoding="utf-8")
        self.assertIn('self.btnWeatherAI = QPushButton(self.dockWidgetContents_6)', source)
        self.assertIn('self.btnWeatherAI.setObjectName(u"btnWeatherAI")', source)
        self.assertIn('self.btnWeatherAI.setText(QCoreApplication.translate("MainWindow", u"آب‌وهوا و AI", None))', source)

    def test_toolbar_button_opens_integrated_weather_dialog(self):
        source = (ROOT / "main.py").read_text(encoding="utf-8")
        self.assertIn('self.btnWeatherAI = self.window.findChild(QPushButton, "btnWeatherAI")', source)
        self.assertIn('self.btnWeatherAI.clicked.connect(self.open_weather_analysis)', source)
        self.assertIn('store = WeatherStore()', source)
        self.assertIn('dialog = WeatherAnalysisDialog(self.window, location, store)', source)

    def test_station_import_and_physical_settings_are_reachable(self):
        weather_dialog = (ROOT / "weather" / "dialog.py").read_text(encoding="utf-8")
        station_dialog = (ROOT / "weather" / "station_dialog.py").read_text(encoding="utf-8")
        self.assertIn('self.station_data_button = QPushButton("ورود داده ایستگاه و پارامترهای فیزیکی")', weather_dialog)
        self.assertIn('self.station_data_button.clicked.connect(self._open_station_data)', weather_dialog)
        self.assertIn('dialog = StationDataDialog(self, self.location.site_id, self.store.path)', weather_dialog)
        self.assertIn('self.import_button.clicked.connect(self.import_file)', station_dialog)
        self.assertIn('save.clicked.connect(self.save_parameters)', station_dialog)

    def test_weather_dialog_exposes_empirical_wind_speed_distribution(self):
        source = (ROOT / "weather" / "dialog.py").read_text(encoding="utf-8")
        self.assertIn('self.chart_mode.addItem("توزیع تجربی / فراوانی", "distribution")', source)
        self.assertIn('self.chart_mode.addItem("برازش توزیع Weibull", "weibull")', source)
        self.assertIn("fit_weibull(values, bootstrap_samples=199)", source)
        self.assertIn("from weather.weibull import fit_weibull, weibull_pdf", source)
        self.assertIn('self.chart_mode.currentIndexChanged.connect(self._redraw)', source)
        self.assertIn('speed_keys = {"wind_speed_10m", "wind_speed_100m", "wind_gusts_10m"}', source)
        self.assertIn('تعداد نمونه معتبر:', source)
        self.assertIn('تعداد نمونه در هر بازه', source)
        self.assertIn('ax.annotate(', source)

    def test_weather_dialog_exposes_pdf_report_export(self):
        source = (ROOT / "weather" / "dialog.py").read_text(encoding="utf-8")
        report = (ROOT / "weather" / "report.py").read_text(encoding="utf-8")
        self.assertIn('QPushButton("گزارش فنی PDF")', source)
        self.assertIn('self.pdf_button.clicked.connect(self._export_pdf_report)', source)
        self.assertIn("build_weather_report_html(", source)
        self.assertIn("write_weather_pdf(path, html)", source)
        self.assertIn("برازش توزیع Weibull", report)
        self.assertIn("بوت‌استرپ پارامتری", report)
        self.assertIn("QPageSize.PageSizeId.A4", report)

    def test_weather_dialog_exposes_directional_wind_energy_turbulence_and_dem_analysis(self):
        source = (ROOT / "weather" / "dialog.py").read_text(encoding="utf-8")
        directional = (ROOT / "weather" / "directional.py").read_text(encoding="utf-8")
        self.assertIn('self.chart_mode.addItem("تحلیل جهت باد و انرژی سکتوری", "wind_sector")', source)
        self.assertIn('self.sector_count.setValue(16)', source)
        self.assertIn('self.sector_table = QTableWidget(0, 13)', source)
        self.assertIn('load_site_dem(self.location.site_id)', source)
        self.assertIn('FROM station_observations AS o', source)
        self.assertIn('b.source_type = \'station_observation\'', source)
        self.assertIn('turbulence_records=self._get_directional_turbulence_records()', source)
        self.assertIn('terrain_data=self._get_directional_terrain_data()', source)
        self.assertIn('energy_is_turbine_electricity', directional)
        self.assertIn('calculate_sector_turbulence', directional)
        self.assertIn('_terrain_sector_metrics', directional)
        self.assertIn('moist_air_density', directional)
        self.assertIn('humidity_used_fraction', directional)
        self.assertIn('relative_humidity_2m', directional)

    def test_turbulence_analysis_offers_matching_dem_download_when_missing(self):
        source = (ROOT / "main.py").read_text(encoding="utf-8")
        self.assertIn("load_site_dem(location.site_id)", source)
        self.assertIn("from dialogs.topography_dialog import TopographyDialog", source)
        self.assertIn("dialog = TopographyDialog(self.grid_view, parent=self.window)", source)
        self.assertIn("dialog.exec()", source)
        self.assertIn("metadata.get(\"site_id\") != location.site_id", source)
        self.assertIn("metadata.get(\"coordinate_crs\")", source)
        self.assertIn("آیا اکنون DEM همین محدوده را از سرویس ارتفاع مهراس دریافت کنم؟", source)

    def test_aerodynamic_simulation_uses_validated_hourly_weather_snapshot(self):
        weather_dialog = (ROOT / "weather" / "dialog.py").read_text(encoding="utf-8")
        main_source = (ROOT / "main.py").read_text(encoding="utf-8")
        self.assertIn("build_weather_simulation_input(", weather_dialog)
        self.assertIn("self.simulation_input_ready.emit(snapshot)", weather_dialog)
        self.assertIn('آماده‌سازی ورودی ساعتی شبیه‌سازی آیرودینامیکی', weather_dialog)
        self.assertNotIn("اعمال میانگین باد به شبیه‌سازی", weather_dialog)
        self.assertIn("dialog.simulation_input_ready.connect(self._set_weather_simulation_input)", main_source)
        self.assertIn("self.pending_weather_simulation_input = snapshot", main_source)

    def test_integrated_dialog_exposes_soiling_controls_and_forecast_action(self):
        source = (ROOT / "weather" / "dialog.py").read_text(encoding="utf-8")
        self.assertIn('self.integrated_button = QPushButton("پیش‌بینی یکپارچهٔ آلودگی و رسوب")', source)
        self.assertIn('self.integrated_button.clicked.connect(self._start_integrated_analysis)', source)
        self.assertIn('self.surface_tilt = QDoubleSpinBox()', source)
        self.assertIn('self.last_clean_date = self._date_edit', source)
        self.assertIn('self.soiling_report = QPlainTextEdit()', source)
        self.assertIn('QApplication.primaryScreen()', source)


if __name__ == "__main__":
    unittest.main()
