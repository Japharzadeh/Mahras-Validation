from __future__ import annotations

import argparse
import json
import math
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import (
    accuracy_score, average_precision_score, balanced_accuracy_score,
    confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score,
)
from sklearn.preprocessing import RobustScaler

STRINGS = (1, 2, 3, 4)
REQUIRED_COMMON = {"timestamp", "SolRad", "T_o"}
PHYSICAL_CLASSES = (1, 2, 3)
SHADE_CLASSES = (1, 2)
SYNTHETIC_CLASSES = (4, 5, 6, 7, 8, 9)
FEATURE_COLUMNS = (
    "current_per_irradiance", "power_per_irradiance",
    "voltage_v", "irradiance_w_m2", "ambient_temperature_c",
)


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value) if math.isfinite(float(value)) else None
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_json_safe(payload), ensure_ascii=False, indent=2, allow_nan=False),
                    encoding="utf-8")


def load_dataset(data_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    raw_dir = data_dir / "raw"
    train_path, test_path = raw_dir / "train.csv", raw_dir / "test.csv"
    if not train_path.is_file() or not test_path.is_file():
        raise FileNotFoundError(f"Expected {train_path} and {test_path}. Run download_dataset.py first.")
    train, test = pd.read_csv(train_path), pd.read_csv(test_path)
    for name, frame in (("train", train), ("test", test)):
        missing = REQUIRED_COMMON - set(frame.columns)
        missing |= {f"S{n}_{suffix}" for n in STRINGS for suffix in ("A", "V")
                    if f"S{n}_{suffix}" not in frame.columns}
        if name == "test" and "anomaly_class" not in frame.columns:
            missing.add("anomaly_class")
        if missing:
            raise ValueError(f"{name}.csv is missing required columns: {sorted(missing)}")
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
        if frame["timestamp"].isna().any():
            warnings.warn(f"{name}.csv has {int(frame['timestamp'].isna().sum())} invalid timestamps; "
                          "these are excluded from analysis but remain in raw CSV.", RuntimeWarning)
        for column in frame.columns:
            if column not in ("timestamp", "anomaly_class"):
                frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return train, test


def build_long_features(frame: pd.DataFrame, include_labels: bool) -> pd.DataFrame:
    """Create one independent observation per string and timestamp."""
    parts = []
    base_columns = ["timestamp", "SolRad", "T_o"]
    if "W_Speed" in frame.columns:
        base_columns.append("W_Speed")
    if include_labels:
        base_columns.append("anomaly_class")
    for number in STRINGS:
        part = frame[base_columns + [f"S{number}_A", f"S{number}_V"]].copy()
        part = part.rename(columns={f"S{number}_A": "current_a", f"S{number}_V": "voltage_v"})
        part["string_id"] = f"S{number}"
        part["power_w"] = part["current_a"] * part["voltage_v"]
        irradiance = part["SolRad"].where(part["SolRad"] >= 50.0)
        part["current_per_irradiance"] = part["current_a"] / irradiance
        part["power_per_irradiance"] = part["power_w"] / irradiance
        part["irradiance_w_m2"] = part["SolRad"]
        part["ambient_temperature_c"] = part["T_o"]
        part = part.replace([np.inf, -np.inf], np.nan)
        part = part.dropna(subset=["timestamp", *FEATURE_COLUMNS])
        part = part.loc[(part["SolRad"] >= 50.0) & (part["current_a"] >= 0.0)
                        & (part["voltage_v"] >= 0.0) & (part["power_w"] >= 0.0)]
        parts.append(part)
    if not parts:
        raise ValueError("No valid daylight string observations remained after quality filtering.")
    return pd.concat(parts, ignore_index=True)


def aggregate_timestamp_scores(long_frame: pd.DataFrame, scores: np.ndarray) -> pd.DataFrame:
    scored = long_frame[["timestamp", "string_id"]].copy()
    scored["anomaly_score"] = np.asarray(scores, dtype=float)
    return (scored.groupby("timestamp", as_index=False)
            .agg(anomaly_score=("anomaly_score", "max"),
                 median_string_score=("anomaly_score", "median"),
                 strings_observed=("string_id", "nunique"))
            .sort_values("timestamp").reset_index(drop=True))


def calculate_binary_metrics(y_true: np.ndarray, y_score: np.ndarray,
                             y_pred: np.ndarray) -> dict[str, Any]:
    y_true, y_pred = np.asarray(y_true, dtype=int), np.asarray(y_pred, dtype=int)
    y_score = np.asarray(y_score, dtype=float)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return {
        "samples": int(len(y_true)),
        "normal_samples": int((y_true == 0).sum()),
        "anomaly_samples": int((y_true == 1).sum()),
        "accuracy": float(accuracy_score(y_true, y_pred)) if len(y_true) else None,
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred))
            if len(np.unique(y_true)) > 1 else None,
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "specificity": float(tn / (tn + fp)) if (tn + fp) else None,
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_true, y_score)) if len(np.unique(y_true)) > 1 else None,
        "average_precision": float(average_precision_score(y_true, y_score))
            if (y_true == 1).any() else None,
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def calculate_threshold_sensitivity(evaluation: pd.DataFrame, train_scores: np.ndarray,
                                     quantiles: tuple[float, ...] = (0.95, 0.975, 0.99, 0.995, 0.999)) -> pd.DataFrame:
    """Evaluate train-calibrated thresholds on the untouched test evaluation set."""
    rows = []
    for quantile in quantiles:
        threshold = float(np.quantile(train_scores, quantile))
        predicted = (evaluation["anomaly_score"].to_numpy(dtype=float) > threshold).astype(int)
        score = evaluation["anomaly_score"].to_numpy(dtype=float)
        labels = evaluation["anomaly_class"].to_numpy(dtype=int)
        physical_y = np.isin(labels, PHYSICAL_CLASSES).astype(int)
        shade_mask = np.isin(labels, [0, *SHADE_CLASSES])
        shade_y = np.isin(labels[shade_mask], SHADE_CLASSES).astype(int)
        mismatch_mask = np.isin(labels, [0, 3])
        mismatch_y = (labels[mismatch_mask] == 3).astype(int)
        physical = calculate_binary_metrics(physical_y, score, predicted)
        shading = calculate_binary_metrics(shade_y, score[shade_mask], predicted[shade_mask])
        mismatch = calculate_binary_metrics(mismatch_y, score[mismatch_mask], predicted[mismatch_mask])
        rows.append({
            "train_quantile": quantile, "threshold": threshold,
            "physical_precision": physical["precision"], "physical_recall": physical["recall"],
            "physical_f1": physical["f1"], "physical_specificity": physical["specificity"],
            "shading_precision": shading["precision"], "shading_recall": shading["recall"],
            "shading_f1": shading["f1"], "shading_specificity": shading["specificity"],
            "mismatch_precision": mismatch["precision"], "mismatch_recall": mismatch["recall"],
            "mismatch_f1": mismatch["f1"], "mismatch_specificity": mismatch["specificity"],
        })
    return pd.DataFrame(rows)


def _make_plots(results: Path, scored: pd.DataFrame, test: pd.DataFrame,
                class_metrics: pd.DataFrame, metrics: dict[str, Any],
                threshold: float, train_scores: np.ndarray,
                sensitivity: pd.DataFrame) -> list[str]:
    figure_dir = results / "figures"
    figure_dir.mkdir(parents=True, exist_ok=True)
    files = []
    # scored already carries the timestamp-level anomaly_class merged during
    # run_validation; joining the test labels again would suffix the column.
    merged = scored.sort_values("timestamp").copy()

    fig, ax = plt.subplots(figsize=(15, 5))
    ax.plot(merged["timestamp"], merged["anomaly_score"], linewidth=0.8,
            label="Max anomaly score across four strings")
    ax.axhline(threshold, linestyle="--", linewidth=1.2,
               label="Healthy train threshold (99th percentile)")
    for label, name in ((1, "A4 shading"), (2, "A5 shading"), (3, "Induced mismatch")):
        selected = merged.loc[merged["anomaly_class"] == label]
        if not selected.empty:
            ax.scatter(selected["timestamp"], selected["anomaly_score"], s=8, label=name)
    ax.set(title="FHC twin-plant: timestamp-level anomaly score",
           xlabel="Dataset timestamp", ylabel="Anomaly score (higher = more unusual)")
    ax.grid(True, alpha=0.25)
    ax.legend(loc="best")
    fig.autofmt_xdate()
    fig.tight_layout()
    path = figure_dir / "01_anomaly_timeline.png"
    fig.savefig(path, dpi=170)
    plt.close(fig)
    files.append(str(path.relative_to(results)))

    cm = metrics["physical_faults_1_3"]["confusion_matrix"]
    matrix = np.array([[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]], dtype=int)
    fig, ax = plt.subplots(figsize=(5.5, 4.5))
    image = ax.imshow(matrix, interpolation="nearest")
    ax.set(title="Confusion matrix — physical faults (classes 1–3)",
           xlabel="Predicted", ylabel="Reference label")
    ax.set_xticks([0, 1], ["Normal", "Physical fault"])
    ax.set_yticks([0, 1], ["Normal", "Physical fault"])
    for row in range(2):
        for col in range(2):
            ax.text(col, row, str(matrix[row, col]), ha="center", va="center")
    fig.colorbar(image, ax=ax, label="Timestamp count")
    fig.tight_layout()
    path = figure_dir / "02_confusion_matrix.png"
    fig.savefig(path, dpi=170)
    plt.close(fig)
    files.append(str(path.relative_to(results)))

    counts = test["anomaly_class"].value_counts(dropna=False).sort_index()
    labels_text = [str(int(v)) if pd.notna(v) else "missing" for v in counts.index]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    bars = ax.bar(labels_text, counts.values)
    ax.bar_label(bars, padding=2)
    ax.set(title="Dataset labels at original 30-second resolution",
           xlabel="anomaly_class (0 normal, 1–3 physical, 4–9 synthetic)", ylabel="Rows")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    path = figure_dir / "03_class_distribution.png"
    fig.savefig(path, dpi=170)
    plt.close(fig)
    files.append(str(path.relative_to(results)))

    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.hist(train_scores, bins=60, alpha=0.75, label="Healthy train timestamps")
    ax.axvline(threshold, linestyle="--", label="99th percentile threshold")
    ax.set(title="Healthy-reference anomaly-score distribution",
           xlabel="Timestamp maximum score", ylabel="Frequency")
    ax.legend()
    ax.grid(True, alpha=0.25)
    fig.tight_layout()
    path = figure_dir / "04_train_score_distribution.png"
    fig.savefig(path, dpi=170)
    plt.close(fig)
    files.append(str(path.relative_to(results)))

    physical = merged.loc[merged["anomaly_class"].isin([0, 1, 2, 3])]
    categories = [physical.loc[physical["anomaly_class"] == label, "anomaly_score"].to_numpy()
                  for label in (0, 1, 2, 3)]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.boxplot(categories, showfliers=False)
    ax.set_xticks([1, 2, 3, 4], ["0 Normal", "1 A4 shade", "2 A5 shade", "3 mismatch"])
    ax.axhline(threshold, linestyle="--", label="Healthy train threshold")
    ax.set(title="Anomaly-score distribution by physical reference class",
           ylabel="Anomaly score")
    ax.legend()
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    path = figure_dir / "05_score_by_physical_class.png"
    fig.savefig(path, dpi=170)
    plt.close(fig)
    files.append(str(path.relative_to(results)))

    fig, ax = plt.subplots(figsize=(9, 4.5))
    if not class_metrics.empty:
        ax.bar(class_metrics["class_name"], class_metrics["recall"])
        ax.set_ylim(0, 1.05)
    ax.set(title="Detection recall by physical fault class", ylabel="Recall")
    ax.tick_params(axis="x", rotation=15)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    path = figure_dir / "06_class_recall.png"
    fig.savefig(path, dpi=170)
    plt.close(fig)
    files.append(str(path.relative_to(results)))

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(sensitivity["train_quantile"] * 100, sensitivity["shading_recall"], marker="o", label="Shading recall")
    ax.plot(sensitivity["train_quantile"] * 100, sensitivity["shading_precision"], marker="s", label="Shading precision")
    ax.plot(sensitivity["train_quantile"] * 100, sensitivity["shading_f1"], marker="^", label="Shading F1")
    ax.set(title="Partial-shading operating-point sensitivity", xlabel="Healthy-train calibration quantile (%)", ylabel="Metric")
    ax.set_ylim(0, 1.05)
    ax.grid(True, alpha=0.25)
    ax.legend()
    fig.tight_layout()
    path = figure_dir / "07_threshold_sensitivity.png"
    fig.savefig(path, dpi=170)
    plt.close(fig)
    files.append(str(path.relative_to(results)))
    return files


def fmt(value: Any) -> str:
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return "N/A"
    return f"{float(value):.4f}"


def build_report(metrics: dict[str, Any], class_metrics: pd.DataFrame,
                 figures: list[str]) -> str:
    dataset = metrics["dataset"]
    physical = metrics["physical_faults_1_3"]
    shading = metrics["partial_shading_1_2"]
    mismatch = metrics["induced_mismatch_3"]
    lines = [
        "# گزارش اعتبارسنجی سایه‌اندازی خورشیدی مهراس با دیتاست FHC", "",
        f"> زمان اجرای UTC: {metrics['generated_utc']}", "",
        "## ۱. دامنه و نتیجه اعتبارسنجی", "",
        "این اجرا واکنش الکتریکی نیروگاه به رخدادهای فیزیکی سایه و mismatch در دیتاست FHC را می‌سنجد و در همان CI، تست‌های هندسی ray/triangle مهراس را جداگانه اجرا می‌کند. دیتاست FHC مرجع درصد سطح سایه‌گرفته پنل نیست.", "",
        "## ۲. منبع و داده خام", "",
        f"- دیتاست: **{dataset['title']}**",
        f"- شناسه رکورد Zenodo: {dataset.get('record_id')}",
        f"- DOI رکورد: {dataset.get('record_doi')}",
        f"- مجوز: {dataset.get('license')}",
        f"- ردیف خام train: {dataset['train_rows_raw']:,}",
        f"- ردیف خام test: {dataset['test_rows_raw']:,}",
        f"- timestamp معتبر train: {dataset['train_timestamps_valid']:,}",
        f"- timestamp معتبر test: {dataset['test_timestamps_valid']:,}",
        f"- بازه نمونه‌برداری اصلی: {dataset['timestamp_interval_seconds']} ثانیه",
        "- فایل‌های خام train.csv و test.csv بدون تغییر نگهداری می‌شوند؛ پاک‌سازی فقط روی نسخه تحلیلی انجام می‌شود.", "",
        "## ۳. روش محاسباتی", "",
        "- هر timestamp به چهار مشاهده مستقل رشته‌ای S1 تا S4 گسترش داده می‌شود.",
        "- توان DC هر رشته از رابطه P = V × I محاسبه می‌شود.",
        "- برای کاهش وابستگی به شدت تابش، I/SolRad و P/SolRad نیز محاسبه می‌شوند.",
        "- ویژگی‌ها: جریان نرمال‌شده، توان نرمال‌شده، ولتاژ، تابش و دمای محیط.",
        "- RobustScaler و IsolationForest فقط با train.csv سالم fit می‌شوند.",
        "- امتیاز هر timestamp برابر بیشینه امتیاز ناهنجاری چهار رشته است؛ آستانه از صدک ۹۹ داده سالم آموزش تعیین می‌شود.",
        "- ارزیابی اصلی روی کلاس‌های ۰ تا ۳ انجام می‌شود؛ کلاس‌های مصنوعی ۴ تا ۹ از ارزیابی فیزیکی کنار گذاشته می‌شوند.",
        "- کلاس ۳ (mismatch) جداگانه گزارش می‌شود و با سایه جزئی یکی فرض نمی‌شود.", "",
        "## ۴. نتایج عددی", "",
        "| شاخص | رخدادهای فیزیکی ۱–۳ | سایه جزئی ۱–۲ | mismatch کلاس ۳ |",
        "|---|---:|---:|---:|",
        f"| نمونه | {physical.get('samples', 0)} | {shading.get('samples', 0)} | {mismatch.get('samples', 0)} |",
        f"| Precision | {fmt(physical.get('precision'))} | {fmt(shading.get('precision'))} | {fmt(mismatch.get('precision'))} |",
        f"| Recall | {fmt(physical.get('recall'))} | {fmt(shading.get('recall'))} | {fmt(mismatch.get('recall'))} |",
        f"| Specificity | {fmt(physical.get('specificity'))} | {fmt(shading.get('specificity'))} | {fmt(mismatch.get('specificity'))} |",
        f"| F1 | {fmt(physical.get('f1'))} | {fmt(shading.get('f1'))} | {fmt(mismatch.get('f1'))} |",
        f"| ROC-AUC | {fmt(physical.get('roc_auc'))} | {fmt(shading.get('roc_auc'))} | {fmt(mismatch.get('roc_auc'))} |",
        f"| Average precision | {fmt(physical.get('average_precision'))} | {fmt(shading.get('average_precision'))} | {fmt(mismatch.get('average_precision'))} |",
        "",
        f"آستانه ناهنجاری: {metrics['method']['threshold_value']:.8g} (صدک ۹۹ امتیازهای train سالم).", "",
        "### تفکیک کلاس‌ها", "",
        "| کلاس | تعداد نمونه | تشخیص‌داده‌شده | Recall | میانگین امتیاز |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in class_metrics.to_dict(orient="records"):
        lines.append(f"| {row['class_name']} | {row['samples']} | {row['detected']} | "
                     f"{fmt(row['recall'])} | {fmt(row['mean_anomaly_score'])} |")
    lines += ["", "## ۵. تحلیل حساسیت آستانه", "",
        "برای جلوگیری از انتخاب آستانه با استفاده از برچسب‌های test، پنج آستانه فقط از توزیع امتیاز timestampهای train سالم (صدک‌های ۹۵، ۹۷٫۵، ۹۹، ۹۹٫۵ و ۹۹٫۹) استخراج شده‌اند. سپس همه آستانه‌ها بدون بازتنظیم روی مجموعه test ثابت ارزیابی شده‌اند. این جدول تحلیل trade-off است و هیچ آستانه‌ای بر اساس عملکرد test به‌عنوان آستانه نهایی انتخاب نشده است.", "",
        "| صدک train سالم | آستانه | Precision سایه | Recall سایه | F1 سایه | Specificity سایه |",
        "|---:|---:|---:|---:|---:|---:|"]
    for row in metrics["threshold_sensitivity"]:
        lines.append(f"| {row['train_quantile'] * 100:.1f}% | {row['threshold']:.6f} | {fmt(row['shading_precision'])} | {fmt(row['shading_recall'])} | {fmt(row['shading_f1'])} | {fmt(row['shading_specificity'])} |")
    lines += ["", "## ۶. نمودارها", ""]
    for figure in figures:
        lines.extend([f"![{Path(figure).stem}]({figure})", ""])
    lines += [
        "## ۷. فایل‌های خروجی", "",
        "- timestamp_scores_30s.csv: امتیاز و برچسب هر timestamp در تفکیک اصلی ۳۰ ثانیه.",
        "- hourly_summary.csv: خلاصه ساعتی؛ خروجی کمکی و جایگزین داده ۳۰ ثانیه‌ای نیست.",
        "- class_metrics.csv: معیارهای تفکیک‌شده کلاس‌ها.",
        "- threshold_sensitivity.csv: معیارهای عملکرد در آستانه‌های کالیبره‌شده فقط از train سالم.",
        "- string_summary.csv: خلاصه الکتریکی هر رشته.",
        "- metrics.json: خروجی ماشین‌خوان و تنظیمات مدل.",
        "- dataset_manifest_snapshot.json: فراداده و هش فایل‌های دیتاست.",
        "- figures/: نمودارهای PNG.", "",
        "## ۸. محدودیت‌های علمی و تفسیر", "",
    ]
    lines.extend(f"- {item}" for item in metrics["limitations"])
    lines += [
        "",
        "برای اعتبارسنجی مستقیم درصد سایه هندسی (shade_fraction، shade_percent و shaded_area_m2) باید دیتاستی با مختصات سه‌بعدی پنل و مانع یا ماسک تصویری سایه در زمان‌های متناظر وجود داشته باشد. FHC چنین مرجع هندسی‌ای منتشر نمی‌کند؛ بنابراین گزارش حاضر هیچ درصد سایه هندسی ساختگی تولید نمی‌کند.", "",
        "## ۹. ارجاع", "",
        "Bradl, H., Hofer-Schmitz, K., Grippa, P., & Hofer, G. (2026). Benchmarking Time-Series Anomaly Detection Algorithms for Photovoltaic Plants. Proceedings of the European Conference of the Prognostics and Health Management Society 2026. https://doi.org/10.36001/phme.2026.v9i1.4977", "",
        "Dataset: FHC Twin-Plant Photovoltaic Anomaly Detection Dataset. Zenodo, CC BY 4.0. DOI/record information is preserved in dataset_manifest_snapshot.json.", "",
    ]
    return "\n".join(lines)


def run_validation(data_dir: Path, output_dir: Path) -> dict[str, Any]:
    train, test = load_dataset(data_dir)
    train_long = build_long_features(train, include_labels=False)
    test_long = build_long_features(test, include_labels=True)
    scaler = RobustScaler(quantile_range=(10.0, 90.0))
    train_x = scaler.fit_transform(train_long[list(FEATURE_COLUMNS)].to_numpy(dtype=float))
    test_x = scaler.transform(test_long[list(FEATURE_COLUMNS)].to_numpy(dtype=float))
    model = IsolationForest(n_estimators=400, max_samples="auto", contamination="auto",
                            random_state=20261201, n_jobs=-1)
    model.fit(train_x)
    train_scores = -model.score_samples(train_x)
    test_scores = -model.score_samples(test_x)
    train_timestamp = aggregate_timestamp_scores(train_long, train_scores)
    scored = aggregate_timestamp_scores(test_long, test_scores)
    threshold = float(np.quantile(train_timestamp["anomaly_score"], 0.99))
    scored["is_anomaly_at_threshold"] = scored["anomaly_score"] > threshold

    labels = test[["timestamp", "anomaly_class"]].copy()
    labels["anomaly_class"] = pd.to_numeric(labels["anomaly_class"], errors="coerce")
    labels = labels.dropna(subset=["timestamp", "anomaly_class"]).drop_duplicates("timestamp")
    scored = scored.merge(labels, on="timestamp", how="inner")
    scored["anomaly_class"] = scored["anomaly_class"].astype(int)
    evaluation = scored.loc[scored["anomaly_class"].isin([0, *PHYSICAL_CLASSES])].copy()
    if evaluation.empty or not (evaluation["anomaly_class"] == 0).any():
        raise ValueError("No normal/physical-fault timestamps available for evaluation.")

    y_physical = evaluation["anomaly_class"].isin(PHYSICAL_CLASSES).astype(int).to_numpy()
    physical_metrics = calculate_binary_metrics(
        y_physical, evaluation["anomaly_score"].to_numpy(dtype=float),
        evaluation["is_anomaly_at_threshold"].astype(int).to_numpy())
    shade_eval = evaluation.loc[evaluation["anomaly_class"].isin([0, *SHADE_CLASSES])]
    shade_metrics = calculate_binary_metrics(
        shade_eval["anomaly_class"].isin(SHADE_CLASSES).astype(int).to_numpy(),
        shade_eval["anomaly_score"].to_numpy(dtype=float),
        shade_eval["is_anomaly_at_threshold"].astype(int).to_numpy()) if len(shade_eval) else {}
    mismatch_eval = evaluation.loc[evaluation["anomaly_class"].isin([0, 3])]
    mismatch_metrics = calculate_binary_metrics(
        (mismatch_eval["anomaly_class"] == 3).astype(int).to_numpy(),
        mismatch_eval["anomaly_score"].to_numpy(dtype=float),
        mismatch_eval["is_anomaly_at_threshold"].astype(int).to_numpy()) if len(mismatch_eval) else {}

    names = {0: "Normal", 1: "Partial shading A4", 2: "Partial shading A5", 3: "Induced mismatch"}
    class_rows = []
    for label, name in names.items():
        subset = evaluation.loc[evaluation["anomaly_class"] == label]
        class_rows.append({
            "class_id": label, "class_name": name, "samples": int(len(subset)),
            "detected": int(subset["is_anomaly_at_threshold"].sum()),
            "recall": float(subset["is_anomaly_at_threshold"].mean()) if len(subset) else None,
            "mean_anomaly_score": float(subset["anomaly_score"].mean()) if len(subset) else None,
            "median_anomaly_score": float(subset["anomaly_score"].median()) if len(subset) else None,
        })
    class_metrics = pd.DataFrame(class_rows)

    output_dir.mkdir(parents=True, exist_ok=True)
    scored.to_csv(output_dir / "timestamp_scores_30s.csv", index=False)
    class_metrics.to_csv(output_dir / "class_metrics.csv", index=False)
    irradiance = test[["timestamp", "SolRad"]].groupby("timestamp", as_index=False).mean(numeric_only=True)
    irradiance["hour"] = irradiance["timestamp"].dt.floor("h")
    irradiance_hourly = irradiance.groupby("hour", as_index=False)["SolRad"].mean()
    hourly = (scored.assign(hour=scored["timestamp"].dt.floor("h"))
              .groupby("hour", as_index=False)
              .agg(mean_anomaly_score=("anomaly_score", "mean"),
                   max_anomaly_score=("anomaly_score", "max"),
                   timestamp_count=("timestamp", "count"))
              .merge(irradiance_hourly.rename(columns={"SolRad": "mean_irradiance_w_m2"}),
                     on="hour", how="left"))
    hourly.to_csv(output_dir / "hourly_summary.csv", index=False)
    string_summary = (test_long.groupby("string_id", as_index=False)
        .agg(observations=("timestamp", "count"), mean_current_a=("current_a", "mean"),
             mean_voltage_v=("voltage_v", "mean"), mean_power_w=("power_w", "mean"),
             mean_current_per_irradiance=("current_per_irradiance", "mean"),
             mean_power_per_irradiance=("power_per_irradiance", "mean")))
    string_summary.to_csv(output_dir / "string_summary.csv", index=False)

    manifest_path = data_dir / "raw" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    class_counts = {str(int(k)): int(v) for k, v in
                    test["anomaly_class"].value_counts(dropna=True).sort_index().items()}
    metrics = {
        "dataset": {
            "title": manifest.get("dataset_title", "FHC Twin-Plant Photovoltaic Anomaly Detection Dataset"),
            "record_id": manifest.get("record_id"), "record_doi": manifest.get("record_doi"),
            "license": manifest.get("license", "CC BY 4.0"),
            "train_rows_raw": int(len(train)), "test_rows_raw": int(len(test)),
            "train_timestamps_valid": int(train["timestamp"].nunique()),
            "test_timestamps_valid": int(test["timestamp"].nunique()),
            "train_string_observations_used": int(len(train_long)),
            "test_string_observations_used": int(len(test_long)),
            "timestamp_interval_seconds": 30, "class_counts_raw": class_counts,
            "synthetic_classes_excluded_from_physical_evaluation": list(SYNTHETIC_CLASSES),
        },
        "method": {
            "model": "IsolationForest", "n_estimators": 400, "random_state": 20261201,
            "features": list(FEATURE_COLUMNS), "training_data": "train.csv healthy twin plant only",
            "score_aggregation": "maximum anomaly score across four string observations per timestamp",
            "threshold": "99th percentile of timestamp-level maximum scores from healthy train.csv",
            "threshold_value": threshold,
            "evaluation_labels": "0 normal; 1 A4 partial shading; 2 A5 partial shading; 3 induced mismatch",
            "excluded_labels": "4–9 synthetic sensor/data-quality anomalies",
        },
        "physical_faults_1_3": physical_metrics, "partial_shading_1_2": shade_metrics,
        "induced_mismatch_3": mismatch_metrics,
        "limitations": [
            "The public FHC release has no module-plane coordinates, obstacle geometry, obstacle dimensions, shadow mask, or per-module shaded-area ground truth.",
            "Therefore this benchmark validates electrical anomaly response to physical shading/mismatch, not Mahras geometric shade_fraction or shaded_area_m2 directly.",
            "Class 3 is induced mismatch, not partial shading; it is reported separately and only included in the broader physical-fault metric.",
            "The dataset anomaly_class is timestamp-level; it does not identify which of the four strings was physically affected.",
            "This is an unsupervised anomaly-detection benchmark, not a direct simulation of DC/AC energy yield or inverter conversion.",
            "Only daylight rows with SolRad >= 50 W/m2 and non-negative string current/voltage are used for analysis; raw CSV files remain unchanged.",
            "Threshold sensitivity quantiles are calibrated exclusively from healthy training scores; the fixed test labels are used only for evaluation, never threshold selection.",
        ],
        "generated_utc": datetime.now(timezone.utc).isoformat(),
    }
    sensitivity = calculate_threshold_sensitivity(
        evaluation, train_timestamp["anomaly_score"].to_numpy(dtype=float))
    sensitivity.to_csv(output_dir / "threshold_sensitivity.csv", index=False)
    metrics["threshold_sensitivity"] = sensitivity.to_dict(orient="records")
    metrics["method"]["sensitivity_thresholds"] = (
        "95th, 97.5th, 99th, 99.5th and 99.9th percentiles of healthy train timestamp scores; "
        "all evaluated on the fixed test set; no test-label threshold selection")
    _write_json(output_dir / "metrics.json", metrics)
    _write_json(output_dir / "dataset_manifest_snapshot.json", manifest)
    figures = _make_plots(output_dir, scored, test, class_metrics, metrics, threshold,
                          train_timestamp["anomaly_score"].to_numpy(dtype=float), sensitivity)
    (output_dir / "report.md").write_text(build_report(metrics, class_metrics, figures), encoding="utf-8")
    return metrics


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the FHC electrical-response benchmark.")
    parser.add_argument("--data-dir", type=Path, default=Path("validations/solar_shadow_fhc/data"))
    parser.add_argument("--output-dir", type=Path, default=Path("validations/solar_shadow_fhc/results/latest"))
    args = parser.parse_args()
    metrics = run_validation(args.data_dir, args.output_dir)
    print(json.dumps({"physical_faults_1_3": metrics["physical_faults_1_3"],
                      "partial_shading_1_2": metrics["partial_shading_1_2"],
                      "induced_mismatch_3": metrics["induced_mismatch_3"],
                      "output_dir": str(args.output_dir)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
