from __future__ import annotations
import math
import os
import csv
import logging
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timedelta
from html import escape as html_escape
import numpy as np
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT as NavigationToolbar
from matplotlib.backends.backend_pdf import PdfPages
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QFileDialog,QMessageBox,QTabWidget,QWidget,QTextBrowser
from PySide6.QtCore import QThread, Signal
from solar.solar_position import calculate_solar_position
from solar.obstacle_shadow_geometry import (
    panel_is_shadowed,
    panel_sample_points,
    panel_shadow_fraction,
    panels_shadow_fractions,
    panel_surface_normal,
    recommended_panel_grid_size,
    true_to_grid_azimuth,
    normalize_panel_irradiance_integral,
)
from utils.matplotlib_text import install_matplotlib_text_support

install_matplotlib_text_support()

MONTHS=("ژانویه","فوریه","مارس","آوریل","مه","ژوئن","ژوئیه","اوت","سپتامبر","اکتبر","نوامبر","دسامبر")

def _num(v, default=np.nan):
    try:
        x=float(v)
        return x if math.isfinite(x) else default
    except (TypeError,ValueError,OverflowError):
        return default

def _normal(tilt,azimuth):
    t=math.radians(min(90,max(0,_num(tilt,20))))
    a=math.radians(_num(azimuth,180)%360)
    return np.array([math.sin(t)*math.sin(a),math.sin(t)*math.cos(a),math.cos(t)])

def _blocked(panel,obstacle,azimuth,elevation):
    """Boolean compatibility wrapper around full panel-area prism tracing."""
    return panel_is_shadowed(panel, obstacle, azimuth, elevation)


def _panel_shadow_fraction(panel,obstacles,azimuth,elevation,samples=None):
    return panel_shadow_fraction(
        panel, obstacles, azimuth, elevation, samples=samples
    )

_SHADOW_WORKER_CONTEXT = None


def _init_shadow_worker(panels, geometry_panels, normals, panel_samples, obstacles):
    global _SHADOW_WORKER_CONTEXT
    _SHADOW_WORKER_CONTEXT = (panels, geometry_panels, normals, panel_samples, obstacles)


def _process_shadow_chunk(daylight_rows):
    panels, geometry_panels, normals, panel_samples, obstacles = _SHADOW_WORKER_CONTEXT
    monthly = {
        month: {"month": month, "name": MONTHS[month - 1],
                "unshaded": 0.0, "shaded": 0.0, "blocked_hours": 0,
                "hours": {}, "valid_hours": 0, "panel_hourly": []}
        for month in range(1, 13)
    }
    for stamp, ghi, dni, dhi, grid_azimuth, elevation in daylight_rows:
        er, ar = math.radians(elevation), math.radians(grid_azimuth)
        sv = np.array([math.cos(er)*math.sin(ar), math.cos(er)*math.cos(ar), math.sin(er)])
        month = monthly[stamp.month]
        bucket = month["hours"].setdefault(stamp.hour, [0.0]*6)
        # Shared by every panel for this timestamp; OBJ projection depends on
        # the sun vector and obstacle, not on the receiving panel.
        prepared_obstacle_cache = {}
        shade_fractions = panels_shadow_fractions(
            geometry_panels, obstacles, grid_azimuth, elevation,
            samples_list=panel_samples, prepared_cache=prepared_obstacle_cache,
        )
        for panel_index, (panel, geometry_panel, normal, samples, shade_fraction) in enumerate(zip(
            panels, geometry_panels, normals, panel_samples, shade_fractions
        )):
            cos_aoi = float(np.dot(normal, sv))
            direct = dni * max(0.0, cos_aoi)
            absolute_tilt = math.acos(float(np.clip(normal[2], -1.0, 1.0)))
            diffuse = dhi * (1 + math.cos(absolute_tilt)) / 2
            ground = ghi * 0.2 * (1 - math.cos(absolute_tilt)) / 2
            base = direct + diffuse + ground
            effective = direct * (1.0-shade_fraction) + diffuse + ground
            panel_area = max(0.01, _num(panel.get("width_m"),1.0)*_num(panel.get("depth_m"),0.6))
            month["unshaded"] += base * panel_area
            month["shaded"] += effective * panel_area
            month["blocked_hours"] += int(shade_fraction > 0.0 and direct > 0)
            bucket[0] += base
            bucket[1] += effective
            bucket[2] += math.degrees(math.acos(min(1.0,max(-1.0,cos_aoi))))
            bucket[3] += 1
            bucket[4] += shade_fraction * panel_area
            bucket[5] += panel_area
            month["valid_hours"] += 1
            month["panel_hourly"].append({
                "timestamp_local": stamp.isoformat(sep=" "),
                "panel_id": str(panel.get("id") or panel.get("uuid") or ""),
                "panel_name": str(panel.get("name") or panel.get("id") or f"پنل {panel_index + 1}"),
                "panel_x_m": _num(panel.get("x")),
                "panel_y_m": _num(panel.get("y")),
                "panel_z_m": _num(panel.get("z")),
                "panel_width_m": _num(panel.get("width_m"), 1.0),
                "panel_depth_m": _num(panel.get("depth_m"), 0.6),
                "panel_area_m2": panel_area,
                "panel_tilt_deg": _num(panel.get("tilt"), 20.0),
                "panel_azimuth_deg": _num(panel.get("azimuth"), 180.0),
                "panel_power_w": _num(panel.get("power_w")),
                "sun_azimuth_grid_deg": grid_azimuth,
                "sun_elevation_deg": elevation,
                "ghi_w_m2": ghi, "dni_w_m2": dni, "dhi_w_m2": dhi,
                "aoi_deg": math.degrees(math.acos(float(np.clip(cos_aoi, -1.0, 1.0)))),
                "direct_poa_unshaded_w_m2": direct,
                "direct_poa_effective_w_m2": direct * (1.0 - shade_fraction),
                "diffuse_poa_w_m2": diffuse,
                "ground_reflected_poa_w_m2": ground,
                "poa_unshaded_w_m2": base,
                "poa_effective_w_m2": effective,
                "shade_fraction": shade_fraction,
                "shade_percent": 100.0 * shade_fraction,
                "unshaded_area_m2": panel_area * (1.0 - shade_fraction),
                "shaded_area_m2": panel_area * shade_fraction,
                "direct_irradiance_loss_w_m2": direct * shade_fraction,
                "poa_irradiance_loss_w_m2": direct * shade_fraction,
                "estimated_direct_energy_loss_wh": direct * shade_fraction * panel_area,
                "estimated_poa_energy_wh_unshaded": base * panel_area,
                "estimated_poa_energy_wh_effective": effective * panel_area,
                "estimated_poa_energy_loss_wh": (base - effective) * panel_area,
                "daylight": True,
                "shadow_status": "CALCULATED",
            })
    return monthly


def _merge_shadow_months(target, source):
    for month in range(1,13):
        dst, src = target[month], source[month]
        for key in ("unshaded","shaded","blocked_hours","valid_hours"):
            dst[key] += src[key]
        dst["panel_hourly"].extend(src.get("panel_hourly", []))
        for hour, values in src["hours"].items():
            bucket = dst["hours"].setdefault(hour,[0.0]*6)
            for index,value in enumerate(values):
                bucket[index] += value


def _process_shadow_chunk_local(daylight_rows, panels, geometry_panels, normals, panel_samples, obstacles):
    global _SHADOW_WORKER_CONTEXT
    previous = _SHADOW_WORKER_CONTEXT
    _SHADOW_WORKER_CONTEXT = (panels,geometry_panels,normals,panel_samples,obstacles)
    try:
        return _process_shadow_chunk(daylight_rows)
    finally:
        _SHADOW_WORKER_CONTEXT = previous


def calculate_monthly_shadow_analysis(
    records, timezone_name, latitude, longitude, panels, obstacles,
    progress=None, utm_zone=None,
):
    if not panels: raise ValueError("هیچ پنل خورشیدی برای تحلیل وجود ندارد.")
    if not records: raise ValueError("دادهٔ هواشناسی ساعتی در دسترس نیست.")
    valid=[]
    for row in records:
        try: stamp=datetime.fromisoformat(str(row["timestamp"]))
        except (KeyError,TypeError,ValueError): continue
        ghi,dni,dhi=(_num(row.get(k)) for k in ("shortwave_radiation","direct_normal_irradiance","diffuse_radiation"))
        if all(math.isfinite(x) for x in (ghi,dni,dhi)):
            valid.append((stamp,max(0,ghi),max(0,dni),max(0,dhi)))
    if not valid: raise ValueError("مقادیر معتبر GHI، DNI و DHI در داده‌های هواشناسی پیدا نشد.")
    # Convert ground-array azimuths from true north to the same UTM grid
    # north used by the obstacle coordinates. Roof-attached panels carry a
    # world-frame roof normal and a building-local azimuth, so their saved
    # local azimuth must not be converted a second time.
    geometry_panels=[]
    for panel in panels:
        geometry_panel=dict(panel)
        if not bool(panel.get("roof_anchor", False)):
            geometry_panel["azimuth"]=true_to_grid_azimuth(
                _num(panel.get("azimuth"),180.0),
                latitude,longitude,utm_zone,
            )
        geometry_panels.append(geometry_panel)
    normals=[panel_surface_normal(panel) for panel in geometry_panels]
    total_panel_area = sum(
        max(0.01, _num(panel.get("width_m"),1.0)*_num(panel.get("depth_m"),0.6))
        for panel in panels
    )
    # Panel samples are fixed in world coordinates; only the solar ray changes
    # hourly. Grid density adapts to the smallest obstacle so narrow rooftop
    # objects are not missed by a coarse centre-point approximation.
    panel_samples=[
        panel_sample_points(
            panel, grid_size=recommended_panel_grid_size(panel, obstacles)
        )
        for panel in geometry_panels
    ]
    # Night intervals are discarded before ray tracing and before work is
    # submitted to worker processes.
    daylight_rows=[]
    valid_count=len(valid)
    if progress is not None:
        progress(0,valid_count,"daylight_scan")
    for index,(stamp,ghi,dni,dhi) in enumerate(valid, start=1):
        sun=calculate_solar_position(
            stamp+timedelta(minutes=30),float(latitude),float(longitude),timezone_name
        )
        if sun.daylight and sun.elevation_deg > 0:
            grid_azimuth=true_to_grid_azimuth(
                sun.azimuth_deg,latitude,longitude,utm_zone
            )
            daylight_rows.append((stamp,ghi,dni,dhi,grid_azimuth,sun.elevation_deg))
        if progress is not None and (index == valid_count or index % max(1,valid_count//100) == 0):
            progress(index,valid_count,"daylight_scan")

    # Preserve month identity in the parent accumulator: worker results are
    # merged into these dictionaries, and _merge_shadow_months intentionally
    # merges numeric aggregates only. The report UI and PDF exporter require
    # both the numeric month and its localized display name.
    months={
        month:{"month":month,"name":MONTHS[month-1],
               "unshaded":0.0,"shaded":0.0,"blocked_hours":0,
               "hours":{},"valid_hours":0,"panel_hourly":[]}
        for month in range(1,13)
    }
    # Use every physical core for the CPU-bound ray/triangle workload.
    # Logical hyperthreads are deliberately not treated as additional cores:
    # oversubscribing them can increase memory pressure without improving
    # geometric throughput. Qt remains responsive because this runs in its
    # dedicated QThread and workers are separate processes.
    try:
        import psutil
        physical_cores = psutil.cpu_count(logical=False)
    except Exception:
        physical_cores = None
    logical_cpus = os.cpu_count() or 2
    usable_cores = physical_cores or max(1, (logical_cpus + 1) // 2)
    worker_count=max(1,min(usable_cores,max(1,len(daylight_rows))))
    parallel_workers = 0
    if progress is not None:
        progress(0,max(1,len(daylight_rows)),"ray_tracing")
    if daylight_rows:
        if worker_count <= 1 or len(daylight_rows) < 8:
            _merge_shadow_months(months,_process_shadow_chunk_local(
                daylight_rows,panels,geometry_panels,normals,panel_samples,obstacles
            ))
            if progress is not None:
                progress(len(daylight_rows),len(daylight_rows),"ray_tracing")
        else:
            parallel_workers = worker_count
            # Keep at least eight tasks per worker for load balancing while
            # avoiding thousands of tiny futures and their scheduling overhead.
            chunk_size=min(48,max(1,(len(daylight_rows)+worker_count*8-1)//(worker_count*8)))
            chunks=[daylight_rows[i:i+chunk_size] for i in range(0,len(daylight_rows),chunk_size)]
            completed_hours=0
            with ProcessPoolExecutor(
                max_workers=worker_count,
                initializer=_init_shadow_worker,
                initargs=(panels,geometry_panels,normals,panel_samples,obstacles),
            ) as executor:
                future_chunks={executor.submit(_process_shadow_chunk,chunk):len(chunk) for chunk in chunks}
                for future in as_completed(future_chunks):
                    _merge_shadow_months(months,future.result())
                    completed_hours += future_chunks[future]
                    if progress is not None:
                        progress(completed_hours,len(daylight_rows),"ray_tracing")
    output=[]
    for m in months.values():
        area_weighted_base,area_weighted_shaded=m["unshaded"],m["shaded"]
        m["loss_percent"]=(
            100*(area_weighted_base-area_weighted_shaded)/area_weighted_base
            if area_weighted_base>0 else 0.
        )
        # Convert summed hourly W/m² × panel-area × hour back to an
        # array-area-normalized irradiation (Wh/m²); caller displays kWh/m².
        m["unshaded"]=normalize_panel_irradiance_integral(
            area_weighted_base,total_panel_area
        )
        m["shaded"]=normalize_panel_irradiance_integral(
            area_weighted_shaded,total_panel_area
        )
        total_panel_area_hours = sum(bucket[5] for bucket in m["hours"].values())
        shaded_panel_area_hours = sum(bucket[4] for bucket in m["hours"].values())
        m["panel_area_shaded_percent"] = (
            100.0 * shaded_panel_area_hours / total_panel_area_hours
            if total_panel_area_hours else 0.0
        )
        m["hourly"]=[]
        for h in range(24):
            b=m["hours"].get(h,[0.,0.,0.,0.,0.,0.]); n=b[3]
            m["hourly"].append({"hour":h,"loss":100*(b[0]-b[1])/b[0] if b[0]>0 else 0.,
                                "aoi":b[2]/n if n else np.nan,
                                "shade_fraction":b[4]/b[5] if b[5] else 0.0,
                                "samples":int(n)})
        output.append(m)
    base=sum(m["unshaded"] for m in output); shaded=sum(m["shaded"] for m in output)
    obstacle_names = [
        str(obstacle.get("name") or obstacle.get("id") or "مانع")
        for obstacle in obstacles if isinstance(obstacle, dict)
    ]
    annual_panel_area_hours = sum(
        bucket[5] for month in months.values() for bucket in month["hours"].values()
    )
    annual_shaded_area_hours = sum(
        bucket[4] for month in months.values() for bucket in month["hours"].values()
    )
    mesh_obstacle_count = sum(
        1 for obstacle in obstacles
        if isinstance(obstacle, dict) and obstacle.get("mesh_triangles") is not None
    )
    panel_hourly = [row for month in output for row in month.get("panel_hourly", [])]
    daylight_timestamps = {row[0] for row in daylight_rows}
    for stamp, ghi, dni, dhi in valid:
        if stamp in daylight_timestamps:
            continue
        sun = calculate_solar_position(
            stamp + timedelta(minutes=30), float(latitude), float(longitude), timezone_name
        )
        for panel_index, panel in enumerate(panels):
            area = max(0.01, _num(panel.get("width_m"), 1.0) * _num(panel.get("depth_m"), 0.6))
            panel_hourly.append({
                "timestamp_local": stamp.isoformat(sep=" "),
                "panel_id": str(panel.get("id") or panel.get("uuid") or ""),
                "panel_name": str(panel.get("name") or f"پنل {panel_index + 1}"),
                "panel_x_m": _num(panel.get("x")), "panel_y_m": _num(panel.get("y")),
                "panel_z_m": _num(panel.get("z")),
                "panel_width_m": _num(panel.get("width_m"), 1.0),
                "panel_depth_m": _num(panel.get("depth_m"), 0.6),
                "panel_area_m2": area,
                "panel_tilt_deg": _num(panel.get("tilt"), 20.0),
                "panel_azimuth_deg": _num(panel.get("azimuth"), 180.0),
                "panel_power_w": _num(panel.get("power_w")),
                "sun_azimuth_grid_deg": np.nan,
                "sun_elevation_deg": _num(sun.elevation_deg),
                "ghi_w_m2": ghi, "dni_w_m2": dni, "dhi_w_m2": dhi,
                "aoi_deg": np.nan,
                "direct_poa_unshaded_w_m2": 0.0, "direct_poa_effective_w_m2": 0.0,
                "diffuse_poa_w_m2": 0.0, "ground_reflected_poa_w_m2": 0.0,
                "poa_unshaded_w_m2": 0.0, "poa_effective_w_m2": 0.0,
                "shade_fraction": np.nan, "shade_percent": np.nan,
                "unshaded_area_m2": np.nan, "shaded_area_m2": np.nan,
                "direct_irradiance_loss_w_m2": 0.0, "poa_irradiance_loss_w_m2": 0.0,
                "estimated_direct_energy_loss_wh": 0.0,
                "estimated_poa_energy_wh_unshaded": 0.0,
                "estimated_poa_energy_wh_effective": 0.0,
                "estimated_poa_energy_loss_wh": 0.0, "daylight": False,
                "shadow_status": "NO_DIRECT_SUNLIGHT",
            })
    panel_hourly.sort(key=lambda row: (row["timestamp_local"], row["panel_name"], row["panel_id"]))
    return {"monthly":output,"panel_hourly":panel_hourly,
            "annual_loss_percent":100*(base-shaded)/base if base>0 else 0.,
            "panel_area_shaded_percent":(
                100.0 * annual_shaded_area_hours / annual_panel_area_hours
                if annual_panel_area_hours else 0.0
            ),
            "unshaded":base,"shaded":shaded,"valid_weather_hours":len(valid),
            "daylight_hours_processed":len(daylight_rows),
            "parallel_workers":parallel_workers,
            "panel_count":len(panels),"obstacle_count":len(obstacles),
            "mesh_obstacle_count":mesh_obstacle_count,
            "prism_obstacle_count":len(obstacles)-mesh_obstacle_count,
            "obstacle_names":obstacle_names,"timezone":timezone_name,
            "latitude":float(latitude),"longitude":float(longitude),
            "start":str(valid[0][0]),"end":str(valid[-1][0])}


class SolarShadowAnalysisWorker(QThread):
    """Fetch weather history and calculate the report without blocking Qt."""
    progress = Signal(int,str)
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, location, start, end, timezone_name, panels, obstacles, scene_image=None, parent=None):
        super().__init__(parent)
        self.location=location; self.start_date=start; self.end_date=end
        self.timezone_name=timezone_name; self.panels=[dict(p) for p in panels]
        self.obstacles=[dict(o) for o in obstacles]
        self.scene_image=np.asarray(scene_image).copy() if scene_image is not None else None

    def run(self):
        stage = "worker initialization"
        try:
            from weather.service import fetch_archive

            def report_download_progress(percent):
                if self.isInterruptionRequested():
                    raise RuntimeError("درخواست تحلیل لغو شد.")
                if percent <= 1:
                    message="در حال تعیین منطقهٔ زمانی سایت…"
                elif percent <= 5:
                    message="منطقهٔ زمانی مشخص شد؛ در حال آماده‌سازی آرشیو تاریخی…"
                else:
                    message=f"دریافت آرشیو تاریخی: {percent}% بسته‌ها تکمیل شد"
                self.progress.emit(percent,message)

            stage = "weather archive download"
            self.progress.emit(0,"دریافت آرشیو هواشناسی: 0%")
            records, units, timezone_name=fetch_archive(
                self.location,self.start_date,self.end_date,progress=report_download_progress)
            if self.isInterruptionRequested():
                raise RuntimeError("درخواست تحلیل لغو شد.")
            stage = "solar position and shadow geometry analysis"
            self.progress.emit(0,"محاسبهٔ داده‌های ساعتی: 0% رکوردها پردازش شد")
            def report_analysis_progress(completed,total,stage):
                if self.isInterruptionRequested():
                    raise RuntimeError("درخواست تحلیل لغو شد.")
                if stage == "daylight_scan":
                    percent=round(10*completed/max(total,1))
                    message=f"بررسی طلوع و غروب خورشید: {completed:,}/{total:,} رکورد ({percent}% آماده‌سازی)"
                else:
                    percent=10+round(90*completed/max(total,1))
                    message=f"محاسبهٔ دقیق سایه: {completed:,}/{total:,} ساعت روشنایی ({percent}%)"
                self.progress.emit(min(100,percent),message)
            result=calculate_monthly_shadow_analysis(
                records,timezone_name or self.timezone_name,
                self.location.latitude,self.location.longitude,self.panels,self.obstacles,
                progress=report_analysis_progress,
                utm_zone=getattr(self.location,"zone",None))
            self.completed.emit({
                "records":records,"units":units,"timezone_name":timezone_name or self.timezone_name,
                "result":result,"location":self.location,"panels":self.panels,
                "obstacles":self.obstacles,"scene_image":self.scene_image,
            })
        except Exception as exc:
            # Keep the user-facing dialog concise, but preserve the complete
            # traceback in the application log so geometry/type errors can be
            # diagnosed at their actual source rather than at the Qt slot.
            logging.getLogger("WindFarm.SolarShadow").exception(
                "Solar shadow worker failed during %s", stage
            )
            self.failed.emit(str(exc))

class SolarShadowAnalysisDialog(QDialog):
    def __init__(self,parent,location,weather_records,timezone_name,panels,obstacles,weather_units=None,scene_image=None,result=None):
        super().__init__(parent)
        self.location=location; self.timezone_name=str(timezone_name or "UTC")
        self.panels=[dict(x) for x in panels]; self.obstacles=[dict(x) for x in obstacles]
        self.weather_units=dict(weather_units or {})
        image=np.asarray(scene_image) if scene_image is not None else None
        self.scene_image=image.copy() if image is not None and image.ndim in (2,3) and image.size else None
        self.result=result or calculate_monthly_shadow_analysis(weather_records,self.timezone_name,location.latitude,location.longitude,self.panels,self.obstacles)
        self.setWindowTitle("تحلیل مهندسی سایه‌اندازی و افت تابش پنل‌ها"); self.resize(1450,950); self.setMinimumSize(1000,680)
        self.setLayoutDirection(__import__("PySide6.QtCore",fromlist=["Qt"]).Qt.LayoutDirection.RightToLeft)
        root=QVBoxLayout(self)
        root.addWidget(QLabel(f"موقعیت: {location.latitude:.5f}°, {location.longitude:.5f}° | منطقهٔ زمانی: {self.timezone_name} | پنل: {len(panels)} | مانع: {len(obstacles)}"))
        root.addWidget(QLabel(f"افت سالانهٔ تابش روی صفحه: {self.result['annual_loss_percent']:.2f}% | میانگین مساحت پنل‌ها در سایه: {self.result['panel_area_shaded_percent']:.2f}% | مش OBJ دقیق: {self.result['mesh_obstacle_count']} | منشور جایگزین: {self.result['prism_obstacle_count']} | تابش بدون سایه: {self.result['unshaded']/1000:.1f} kWh/m² | تابش با سایه: {self.result['shaded']/1000:.1f} kWh/m² | رکورد معتبر: {self.result['valid_weather_hours']:,}"))
        tabs=QTabWidget(self); overview=QWidget(); lay=QVBoxLayout(overview)
        self.fig=Figure(figsize=(15,9),constrained_layout=True); self.canvas=FigureCanvas(self.fig)
        lay.addWidget(NavigationToolbar(self.canvas,overview)); lay.addWidget(self.canvas,1)
        self._draw(); tabs.addTab(overview,"۱۲ نمودار ماهانه")
        details=QWidget(); dl=QVBoxLayout(details); browser=QTextBrowser(details); browser.setHtml(self._details_html()); dl.addWidget(browser); tabs.addTab(details,"جدول و روش محاسبه")
        root.addWidget(tabs,1); row=QHBoxLayout()
        export_csv=QPushButton("خروجی CSV ساعتی و تفکیک پنل‌ها…")
        export_csv.clicked.connect(self.export_csv); row.addWidget(export_csv)
        export=QPushButton("خروجی گزارش PDF…"); export.clicked.connect(self.export_pdf); row.addWidget(export); row.addStretch(1)
        close=QPushButton("بستن"); close.clicked.connect(self.accept); row.addWidget(close); root.addLayout(row)
    def _draw(self):
        axes=self.fig.subplots(3,4,squeeze=False)
        for ax,m in zip(axes.flat,self.result["monthly"]):
            h=m["hourly"]; x=[z["hour"] for z in h]
            ax.plot(x,[z["loss"] if z["samples"] else np.nan for z in h],linewidth=1.7)
            ax.set_title(f"{m['name']} — افت {m['loss_percent']:.1f}%")
            ax.set_xlabel("ساعت محلی"); ax.set_ylabel("افت تابش (%)"); ax.set_xlim(0,23); ax.set_ylim(bottom=0); ax.grid(True,alpha=.25)
            ax2=ax.twinx(); ax2.plot(x,[z["aoi"] for z in h],linestyle="--",linewidth=1,alpha=.75); ax2.set_ylabel("زاویه برخورد (°)"); ax2.set_ylim(0,180)
        self.fig.suptitle("سایه‌اندازی ساعتی و زاویه برخورد نور — داده‌های هواشناسی تاریخی",fontsize=14); self.canvas.draw_idle()
    def _details_html(self):
        rows = "".join(
            "<tr>" + "".join(f"<td>{value}</td>" for value in (
                html_escape(str(month["name"])),
                f"{month['loss_percent']:.2f}%",
                f"{month['panel_area_shaded_percent']:.2f}%",
                f"{month['unshaded']/1000:.2f}",
                f"{month['shaded']/1000:.2f}",
                month["blocked_hours"],
                month["valid_hours"],
            )) + "</tr>"
            for month in self.result["monthly"]
        )
        obstacle_names = "، ".join(
            html_escape(str(obstacle.get("name") or obstacle.get("id") or "مانع"))
            + " [" + html_escape(str(obstacle.get("geometry_model") or "oriented bounding prism")) + "]"
            for obstacle in self.obstacles
        ) or "مانعی ثبت نشده است"
        return f"""<html><meta charset="utf-8"><style>
        table{{border-collapse:collapse;width:100%}}
        td,th{{border:1px solid #9aa7b3;padding:6px;text-align:center}}
        th{{background:#eaf0f5}}
        </style>
        <h2>نتایج ماهانه</h2>
        <table><tr><th>ماه</th><th>افت تابش %</th>
        <th>میانگین مساحت پنل‌ها در سایه %</th>
        <th>بدون سایه kWh/m²</th><th>با سایه kWh/m²</th>
        <th>پنل-ساعت دارای انسداد</th><th>نمونه‌های معتبر پنل-ساعت</th></tr>{rows}</table>
        <h2>موانع واردشده به تحلیل</h2><p>{obstacle_names}</p>
        <h2>روش محاسبه و محدودیت‌ها</h2>
        <p>موقعیت خورشید با الگوریتم NOAA و داده‌های زمانی و مختصات سایت محاسبه می‌شود. برای محاسبهٔ انسداد مستقیم، سطح هر پنل با شبکهٔ نمونه‌برداری تطبیقی (۵ تا ۱۳ نقطه در هر محور، متناسب با ابعاد پنل و کوچک‌ترین مانع) بررسی می‌شود. از هر نقطه، پرتو موازی در جهت خورشید آزمایش می‌شود. اگر هندسهٔ OBJ مانع موجود باشد، برخورد با مثلث‌های مش واقعی در مختصات UTM سنجیده می‌شود؛ در غیر این صورت، منشور مستطیلیِ چرخیده با عرض، عمق، ارتفاع، ارتفاع پایه و زاویهٔ چرخش به‌عنوان تقریب جایگزین استفاده می‌شود. سهم نقاط مسدودشده، کسر سایهٔ پنل است؛ بنابراین یک دودکش باریک می‌تواند بخشی از پنل را سایه کند، بدون اینکه کل پنل به‌صورت دودویی مسدود فرض شود.</p>
        <p>اشیای مستقل روی بام، مانند دودکش، هواکش و تجهیزات تهویه، در صورتی که به‌عنوان اشیای جداگانه در محیط طراحی ثبت شده باشند، وارد تحلیل می‌شوند. برای پنل سقفی، منشور سادهٔ ساختمان میزبان به‌عنوان مانع پشتیبان حذف می‌شود؛ اما اگر فایل OBJ ساختمان به‌صورت مش واقعی در دسترس باشد، خود مش حذف نمی‌شود تا دودکش، جان‌پناه یا تجهیزات یکپارچه با مدل ساختمان نیز بتوانند روی پنل‌های همان ساختمان سایه بیندازند. برای شیء مستقل داخل محدودهٔ افقی ساختمان که ارتفاع پایهٔ جداگانه‌ای ندارد، پایه روی تراز بام همان ساختمان برآورد می‌شود. مختصات اشیا و پنل‌ها از فضای طراحی به UTM تبدیل و ارتفاع زمین از DEM خوانده می‌شود. آزیموت حقیقی خورشید نیز با همگرایی نصف‌النهار زون UTM به شمال شبکه تبدیل می‌شود تا جهت پرتو با محور مختصات اشیا یکسان باشد.</p>
        <p>مقادیر kWh/m² ماهانه و سالانه با وزن‌دهی به مساحت فیزیکی پنل‌ها و نرمال‌سازی بر مجموع مساحت نصب‌شده محاسبه می‌شوند؛ بنابراین با زیاد شدن تعداد پنل‌ها به‌صورت مصنوعی افزایش نمی‌یابند. تابش مستقیم روی صفحه متناسب با سهم بدون سایهٔ سطح پنل کاهش می‌یابد. تابش پخشیدهٔ آسمان با مدل همسانگرد و بازتاب زمین با آلبدوی ۰٫۲۰ محاسبه می‌شوند و در این آزمون انسداد مستقیم کاهش داده نمی‌شوند. موانعی که مش OBJ معتبر دارند با همان مثلث‌های هندسیِ تبدیل‌شده به UTM بررسی می‌شوند؛ برای سایر موانع، مدل منشور مستطیلی استفاده می‌شود. این تحلیل، انسداد آسمان پخشیده، سایهٔ سلول‌به‌سلول ماژول، دیودهای بای‌پس، عدم‌تطابق رشته‌ها، افت اینورتر یا انرژی AC را محاسبه نمی‌کند. بنابراین خروجی، برآورد افت تابش مستقیم روی صفحهٔ پنل است، نه تضمین تولید انرژی سامانه.</p>
        <p>بازهٔ دادهٔ هواشناسی: {html_escape(self.result['start'])} تا {html_escape(self.result['end'])}؛
        {self.result['valid_weather_hours']:,} رکورد معتبر؛ منطقهٔ زمانی {html_escape(self.timezone_name)}.</p>
        </html>"""

    def export_csv(self):
        """Export one row per panel and weather timestamp, including night rows."""
        path,_=QFileDialog.getSaveFileName(
            self,"ذخیره خروجی ساعتی سایه‌اندازی",
            f"mahras_panel_shading_hourly_{datetime.now():%Y%m%d_%H%M}.csv",
            "CSV (*.csv)"
        )
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        columns = [
            "timestamp_local","timezone","latitude_deg","longitude_deg","month","day","hour",
            "daylight","panel_id","panel_name","panel_x_m","panel_y_m","panel_z_m",
            "panel_width_m","panel_depth_m","panel_area_m2","panel_tilt_deg","panel_azimuth_deg",
            "panel_power_w","sun_azimuth_grid_deg","sun_elevation_deg","ghi_w_m2","dni_w_m2",
            "dhi_w_m2","aoi_deg","direct_poa_unshaded_w_m2","direct_poa_effective_w_m2",
            "diffuse_poa_w_m2","ground_reflected_poa_w_m2","poa_unshaded_w_m2",
            "poa_effective_w_m2","shade_fraction","shade_percent","unshaded_area_m2",
            "shaded_area_m2","direct_irradiance_loss_w_m2","poa_irradiance_loss_w_m2",
            "estimated_direct_energy_loss_wh","estimated_poa_energy_wh_unshaded",
            "estimated_poa_energy_wh_effective","estimated_poa_energy_loss_wh",
            "shadow_status","obstacle_count","obstacle_names","mesh_obstacle_count",
            "prism_obstacle_count",
        ]
        try:
            rows = self.result.get("panel_hourly", [])
            if not rows:
                raise ValueError("نتایج ساعتی تفکیک‌شدهٔ پنل‌ها در این تحلیل موجود نیست.")
            obstacle_names = " | ".join(
                str(o.get("name") or o.get("id") or "مانع")
                for o in self.obstacles if isinstance(o, dict)
            )
            with open(path,"w",encoding="utf-8-sig",newline="") as stream:
                writer=csv.DictWriter(stream,fieldnames=columns,extrasaction="ignore")
                writer.writeheader()
                for source in rows:
                    row=dict(source)
                    row.update(
                        obstacle_count=len(self.obstacles),
                        obstacle_names=obstacle_names,
                        mesh_obstacle_count=self.result.get("mesh_obstacle_count", 0),
                        prism_obstacle_count=self.result.get("prism_obstacle_count", 0),
                    )
                    try:
                        stamp=datetime.fromisoformat(str(row["timestamp_local"]))
                        row.update(month=stamp.month,day=stamp.day,hour=stamp.hour)
                    except (KeyError,TypeError,ValueError):
                        row.update(month="",day="",hour="")
                    row.update(
                        timezone=self.timezone_name,
                        latitude_deg=float(self.location.latitude),
                        longitude_deg=float(self.location.longitude),
                    )
                    writer.writerow(row)
            QMessageBox.information(
                self,"خروجی CSV",
                f"فایل داده‌های ساعتی سایه‌اندازی ذخیره شد.\n"
                f"تعداد ردیف‌های پنل-ساعت: {len(rows):,}\n{path}"
            )
        except Exception as exc:
            QMessageBox.critical(self,"ساخت CSV ناموفق بود",f"ساخت فایل CSV ناموفق بود:\n{exc}")

    def export_pdf(self):
        path,_=QFileDialog.getSaveFileName(self,"ذخیره گزارش سایه‌اندازی",f"mahras_solar_shadow_{datetime.now():%Y%m%d_%H%M}.pdf","PDF (*.pdf)")
        if not path:return
        if not path.lower().endswith(".pdf"):path+=".pdf"
        try:
            with PdfPages(path) as pdf:
                cover=Figure(figsize=(11.69,8.27),constrained_layout=True); ax=cover.add_subplot(111); ax.axis("off")
                obstacle_names = [str(o.get("name") or o.get("id") or "مانع") for o in self.obstacles]
                text=["MAHRAS | گزارش مهندسی تحلیل سایه‌اندازی خورشیدی","",f"موقعیت سایت: {self.location.latitude:.6f}°, {self.location.longitude:.6f}°",f"منطقهٔ زمانی: {self.timezone_name}",f"بازهٔ دادهٔ هواشناسی: {self.result['start']} تا {self.result['end']}",f"تعداد پنل: {len(self.panels)} | تعداد مانع: {len(self.obstacles)}",f"مدل هندسی موانع: مش OBJ دقیق {self.result['mesh_obstacle_count']} | منشور جایگزین {self.result['prism_obstacle_count']}",f"موانع: {', '.join(obstacle_names) if obstacle_names else 'ثبت نشده'}",f"رکوردهای معتبر هواشناسی: {self.result['valid_weather_hours']:,}","",f"افت سالانهٔ تابش روی صفحهٔ پنل: {self.result['annual_loss_percent']:.2f}%",f"میانگین مساحت پنل‌ها در سایه: {self.result['panel_area_shaded_percent']:.2f}%",f"تابش برآوردی بدون سایه: {self.result['unshaded']/1000:.2f} kWh/m²",f"تابش برآوردی با سایه: {self.result['shaded']/1000:.2f} kWh/m²","","این گزارش افت تابش مستقیم روی سطح پنل را با هندسهٔ پنل‌ها و موانع مستطیلیِ چرخیده و داده‌های ساعتی هواشناسی برآورد می‌کند؛ خروجی پیش‌بینی قطعی انرژی AC نیست."]
                ax.text(.96,.95,"\n".join(text),va="top",ha="right",fontsize=12,linespacing=1.5); pdf.savefig(cover)
                if self.scene_image is not None:
                    fig=Figure(figsize=(11.69,8.27),constrained_layout=True); a=fig.add_subplot(111)
                    a.imshow(self.scene_image); a.axis("off"); a.set_title("تصویر صحنهٔ سه‌بعدی هنگام اجرای تحلیل")
                    pdf.savefig(fig)

                fig=Figure(figsize=(11.69,8.27),constrained_layout=True); a=fig.add_subplot(111)
                monthly=self.result["monthly"]; x=np.arange(12); width=.38
                a.bar(x-width/2,[m["unshaded"]/1000 for m in monthly],width,label="بدون سایه")
                a.bar(x+width/2,[m["shaded"]/1000 for m in monthly],width,label="با سایه")
                a.set_xticks(x,[m["name"] for m in monthly],rotation=30,ha="right")
                a.set_ylabel("تابش روی صفحه (kWh/m²)"); a.set_title("مقایسهٔ ماهانهٔ تابش بدون سایه و با سایه")
                a.grid(axis="y",alpha=.25); a.legend(); pdf.savefig(fig)

                for m in self.result["monthly"]:
                    fig=Figure(figsize=(11.69,8.27),constrained_layout=True); a=fig.add_subplot(111); h=m["hourly"]; x=[z["hour"] for z in h]
                    a.plot(x,[z["loss"] if z["samples"] else np.nan for z in h],linewidth=2,label="افت تابش")
                    a.set_title(f"{m['name']} | افت ماهانه {m['loss_percent']:.2f}%")
                    a.set_xlabel("ساعت محلی"); a.set_ylabel("افت تابش (%)"); a.set_xlim(0,23); a.set_ylim(bottom=0); a.grid(True,alpha=.3)
                    a2=a.twinx(); a2.plot(x,[z["aoi"] for z in h],linestyle="--",linewidth=1.2,color="tab:orange",label="زاویه برخورد"); a2.set_ylabel("زاویه برخورد (درجه)"); a2.set_ylim(0,180)
                    handles,labels=a.get_legend_handles_labels(); h2,l2=a2.get_legend_handles_labels(); a.legend(handles+h2,labels+l2,loc="upper right")
                    pdf.savefig(fig)
                fig=Figure(figsize=(11.69,8.27),constrained_layout=True); a=fig.add_subplot(111); a.axis("off")
                cells=[[m["name"],f"{m['loss_percent']:.2f}",f"{m['panel_area_shaded_percent']:.2f}",f"{m['unshaded']/1000:.2f}",f"{m['shaded']/1000:.2f}",str(m["blocked_hours"]),str(m["valid_hours"])] for m in self.result["monthly"]]
                a.table(cellText=cells,colLabels=["ماه","افت تابش %","میانگین سطح پنل در سایه %","بدون سایه kWh/m²","با سایه kWh/m²","پنل-ساعت دارای انسداد","نمونه پنل-ساعت"],loc="center",cellLoc="center"); a.set_title("خلاصهٔ مهندسی ماهانه"); pdf.savefig(fig)

                for m in self.result["monthly"]:
                    fig=Figure(figsize=(11.69,8.27),constrained_layout=True); a=fig.add_subplot(111); a.axis("off")
                    cells=[[f"{h['hour']:02d}:00",f"{h['loss']:.2f}" if h["samples"] else "—",
                            f"{100*h['shade_fraction']:.1f}" if h["samples"] else "—",
                            f"{h['aoi']:.2f}" if h["samples"] and math.isfinite(h["aoi"]) else "—",str(h["samples"])]
                           for h in m["hourly"]]
                    a.table(cellText=cells,colLabels=["ساعت محلی","افت تابش %","میانگین سطح پنل در سایه %","میانگین زاویه برخورد °","نمونه پنل-ساعت"],loc="center",cellLoc="center")
                    a.set_title(f"جدول ساعتی {m['name']} | برآورد میانگین ساعات ثبت‌شده در دادهٔ هواشناسی")
                    pdf.savefig(fig)

                for title,items,columns in (
                    ("مشخصات پنل‌های تحلیل‌شده",self.panels,[
                        ("نام",lambda p:p.get("name","پنل")),("نصب",lambda p:p.get("installation","")),
                        ("مختصات X/Y/Z (m)",lambda p:f"{_num(p.get('x'),0):.2f}, {_num(p.get('y'),0):.2f}, {_num(p.get('z'),0):.2f}"),
                        ("شیب/آزیموت (°)",lambda p:f"{_num(p.get('tilt'),0):.1f} / {_num(p.get('azimuth'),0):.1f}"),
                        ("ابعاد W×D (m)",lambda p:f"{_num(p.get('width_m'),0):.2f} × {_num(p.get('depth_m'),0):.2f}"),
                        ("توان نامی (W)",lambda p:f"{_num(p.get('power_w'),0):.0f}"),]),
                    ("مشخصات موانع تحلیل‌شده",self.obstacles,[
                        ("نام",lambda o:o.get("name","مانع")),("نوع",lambda o:o.get("category","")),
                        ("مدل هندسی",lambda o:o.get("geometry_model","oriented bounding prism")),
                        ("مختصات X/Y/Z (m)",lambda o:f"{_num(o.get('x'),0):.2f}, {_num(o.get('y'),0):.2f}, {_num(o.get('z'),0):.2f}"),
                        ("ابعاد W×D×H (m)",lambda o:f"{_num(o.get('width_m'),0):.2f} × {_num(o.get('depth_m'),0):.2f} × {_num(o.get('height_m'),0):.2f}"),
                        ("چرخش (°)",lambda o:f"{_num(o.get('rotation_deg'),0):.1f}"),])):
                    for start in range(0,max(1,len(items)),22):
                        batch=items[start:start+22]
                        fig=Figure(figsize=(11.69,8.27),constrained_layout=True); a=fig.add_subplot(111); a.axis("off")
                        cells=[[str(value(item)) for _,value in columns] for item in batch]
                        table=a.table(cellText=cells,colLabels=[name for name,_ in columns],loc="center",cellLoc="center")
                        table.auto_set_font_size(False); table.set_fontsize(8); table.scale(1,1.5)
                        a.set_title(f"{title} ({start+1} تا {start+len(batch)} از {len(items)})")
                        pdf.savefig(fig)

                fig=Figure(figsize=(11.69,8.27),constrained_layout=True); a=fig.add_subplot(111); a.axis("off")
                explanation=(
                    "روش و تفسیر نتایج\n\n"
                    "موقعیت خورشید برای هر رکورد زمانی معتبر با مختصات جغرافیایی سایت، منطقهٔ زمانی و الگوریتم NOAA محاسبه می‌شود. زاویهٔ برخورد از بردار عمود پنل و بردار خورشید به دست می‌آید. مؤلفهٔ مستقیم اولیه روی صفحه برابر DNI ضربدر کسینوس مثبت زاویهٔ برخورد است.\n\n"
                    "برای محاسبهٔ انسداد مستقیم، سطح هر پنل با شبکهٔ تطبیقی ۵ تا ۱۳ نمونه در هر محور بررسی می‌شود. از هر نمونه، پرتو موازی به سمت خورشید آزمایش می‌شود. در صورت وجود مش OBJ معتبر، برخورد با مثلث‌های واقعی آن در مختصات UTM سنجیده می‌شود؛ در نبود مش معتبر، منشور مستطیلیِ چرخیده با عرض، عمق، ارتفاع، ارتفاع پایه و زاویهٔ چرخش، مدل جایگزین است. کسر نمونه‌های مسدودشده، سهم سطح پنل در سایه است؛ بنابراین یک دودکش باریک می‌تواند بخشی از پنل را سایه کند. سهم تابش مستقیم متناسب با بخش بدون سایه کاهش می‌یابد؛ تابش پخشیدهٔ آسمان و بازتاب زمین با مدل‌های فعلی بدون کاهش باقی می‌مانند.\n\n"
                    "اشیای مستقل روی بام (مانند دودکش، هواکش و تجهیزات تهویه) در صورت ثبت جداگانه وارد تحلیل می‌شوند. برای پنل سقفی، منشور سادهٔ ساختمان میزبان به‌عنوان حجم پشتیبان حذف می‌شود؛ اما مش OBJ واقعی ساختمان حذف نمی‌شود تا دودکش، جان‌پناه یا تجهیزات یکپارچه با مدل بتوانند روی پنل‌های همان ساختمان سایه بیندازند. اگر ارتفاع پایه برای یک شیء مستقل بام ثبت نشده و محل آن داخل footprint ساختمان باشد، پایهٔ آن روی تراز بالای ساختمان و ارتفاع DEM همان نقطه برآورد می‌شود. مختصات اشیا و پنل‌ها به UTM تبدیل می‌شود و آزیموت حقیقی خورشید با همگرایی نصف‌النهار زون به شمال شبکه تبدیل می‌شود.\n\n"
                    "مقادیر kWh/m² با وزن‌دهی به مساحت فیزیکی هر ماژول و نرمال‌سازی بر مجموع مساحت پنل‌های نصب‌شده محاسبه می‌شوند؛ بنابراین به تعداد پنل‌ها وابسته نیستند. مقادیر ماهانه از رکوردهای آرشیو تاریخی بازهٔ گزارش جمع می‌شوند و لزوماً نمایندهٔ یک سال هواشناسی نرمال یا میانگین اقلیمی نیستند. شمار انسداد، پنل-ساعت دارای سهم سایه را نشان می‌دهد، نه تعداد ساعت‌های یکتای ساعت‌نما.\n\n"
                    "محدودیت‌ها: فقط موانعی که OBJ معتبر دارند با مش مثلثی واقعی بررسی می‌شوند؛ برای سایر اشیا از منشور مستطیلیِ چرخیده استفاده می‌شود. انسداد آسمان پخشیده، سایهٔ سلول‌به‌سلول ماژول، دیودهای بای‌پس، رشته‌بندی، سایهٔ ابر، افت اینورتر و انرژی AC در این مدل محاسبه نمی‌شوند. خروجی، برآورد افت تابش مستقیم روی صفحهٔ پنل است و تضمین تولید انرژی AC نیست."
                )
                a.text(.96,.96,explanation,va="top",ha="right",fontsize=10,linespacing=1.45,wrap=True); pdf.savefig(fig)
            QMessageBox.information(self,"خروجی PDF",f"گزارش کامل سایه‌اندازی ذخیره شد:\n{path}")
        except Exception as exc: QMessageBox.critical(self,"ساخت PDF ناموفق بود",f"ساخت گزارش PDF ناموفق بود:\n{exc}")
