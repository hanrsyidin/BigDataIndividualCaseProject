"""Pembuat Gambar Grafik & Pratinjau Visual untuk Laporan Bab 5, 7, dan 8.

Menggunakan Plotly + Kaleido untuk mengekspor grafik PNG berkualitas tinggi
dari hasil aktual di logs/*.json dan data/serving/*.parquet.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOGS_DIR = PROJECT_ROOT / "logs"
SERVING_DIR = PROJECT_ROOT / "data" / "serving"
FIG_DIR = PROJECT_ROOT / "docs" / "figures"


def fig5_quality_metrics() -> None:
    """Buat grafik metrik kualitas data Sebelum vs Sesudah Cleaning (Bab 5)."""
    log5 = json.loads((LOGS_DIR / "stage5_cleaning_log.json").read_text(encoding="utf-8"))
    qm = log5["quality_metrics_comparison"]
    rules = log5["validation_rules"]

    fig = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=(
            "Perbandingan Kualitas Data Sebelum vs Sesudah",
            f"Temuan Kualitas per Aturan (Retensi Akhir: {qm['retention_pct']}%)",
        ),
        horizontal_spacing=0.16,
    )

    labels = ["Null Total (%)", "Null Inti (%)", "Duplikat (rb)", "Out of Range (rb)"]
    before_vals = [
        qm["missing_pct_before"],
        qm["core_missing_pct_before"],
        qm["duplicates_before"] / 1000.0,
        qm["out_of_range_before"] / 1000.0,
    ]
    after_vals = [
        qm["missing_pct_after"],
        qm["core_missing_pct_after"],
        qm["duplicates_after"] / 1000.0,
        qm["out_of_range_after"] / 1000.0,
    ]

    fig.add_trace(
        go.Bar(
            name="Sebelum Cleaning",
            x=labels,
            y=before_vals,
            marker_color="#EF4444",
            text=[f"{v:.2f}" for v in before_vals],
            textposition="outside",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Bar(
            name="Sesudah Cleaning",
            x=labels,
            y=after_vals,
            marker_color="#0F766E",
            text=[f"{v:.2f}" for v in after_vals],
            textposition="outside",
        ),
        row=1,
        col=1,
    )

    r_names = [f"Aturan {r['no']}: {r['dimension']}" for r in reversed(rules)]
    r_vals = [r["violations_found"] / 1000.0 for r in reversed(rules)]
    fig.add_trace(
        go.Bar(
            name="Temuan (ribu baris)",
            x=r_vals,
            y=r_names,
            orientation="h",
            marker_color="#1D4ED8",
            text=[f"{v:,.1f}k" for v in r_vals],
            textposition="outside",
            showlegend=False,
        ),
        row=1,
        col=2,
    )

    fig.update_layout(
        template="plotly_white",
        barmode="group",
        height=460,
        width=1180,
        legend=dict(orientation="h", yanchor="bottom", y=1.08, xanchor="left", x=0.0),
        margin=dict(l=40, r=60, t=80, b=40),
    )
    fig.write_image(str(FIG_DIR / "fig5_quality_before_after.png"), scale=2)


def fig7_optimization() -> None:
    """Buat grafik benchmark optimasi query CSV vs Parquet Terpartisi vs Cache (Bab 7.3)."""
    bench = json.loads((LOGS_DIR / "stage7_optimization_benchmark.json").read_text(encoding="utf-8"))
    scenarios = bench["scenarios"]
    short_names = [
        "1. CSV Full Scan",
        "2. Parquet + Pruning",
        "3. Parquet + Cache",
    ]
    times = [s["avg_exec_sec"] for s in scenarios]
    ios = [s["data_scanned_mb"] for s in scenarios]
    colors = ["#DC2626", "#0F766E", "#1D4ED8"]

    fig = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=(
            "Waktu Eksekusi Rata-rata (3x Run)",
            f"Reduksi Pembacaan Disk ({bench['io_reduction_pct']}% lebih kecil di NYC)",
        ),
        horizontal_spacing=0.12,
    )

    fig.add_trace(
        go.Bar(
            x=short_names,
            y=times,
            marker_color=colors,
            text=[f"{t:.2f}s ({s['speedup_vs_csv']}x)" for t, s in zip(times, scenarios)],
            textposition="outside",
            showlegend=False,
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Bar(
            x=short_names,
            y=ios,
            marker_color=colors,
            text=[f"{v:.1f} MB" for v in ios],
            textposition="outside",
            showlegend=False,
        ),
        row=1,
        col=2,
    )

    fig.update_yaxes(title_text="Detik", range=[0, max(times) * 1.25], row=1, col=1)
    fig.update_yaxes(title_text="MB Disk Dipindai", range=[0, max(ios) * 1.25], row=1, col=2)
    fig.update_layout(template="plotly_white", height=430, width=1140, margin=dict(l=50, r=40, t=70, b=40))
    fig.write_image(str(FIG_DIR / "fig7_optimization_benchmark.png"), scale=2)


def fig7_ml() -> None:
    """Buat grafik performa model MLlib dan Top 10 Feature Importance (Bab 7.4)."""
    ml = json.loads((LOGS_DIR / "stage7_ml_results.json").read_text(encoding="utf-8"))
    models = ml["models"]
    top_imp = list(reversed(ml["top_15_feature_importances_rf"][:10]))

    fig = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=(
            "Evaluasi Klasifikasi Long Stay (>= 7 Hari)",
            "Top 10 Fitur Penentu (Random Forest)",
        ),
        horizontal_spacing=0.22,
    )

    metrics = ["AUC-ROC", "AUC-PR", "Accuracy", "F1 (Weighted)", "F1 (Long Stay)"]
    lr_vals = [models[0]["auc_roc"], models[0]["auc_pr"], models[0]["accuracy"], models[0]["f1_weighted"], models[0]["f1_pos"]]
    rf_vals = [models[1]["auc_roc"], models[1]["auc_pr"], models[1]["accuracy"], models[1]["f1_weighted"], models[1]["f1_pos"]]

    fig.add_trace(
        go.Bar(name="Logistic Regression", x=metrics, y=lr_vals, marker_color="#1D4ED8", text=[f"{v:.3f}" for v in lr_vals], textposition="outside"),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Bar(name="Random Forest", x=metrics, y=rf_vals, marker_color="#0F766E", text=[f"{v:.3f}" for v in rf_vals], textposition="outside"),
        row=1,
        col=1,
    )

    feats = [item["feature"][:34] for item in top_imp]
    scores = [item["importance"] for item in top_imp]
    fig.add_trace(
        go.Bar(
            x=scores,
            y=feats,
            orientation="h",
            marker_color="#0284C7",
            text=[f"{v:.4f}" for v in scores],
            textposition="outside",
            showlegend=False,
        ),
        row=1,
        col=2,
    )

    fig.update_yaxes(range=[0, 1.15], row=1, col=1)
    fig.update_layout(
        template="plotly_white",
        barmode="group",
        height=470,
        width=1220,
        legend=dict(orientation="h", yanchor="bottom", y=1.08, xanchor="left", x=0.0),
        margin=dict(l=40, r=70, t=80, b=40),
    )
    fig.write_image(str(FIG_DIR / "fig7_ml_performance.png"), scale=2)


def fig8_dashboard_previews() -> None:
    """Buat pratinjau panel visualisasi dashboard V1-V8 untuk lampiran gambar Bab 8.1."""
    df_main = pd.read_parquet(SERVING_DIR / "cube_main.parquet")
    df_mdc = pd.read_parquet(SERVING_DIR / "cube_mdc.parquet")
    df_sev = pd.read_parquet(SERVING_DIR / "cube_severity_mortality.parquet")
    df_a8 = pd.read_parquet(SERVING_DIR / "facility_benchmark_a8.parquet")

    total_cases = int(df_main["n_cases"].sum())
    avg_los = df_main["sum_los"].sum() / total_cases
    pct_long = df_main["n_long_stay"].sum() / total_cases * 100
    tot_costs_b = df_main["sum_costs"].sum() / 1e9
    avg_ccr = df_main["sum_ccr"].sum() / total_cases

    # Preview 1: V1, V2, V3, V4
    fig1 = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=(
            "V1. Total Biaya Aktual per HSA (Miliar USD)",
            "V2. Rata-rata LOS (Hari) Usia x Gender",
            "V3. Top 10 Diagnosis APR MDC (Miliar USD)",
            "V4. Volume Kasus per Pembayar Utama (Ribu)",
        ),
        horizontal_spacing=0.22,
        vertical_spacing=0.16,
    )

    hsa = df_main.groupby("hospital_service_area", as_index=False).agg(sum_costs=("sum_costs", "sum"))
    hsa["costs_b"] = hsa["sum_costs"] / 1e9
    hsa = hsa.sort_values("costs_b")
    fig1.add_trace(go.Bar(x=hsa["costs_b"], y=hsa["hospital_service_area"], orientation="h", marker_color="#1D4ED8", showlegend=False), row=1, col=1)

    demo = (
        df_main[df_main["gender"].isin(["M", "F"])]
        .groupby(["age_group_order", "age_group", "gender"], as_index=False)
        .agg(n_cases=("n_cases", "sum"), sum_los=("sum_los", "sum"))
        .sort_values(["age_group_order", "gender"])
    )
    demo["avg_los"] = demo["sum_los"] / demo["n_cases"]
    for g, clr in [("F", "#0F766E"), ("M", "#0F172A")]:
        sub = demo[demo["gender"] == g]
        fig1.add_trace(go.Bar(name=f"Gender {g}", x=sub["age_group"], y=sub["avg_los"], marker_color=clr), row=1, col=2)

    mdc = df_mdc.groupby("apr_mdc_description", as_index=False).agg(sum_costs=("sum_costs", "sum")).sort_values("sum_costs", ascending=False).head(10)
    mdc["costs_b"] = mdc["sum_costs"] / 1e9
    mdc = mdc.sort_values("costs_b")
    fig1.add_trace(go.Bar(x=mdc["costs_b"], y=mdc["apr_mdc_description"].str.slice(0, 30), orientation="h", marker_color="#0F766E", showlegend=False), row=2, col=1)

    pay = df_main.groupby("payment_typology_1", as_index=False).agg(n_cases=("n_cases", "sum")).sort_values("n_cases").tail(7)
    fig1.add_trace(go.Bar(x=pay["n_cases"] / 1e3, y=pay["payment_typology_1"], orientation="h", marker_color="#0284C7", showlegend=False), row=2, col=2)

    fig1.update_layout(
        template="plotly_white",
        barmode="group",
        height=760,
        width=1280,
        title_text=(
            f"Pratinjau Dashboard (Bagian 1) — KPI Global: {total_cases:,} Kasus | Avg LOS: {avg_los:.2f} hr | "
            f"Long Stay: {pct_long:.1f}% | Total Biaya: ${tot_costs_b:.2f} Miliar | CCR: {avg_ccr:.3f}"
        ),
        margin=dict(l=40, r=40, t=90, b=40),
    )
    fig1.write_image(str(FIG_DIR / "fig8_dashboard_preview_overview.png"), scale=2)

    # Preview 2: V5, V6, V7, V8
    fig2 = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=(
            "V5. Heatmap Mortalitas (%): Keparahan x Risiko",
            "V6. Proporsi Long Stay (%): Via IGD vs Non-IGD",
            "V7. Rata-rata Biaya per Hari (USD) per Kelas Wilayah",
            "V8. Benchmarking RS: Avg LOS vs Avg Biaya (Ribu USD)",
        ),
        horizontal_spacing=0.14,
        vertical_spacing=0.16,
    )

    sev = df_sev.groupby(["apr_severity_of_illness_description", "apr_risk_of_mortality"], as_index=False).agg(
        n_cases=("n_cases", "sum"), n_expired=("n_expired", "sum")
    )
    sev["pct_mort"] = sev["n_expired"] / sev["n_cases"] * 100
    piv_sev = sev.pivot(index="apr_severity_of_illness_description", columns="apr_risk_of_mortality", values="pct_mort").reindex(
        index=["Minor", "Moderate", "Major", "Extreme"],
        columns=["Minor", "Moderate", "Major", "Extreme"],
    )
    fig2.add_trace(
        go.Heatmap(
            z=piv_sev.values,
            x=list(piv_sev.columns),
            y=list(piv_sev.index),
            colorscale="YlOrRd",
            text=[[f"{v:.2f}%" if pd.notna(v) else "" for v in row] for row in piv_sev.values],
            texttemplate="%{text}",
            showscale=False,
        ),
        row=1,
        col=1,
    )

    ed = df_main.groupby(["apr_severity_of_illness_code", "apr_severity_of_illness_description", "emergency_department_indicator"], as_index=False).agg(
        n_cases=("n_cases", "sum"), n_long=("n_long_stay", "sum")
    ).sort_values("apr_severity_of_illness_code")
    ed["pct_long"] = ed["n_long"] / ed["n_cases"] * 100
    for code, lbl, clr in [("Y", "Via IGD", "#DC2626"), ("N", "Non-IGD", "#0284C7")]:
        sub = ed[ed["emergency_department_indicator"] == code]
        fig2.add_trace(go.Bar(name=lbl, x=sub["apr_severity_of_illness_description"], y=sub["pct_long"], marker_color=clr), row=1, col=2)

    eff = df_main.groupby("region_class", as_index=False).agg(n_cases=("n_cases", "sum"), sum_cpd=("sum_cost_per_day", "sum"))
    eff["avg_cpd"] = eff["sum_cpd"] / eff["n_cases"]
    fig2.add_trace(
        go.Bar(
            x=eff["region_class"],
            y=eff["avg_cpd"],
            marker_color=["#1D4ED8", "#0F766E", "#D97706"][: len(eff)],
            text=[f"${v:,.0f}/hr" for v in eff["avg_cpd"]],
            textposition="outside",
            showlegend=False,
        ),
        row=2,
        col=1,
    )

    fig2.add_trace(
        go.Scatter(
            x=df_a8["avg_los"],
            y=df_a8["avg_cost_usd"] / 1000.0,
            mode="markers",
            marker=dict(
                size=8,
                color=df_a8["cost_dev_pct_vs_hsa"],
                colorscale="RdYlGn_r",
                showscale=True,
                colorbar=dict(title="Deviasi %", y=0.22, len=0.4),
            ),
            showlegend=False,
        ),
        row=2,
        col=2,
    )

    fig2.update_layout(
        template="plotly_white",
        barmode="group",
        height=760,
        width=1280,
        title_text="Pratinjau Dashboard (Bagian 2): Diagnostik Keparahan, IGD, Efisiensi & Benchmarking RS",
        margin=dict(l=40, r=40, t=90, b=40),
    )
    fig2.write_image(str(FIG_DIR / "fig8_dashboard_preview_diagnostic.png"), scale=2)


def main() -> int:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig5_quality_metrics()
    fig7_optimization()
    fig7_ml()
    fig8_dashboard_previews()
    print("[Tahap 8] Semua figur laporan berhasil dibuat di docs/figures/.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
