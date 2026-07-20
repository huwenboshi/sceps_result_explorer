import os
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="scEPS Result Explorer", layout="wide")

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")

STATISTICS = ["OMEGA_DIFF", "OMEGA_GWAS", "OMEGA_CONTROL", "OMEGA_REST", "OMEGA_OVERALL"]

STAT_LABELS = {
    "OMEGA_GWAS": "ω²<sub>gwas</sub>",
    "OMEGA_CONTROL": "ω²<sub>ctrl</sub>",
    "OMEGA_REST": "ω²<sub>rest</sub>",
    "OMEGA_OVERALL": "ω²<sub>overall</sub>",
    "OMEGA_DIFF": "<i>d</i>",
}

STAT_LABELS_PLAIN = {
    "OMEGA_GWAS": "ω² gwas",
    "OMEGA_CONTROL": "ω² ctrl",
    "OMEGA_REST": "ω² rest",
    "OMEGA_OVERALL": "ω² overall",
    "OMEGA_DIFF": "d",
}

DATASET_CONFIG = {
    "SEAAD": {
        "label_col": "Subclass",
        "hover_cols": ["Class", "Subclass", "Supertype"],
    },
    "TGen": {
        "label_col": "meta_manualAnnotation1",
        "hover_cols": ["cellCompartment", "meta_manualAnnotation1"],
    },
    "ROSMAP": {
        "label_col": "cell.type",
        "hover_cols": ["cell.type", "state"],
    },
}


def get_dataset_prefix(filename):
    for prefix in DATASET_CONFIG:
        if filename.startswith(prefix):
            return prefix
    return None


FILE_ORDER = [
    "SEAAD_CS",
    "SEAAD_ADPRS",
    "SEAAD_MSPRS",
    "SEAAD_PDPRS",
    "TGen_IPF.",
    "TGen_IPFPRS",
    "TGen_COPDPRS",
    "TGen_FEV1FVC",
    "ROSMAP_CS",
]


def list_data_files():
    all_files = [f for f in os.listdir(DATA_DIR) if f.endswith(".txt.gz")]
    ordered = []
    for prefix in FILE_ORDER:
        for f in all_files:
            if f.startswith(prefix) and f not in ordered:
                ordered.append(f)
    return ordered


@st.cache_data(show_spinner="Loading data...")
def load_data(filename):
    path = os.path.join(DATA_DIR, filename)
    prefix = get_dataset_prefix(filename)
    config = DATASET_CONFIG[prefix]

    cols_needed = [
        "CELL", "UMAP_1", "UMAP_2",
    ]
    for stat in STATISTICS:
        cols_needed.extend([stat, f"SE_{stat}", f"P_Z_{stat}"])
    cols_needed.extend(config["hover_cols"])

    df = pd.read_csv(path, sep="\t", usecols=lambda c: c in cols_needed)
    return df


def build_figure(df, stat, config, filename, dot_size=1.5, downsample_n=None):
    if downsample_n and downsample_n < len(df):
        df = df.sample(n=downsample_n, random_state=42)

    se_col = f"SE_{stat}"
    p_col = f"P_Z_{stat}"

    max_abs = np.percentile(np.abs(df[stat].dropna()), 99.5)

    hover_parts = [
        f"<b>{STAT_LABELS[stat]}</b>: %{{customdata[0]:.4e}}<br>",
        f"<b>SE</b>: %{{customdata[1]:.4e}}<br>",
        f"<b>p-value</b>: %{{customdata[2]:.4e}}<br>",
        "<br>",
    ]
    custom_cols = [stat, se_col, p_col]
    for i, col in enumerate(config["hover_cols"]):
        hover_parts.append(f"<b>{col}</b>: %{{customdata[{i + 3}]}}<br>")
        custom_cols.append(col)

    customdata = df[custom_cols].values
    hovertemplate = "".join(hover_parts) + "<extra></extra>"

    fig = go.Figure()

    fig.add_trace(go.Scattergl(
        x=df["UMAP_1"],
        y=df["UMAP_2"],
        mode="markers",
        marker=dict(
            size=dot_size,
            color=df[stat],
            colorscale="RdBu_r",
            cmin=-max_abs,
            cmax=max_abs,
            colorbar=dict(title=STAT_LABELS[stat], thickness=15),
            opacity=0.7,
        ),
        customdata=customdata,
        hovertemplate=hovertemplate,
    ))

    label_col = config["label_col"]
    centroids = df.groupby(label_col)[["UMAP_1", "UMAP_2"]].median()
    for ct, row in centroids.iterrows():
        fig.add_annotation(
            x=row["UMAP_1"],
            y=row["UMAP_2"],
            text=f"<b>{ct}</b>",
            showarrow=False,
            font=dict(size=9, color="black"),
            bgcolor="rgba(255,255,255,0.6)",
            borderpad=1,
        )

    fig.update_layout(
        title=dict(text=f"{filename} — {STAT_LABELS[stat]}", x=0.5),
        xaxis=dict(title="UMAP 1", showgrid=False, zeroline=False),
        yaxis=dict(title="UMAP 2", showgrid=False, zeroline=False),
        plot_bgcolor="white",
        width=900,
        height=700,
        margin=dict(l=40, r=40, t=80, b=40),
    )

    return fig


def main():
    st.title("scEPS Result Explorer")

    files = list_data_files()
    if not files:
        st.error(f"No data files found in {DATA_DIR}")
        return

    with st.sidebar:
        st.header("Settings")

        def format_filename(f):
            return f.split(".")[0].replace("_", "-")

        selected_file = st.selectbox("Dataset", files, format_func=format_filename)

        selected_stat = st.radio(
            "Statistic",
            STATISTICS,
            format_func=lambda s: STAT_LABELS_PLAIN[s],
        )

        prefix = get_dataset_prefix(selected_file)
        config = DATASET_CONFIG[prefix]

        df = load_data(selected_file)
        n_cells = len(df)

        st.markdown(f"**Cells**: {n_cells:,}")

        dot_size = st.slider("Dot size", min_value=0.5, max_value=10.0, value=1.5, step=0.5)

        downsample_n = None
        if n_cells > 200_000:
            use_downsample = st.checkbox("Downsample for performance", value=False)
            if use_downsample:
                downsample_n = st.slider(
                    "Number of cells to display",
                    min_value=50_000,
                    max_value=n_cells,
                    value=min(200_000, n_cells),
                    step=50_000,
                )

    fig = build_figure(df, selected_stat, config, selected_file, dot_size, downsample_n)
    st.plotly_chart(fig, use_container_width=True)


if __name__ == "__main__":
    main()
