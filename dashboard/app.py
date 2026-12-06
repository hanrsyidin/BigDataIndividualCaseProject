"""Dashboard Interaktif Analisis Rawat Inap Rumah Sakit New York (SPARCS 2021).

Menyajikan 8 visualisasi interaktif berbasis Plotly yang terhubung langsung ke
analisis A1-A8 (Tahap 7), dilengkapi 6 filter sidebar dinamis, ringkasan KPI,
benchmarking fasilitas rumah sakit, evaluasi model PySpark MLlib, dan benchmark
optimasi penyimpanan Parquet.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Analisis Rawat Inap SPARCS 2021 | Big Data Dashboard",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).resolve().parent.parent
SERVING_DIR = BASE_DIR / "data" / "serving"

PALETTE = {
    "navy": "#0F172A",
    "teal": "#0F766E",
    "blue": "#1D4ED8",
    "sky": "#0284C7",
    "amber": "#D97706",
    "coral": "#DC2626",
    "slate": "#64748B",
}

st.markdown(
    """
    <style>
    .block-container {padding-top: 1.4rem; padding-bottom: 1.5rem;}
    div[data-testid="stMetric"] {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 12px 16px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner="Memuat data serving layer...")
def load_serving_data() -> dict[str, pd.DataFrame]:
    """Muat seluruh berkas kubus agregasi Parquet dari data/serving/."""
    required = {
        "main": SERVING_DIR / "cube_main.parquet",
        "mdc": SERVING_DIR / "cube_mdc.parquet",
        "sev": SERVING_DIR / "cube_severity_mortality.parquet",
        "fac": SERVING_DIR / "cube_facility_hsa.parquet",
        "bench_a8": SERVING_DIR / "facility_benchmark_a8.parquet",
        "opt": SERVING_DIR / "optimization_benchmark.parquet",
        "ml": SERVING_DIR / "ml_results.parquet",
        "ml_imp": SERVING_DIR / "ml_feature_importance.parquet",
    }
    data = {}
    for key, path in required.items():
        if path.exists():
            data[key] = pd.read_parquet(path)
        else:
            data[key] = pd.DataFrame()
    return data


def apply_filters(
    df: pd.DataFrame,
    hsa_sel: list[str],
    reg_sel: list[str],
    adm_sel: list[str],
    age_sel: list[str],
    sev_sel: list[str],
    pay_sel: list[str],
) -> pd.DataFrame:
    """Terapkan filter sidebar hanya untuk kolom yang tersedia di tabel kubus."""
    if df.empty:
        return df
    mask = pd.Series(True, index=df.index)
    col_map = [
        ("hospital_service_area", hsa_sel),
        ("region_class", reg_sel),
        ("type_of_admission", adm_sel),
        ("age_group", age_sel),
        ("apr_severity_of_illness_description", sev_sel),
        ("payment_typology_1", pay_sel),
    ]
    for col, selected in col_map:
        if col in df.columns and selected:
            mask &= df[col].isin(selected)
    return df.loc[mask].copy()


def main() -> None:
    data = load_serving_data()
    df_main = data["main"]

    if df_main.empty:
        st.error(
            "Berkas serving layer (`data/serving/*.parquet`) belum tersedia. "
            "Jalankan skrip Tahap 6 dan Tahap 7 terlebih dahulu."
        )
        return

    # Sidebar: 6 Filter Interaktif
    st.sidebar.header("Filter Analisis")
    st.sidebar.caption("Saring seluruh indikator dan grafik berdasarkan segmen klinis maupun wilayah:")

    hsa_opts = sorted(df_main["hospital_service_area"].dropna().unique().tolist())
    reg_opts = sorted(df_main["region_class"].dropna().unique().tolist())
    adm_opts = sorted(df_main["type_of_admission"].dropna().unique().tolist())
    age_opts = (
        df_main[["age_group", "age_group_order"]]
        .drop_duplicates()
        .sort_values("age_group_order")["age_group"]
        .tolist()
    )
    sev_opts = (
        df_main[["apr_severity_of_illness_description", "apr_severity_of_illness_code"]]
        .drop_duplicates()
        .sort_values("apr_severity_of_illness_code")["apr_severity_of_illness_description"]
        .tolist()
    )
    pay_opts = sorted(df_main["payment_typology_1"].dropna().unique().tolist())

    hsa_sel = st.sidebar.multiselect("1. Wilayah Layanan (HSA)", hsa_opts, default=hsa_opts)
    reg_sel = st.sidebar.multiselect("2. Kelas Wilayah", reg_opts, default=reg_opts)
    adm_sel = st.sidebar.multiselect("3. Tipe Admisi", adm_opts, default=adm_opts)
    age_sel = st.sidebar.multiselect("4. Kelompok Usia", age_opts, default=age_opts)
    sev_sel = st.sidebar.multiselect("5. Tingkat Keparahan (APR Severity)", sev_opts, default=sev_opts)
    pay_sel = st.sidebar.multiselect("6. Sumber Pembayaran Utama", pay_opts, default=pay_opts)

    f_main = apply_filters(df_main, hsa_sel, reg_sel, adm_sel, age_sel, sev_sel, pay_sel)
    f_mdc = apply_filters(data["mdc"], hsa_sel, reg_sel, adm_sel, age_sel, sev_sel, pay_sel)
    f_sev = apply_filters(data["sev"], hsa_sel, reg_sel, adm_sel, age_sel, sev_sel, pay_sel)
    f_fac = apply_filters(data["fac"], hsa_sel, reg_sel, adm_sel, age_sel, sev_sel, pay_sel)

    total_pop_cases = int(df_main["n_cases"].sum())
    active_cases = int(f_main["n_cases"].sum()) if not f_main.empty else 0

    st.sidebar.markdown("---")
    st.sidebar.info(
        f"**Sampel Aktif:** {active_cases:,} dari {total_pop_cases:,} kasus bersih "
        f"({(active_cases / total_pop_cases * 100):.1f}%)"
    )
    st.sidebar.caption("Sumber: NYSDOH SPARCS De-Identified 2021 | Engine: PySpark + Apache Parquet")

    # Header Utama
    st.title("Analisis Pola Rawat Inap & Efisiensi Biaya Rumah Sakit New York (SPARCS 2021)")
    st.caption(
        "Dashboard interaktif Big Data Analytics (Jalur B: PySpark, Spark SQL, Parquet, MLlib, Plotly, Streamlit) — "
        "Seluruh angka bersumber dari tabel analitik tervalidasi."
    )

    if f_main.empty or active_cases == 0:
        st.warning("Tidak ada data yang cocok dengan kombinasi filter saat ini. Silakan perlonggar pilihan filter di sidebar.")
        return

    # Baris KPI Utama
    sum_los = float(f_main["sum_los"].sum())
    sum_costs = float(f_main["sum_costs"].sum())
    sum_charges = float(f_main["sum_charges"].sum())
    n_long = int(f_main["n_long_stay"].sum())
    n_exp = int(f_main["n_expired"].sum())
    avg_los = sum_los / active_cases
    pct_long = (n_long / active_cases) * 100
    avg_ccr = float(f_main["sum_ccr"].sum()) / active_cases
    pct_mort = (n_exp / active_cases) * 100

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Total Kasus Rawat Inap", f"{active_cases:,}", f"{active_cases / total_pop_cases * 100:.1f}% populasi")
    k2.metric("Rata-rata Lama Rawat (LOS)", f"{avg_los:.2f} hari", f"Mortalitas: {pct_mort:.2f}%")
    k3.metric("Proporsi Long Stay (>=7 hr)", f"{pct_long:.1f}%", f"{n_long:,} episode")
    k4.metric("Total Biaya Aktual (Costs)", f"${sum_costs / 1e9:.2f} Miliar", f"Tagihan: ${sum_charges / 1e9:.2f} Miliar")
    k5.metric("Rata-rata Cost-to-Charge Ratio", f"{avg_ccr:.3f}", f"Biaya/Kasus: ${sum_costs / active_cases:,.0f}")

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "1. Wilayah & Demografi (A1–A2)",
            "2. Diagnosis & Admisi (A3–A4)",
            "3. Diagnostik Keparahan, IGD & Efisiensi (A5–A7)",
            "4. Benchmarking RS, MLlib & Optimasi Spark (A8 + Bab 7)",
        ]
    )

    # TAB 1: V1 & V2
    with tab1:
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("V1. Beban Biaya & Volume Kasus per Wilayah (A1)")
            hsa_agg = (
                f_main.groupby(["hospital_service_area", "region_class", "population_2020"], as_index=False)
                .agg(n_cases=("n_cases", "sum"), sum_costs=("sum_costs", "sum"), sum_los=("sum_los", "sum"))
            )
            hsa_agg["costs_miliar"] = hsa_agg["sum_costs"] / 1e9
            hsa_agg["avg_los"] = hsa_agg["sum_los"] / hsa_agg["n_cases"]
            hsa_agg["kasus_per_100k"] = hsa_agg["n_cases"] * 100_000 / hsa_agg["population_2020"]
            hsa_agg = hsa_agg.sort_values("costs_miliar", ascending=True)

            fig_v1 = px.bar(
                hsa_agg,
                x="costs_miliar",
                y="hospital_service_area",
                color="region_class",
                orientation="h",
                text=hsa_agg["n_cases"].map(lambda x: f"{x:,.0f} kasus"),
                hover_data={"costs_miliar": ":.2f", "avg_los": ":.2f", "kasus_per_100k": ":,.1f"},
                labels={
                    "costs_miliar": "Total Biaya Aktual (Miliar USD)",
                    "hospital_service_area": "Wilayah Layanan (HSA)",
                    "region_class": "Kelas Wilayah",
                },
                color_discrete_map={
                    "Urban Metro": PALETTE["blue"],
                    "Suburban-Mixed": PALETTE["teal"],
                    "Rural-Upstate": PALETTE["amber"],
                },
            )
            fig_v1.update_layout(height=420, margin=dict(l=10, r=10, t=20, b=10), legend_title_text="Kelas")
            st.plotly_chart(fig_v1, width="stretch")

        with c2:
            st.subheader("V2. Rata-rata LOS Menurut Usia & Gender (A2)")
            demo_agg = (
                f_main[f_main["gender"].isin(["M", "F"])]
                .groupby(["age_group_order", "age_group", "gender"], as_index=False)
                .agg(n_cases=("n_cases", "sum"), sum_los=("sum_los", "sum"), n_long=("n_long_stay", "sum"))
                .sort_values(["age_group_order", "gender"])
            )
            if not demo_agg.empty:
                demo_agg["avg_los"] = demo_agg["sum_los"] / demo_agg["n_cases"]
                demo_agg["pct_long_stay"] = demo_agg["n_long"] / demo_agg["n_cases"] * 100
                fig_v2 = px.bar(
                    demo_agg,
                    x="age_group",
                    y="avg_los",
                    color="gender",
                    barmode="group",
                    text=demo_agg["avg_los"].map(lambda x: f"{x:.2f} hr"),
                    hover_data={"n_cases": ":,.0f", "pct_long_stay": ":.1f"},
                    labels={
                        "age_group": "Kelompok Usia",
                        "avg_los": "Rata-rata Lama Rawat (Hari)",
                        "gender": "Jenis Kelamin",
                    },
                    color_discrete_map={"F": PALETTE["teal"], "M": PALETTE["navy"]},
                )
                fig_v2.update_layout(height=420, margin=dict(l=10, r=10, t=20, b=10))
                st.plotly_chart(fig_v2, width="stretch")
            else:
                st.info("Data usia/gender untuk pilihan filter ini kosong.")

    # TAB 2: V3 & V4
    with tab2:
        c3, c4 = st.columns([1.25, 1.0])
        with c3:
            st.subheader("V3. Top 15 Diagnosis Utama (APR MDC) Berdasarkan Total Biaya (A3)")
            if not f_mdc.empty:
                mdc_agg = (
                    f_mdc.groupby("apr_mdc_description", as_index=False)
                    .agg(n_cases=("n_cases", "sum"), sum_costs=("sum_costs", "sum"), sum_los=("sum_los", "sum"))
                    .sort_values("sum_costs", ascending=False)
                    .head(15)
                )
                mdc_agg["costs_miliar"] = mdc_agg["sum_costs"] / 1e9
                mdc_agg["avg_cost"] = mdc_agg["sum_costs"] / mdc_agg["n_cases"]
                mdc_agg["short_label"] = mdc_agg["apr_mdc_description"].str.slice(0, 44)
                mdc_agg = mdc_agg.sort_values("costs_miliar", ascending=True)

                fig_v3 = px.bar(
                    mdc_agg,
                    x="costs_miliar",
                    y="short_label",
                    orientation="h",
                    color="avg_cost",
                    color_continuous_scale="Tealgrn",
                    hover_data={"apr_mdc_description": True, "n_cases": ":,.0f", "avg_cost": ":$,.0f"},
                    labels={
                        "costs_miliar": "Total Biaya Aktual (Miliar USD)",
                        "short_label": "Kategori Diagnosis (APR MDC)",
                        "avg_cost": "Biaya/Kasus (USD)",
                    },
                )
                fig_v3.update_layout(height=480, margin=dict(l=10, r=10, t=20, b=10))
                st.plotly_chart(fig_v3, width="stretch")
            else:
                st.info("Data diagnosis tidak tersedia untuk filter ini.")

        with c4:
            st.subheader("V4. Komposisi Tipe Admisi & Pembayar Utama (A4)")
            adm_agg = (
                f_main.groupby("type_of_admission", as_index=False)
                .agg(n_cases=("n_cases", "sum"), sum_costs=("sum_costs", "sum"))
                .sort_values("n_cases", ascending=False)
            )
            fig_v4a = px.pie(
                adm_agg,
                values="n_cases",
                names="type_of_admission",
                hole=0.48,
                color_discrete_sequence=px.colors.qualitative.Safe,
            )
            fig_v4a.update_layout(height=240, margin=dict(l=10, r=10, t=10, b=10), title="Proporsi Tipe Admisi")
            st.plotly_chart(fig_v4a, width="stretch")

            pay_agg = (
                f_main.groupby("payment_typology_1", as_index=False)
                .agg(n_cases=("n_cases", "sum"), sum_costs=("sum_costs", "sum"))
                .sort_values("n_cases", ascending=True)
                .tail(8)
            )
            pay_agg["costs_miliar"] = pay_agg["sum_costs"] / 1e9
            fig_v4b = px.bar(
                pay_agg,
                x="n_cases",
                y="payment_typology_1",
                orientation="h",
                text=pay_agg["costs_miliar"].map(lambda x: f"${x:.2f}B"),
                labels={"n_cases": "Jumlah Kasus", "payment_typology_1": "Pembayar Utama"},
                color_discrete_sequence=[PALETTE["blue"]],
            )
            fig_v4b.update_layout(height=240, margin=dict(l=10, r=10, t=25, b=10), title="Volume & Biaya per Sumber Pembayaran")
            st.plotly_chart(fig_v4b, width="stretch")

    # TAB 3: V5, V6, V7
    with tab3:
        c5, c6 = st.columns(2)
        with c5:
            st.subheader("V5. Matriks Keparahan x Risiko Mortalitas (A5)")
            if not f_sev.empty:
                sev_agg = (
                    f_sev.groupby(["apr_severity_of_illness_code", "apr_severity_of_illness_description", "apr_risk_of_mortality"], as_index=False)
                    .agg(n_cases=("n_cases", "sum"), sum_los=("sum_los", "sum"), n_expired=("n_expired", "sum"), sum_costs=("sum_costs", "sum"))
                )
                sev_agg["avg_los"] = sev_agg["sum_los"] / sev_agg["n_cases"]
                sev_agg["pct_mort"] = sev_agg["n_expired"] / sev_agg["n_cases"] * 100

                metric_choice = st.radio(
                    "Metrik Heatmap:",
                    ["Rata-rata LOS (hari)", "Tingkat Mortalitas In-Hospital (%)"],
                    horizontal=True,
                )
                val_col = "avg_los" if "LOS" in metric_choice else "pct_mort"
                pivot_df = sev_agg.pivot(
                    index="apr_severity_of_illness_description",
                    columns="apr_risk_of_mortality",
                    values=val_col,
                )
                sev_order = [s for s in ["Minor", "Moderate", "Major", "Extreme"] if s in pivot_df.index]
                risk_order = [r for r in ["Minor", "Moderate", "Major", "Extreme"] if r in pivot_df.columns]
                pivot_df = pivot_df.reindex(index=sev_order, columns=risk_order)

                fig_v5 = px.imshow(
                    pivot_df,
                    text_auto=".2f",
                    color_continuous_scale="YlOrRd",
                    labels={"x": "Risiko Mortalitas", "y": "Tingkat Keparahan (APR Severity)", "color": metric_choice},
                )
                fig_v5.update_layout(height=390, margin=dict(l=10, r=10, t=20, b=10))
                st.plotly_chart(fig_v5, width="stretch")

        with c6:
            st.subheader("V6. Dampak Jalur Masuk IGD vs Non-IGD (A6)")
            ed_agg = (
                f_main.groupby(["apr_severity_of_illness_code", "apr_severity_of_illness_description", "emergency_department_indicator"], as_index=False)
                .agg(n_cases=("n_cases", "sum"), sum_costs=("sum_costs", "sum"), n_long=("n_long_stay", "sum"))
                .sort_values("apr_severity_of_illness_code")
            )
            ed_agg["avg_cost"] = ed_agg["sum_costs"] / ed_agg["n_cases"]
            ed_agg["pct_long"] = ed_agg["n_long"] / ed_agg["n_cases"] * 100
            ed_agg["Jalur Masuk"] = ed_agg["emergency_department_indicator"].map({"Y": "Via IGD (Y)", "N": "Non-IGD (N)"})

            fig_v6 = px.bar(
                ed_agg,
                x="apr_severity_of_illness_description",
                y="pct_long",
                color="Jalur Masuk",
                barmode="group",
                text=ed_agg["pct_long"].map(lambda x: f"{x:.1f}%"),
                hover_data={"avg_cost": ":$,.0f", "n_cases": ":,.0f"},
                labels={
                    "apr_severity_of_illness_description": "Tingkat Keparahan",
                    "pct_long": "Proporsi Long Stay >= 7 Hari (%)",
                },
                color_discrete_map={"Via IGD (Y)": PALETTE["coral"], "Non-IGD (N)": PALETTE["sky"]},
            )
            fig_v6.update_layout(height=425, margin=dict(l=10, r=10, t=30, b=10))
            st.plotly_chart(fig_v6, width="stretch")

        st.subheader("V7. Disparitas Efisiensi Biaya (CCR vs Biaya/Hari) Menurut Pembayar & Kelas Wilayah (A7)")
        eff_agg = (
            f_main.groupby(["region_class", "payment_typology_1"], as_index=False)
            .agg(
                n_cases=("n_cases", "sum"),
                sum_costs=("sum_costs", "sum"),
                sum_charges=("sum_charges", "sum"),
                sum_ccr=("sum_ccr", "sum"),
                sum_cost_per_day=("sum_cost_per_day", "sum"),
            )
        )
        eff_agg = eff_agg[eff_agg["n_cases"] >= 500].copy()
        if not eff_agg.empty:
            eff_agg["avg_ccr"] = eff_agg["sum_ccr"] / eff_agg["n_cases"]
            eff_agg["avg_cost_per_day"] = eff_agg["sum_cost_per_day"] / eff_agg["n_cases"]
            fig_v7 = px.scatter(
                eff_agg,
                x="avg_ccr",
                y="avg_cost_per_day",
                size="n_cases",
                color="region_class",
                hover_name="payment_typology_1",
                hover_data={"n_cases": ":,.0f", "avg_ccr": ":.3f", "avg_cost_per_day": ":$,.0f"},
                labels={
                    "avg_ccr": "Rata-rata Cost-to-Charge Ratio (CCR)",
                    "avg_cost_per_day": "Rata-rata Biaya per Hari (USD)",
                    "region_class": "Kelas Wilayah",
                },
                color_discrete_map={
                    "Urban Metro": PALETTE["blue"],
                    "Suburban-Mixed": PALETTE["teal"],
                    "Rural-Upstate": PALETTE["amber"],
                },
            )
            fig_v7.update_layout(height=360, margin=dict(l=10, r=10, t=15, b=10))
            st.plotly_chart(fig_v7, width="stretch")

    # TAB 4: V8 + MLlib + Optimasi
    with tab4:
        st.subheader("V8. Benchmarking Rumah Sakit (Window Function & JOIN Referensi HSA — A8)")
        df_a8 = data["bench_a8"]
        if not df_a8.empty:
            a8_filt = df_a8[
                df_a8["hospital_service_area"].isin(hsa_sel) & df_a8["region_class"].isin(reg_sel)
            ].copy()
            if not a8_filt.empty:
                fig_v8 = px.scatter(
                    a8_filt,
                    x="avg_los",
                    y="avg_cost_usd",
                    size="total_kasus",
                    color="cost_dev_pct_vs_hsa",
                    color_continuous_scale="RdYlGn_r",
                    hover_name="facility_name",
                    hover_data={
                        "hospital_service_area": True,
                        "total_kasus": ":,.0f",
                        "avg_cost_usd": ":$,.0f",
                        "hsa_mean_cost_usd": ":$,.0f",
                        "cost_dev_pct_vs_hsa": ":+.1f",
                    },
                    labels={
                        "avg_los": "Rata-rata LOS Rumah Sakit (Hari)",
                        "avg_cost_usd": "Rata-rata Biaya per Kasus (USD)",
                        "cost_dev_pct_vs_hsa": "Deviasi Biaya vs Rata-rata HSA (%)",
                    },
                )
                fig_v8.update_layout(height=400, margin=dict(l=10, r=10, t=15, b=10))
                st.plotly_chart(fig_v8, width="stretch")

                with st.expander("Lihat Tabel Peringkat Efisiensi Rumah Sakit (>= 1.000 kasus)"):
                    st.dataframe(
                        a8_filt[
                            [
                                "facility_name",
                                "hospital_service_area",
                                "total_kasus",
                                "avg_los",
                                "avg_cost_usd",
                                "hsa_mean_cost_usd",
                                "cost_dev_pct_vs_hsa",
                                "rank_cost_in_hsa",
                            ]
                        ].sort_values("cost_dev_pct_vs_hsa", ascending=False),
                        width="stretch",
                        hide_index=True,
                    )

        st.markdown("---")
        m_col1, m_col2 = st.columns(2)
        with m_col1:
            st.subheader("Evaluasi Model PySpark MLlib (Prediksi Long Stay)")
            df_ml = data["ml"]
            df_imp = data["ml_imp"]
            if not df_ml.empty:
                st.dataframe(df_ml, width="stretch", hide_index=True)
            if not df_imp.empty:
                imp_top = df_imp.head(10).sort_values("importance", ascending=True)
                fig_imp = px.bar(
                    imp_top,
                    x="importance",
                    y="feature",
                    orientation="h",
                    labels={"importance": "Skor Kepentingan Fitur", "feature": "Fitur Klinis / Operasional"},
                    color_discrete_sequence=[PALETTE["teal"]],
                    title="Top 10 Fitur Penentu Rawat Inap Panjang (Random Forest)",
                )
                fig_imp.update_layout(height=340, margin=dict(l=10, r=10, t=35, b=10))
                st.plotly_chart(fig_imp, width="stretch")

        with m_col2:
            st.subheader("Benchmark Optimasi Query Spark (Bab 7.3)")
            df_opt = data["opt"]
            if not df_opt.empty:
                st.dataframe(df_opt, width="stretch", hide_index=True)
                fig_opt = px.bar(
                    df_opt,
                    x="scenario",
                    y="avg_exec_sec",
                    text=df_opt["avg_exec_sec"].map(lambda x: f"{x:.2f} dtk"),
                    labels={"scenario": "Skenario Eksekusi", "avg_exec_sec": "Waktu Eksekusi Rata-rata (Detik)"},
                    color="scenario",
                    color_discrete_sequence=[PALETTE["coral"], PALETTE["teal"], PALETTE["blue"]],
                    title="Perbandingan Waktu Eksekusi: CSV Full Scan vs Parquet Terpartisi",
                )
                fig_opt.update_layout(height=340, showlegend=False, margin=dict(l=10, r=10, t=35, b=10))
                st.plotly_chart(fig_opt, width="stretch")


if __name__ == "__main__":
    main()
