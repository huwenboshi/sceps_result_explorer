import os
import sys

import numpy as np
import plotly.graph_objects as go
import streamlit as st

# `streamlit run` puts the script's directory on sys.path, but other launchers
# (AppTest, `python -m`) do not; add it so `import sceps_data` always resolves.
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import sceps_data as sd  # noqa: E402

st.set_page_config(page_title="scEPS Result Explorer", layout="wide")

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

# Each plotted point costs roughly 110 bytes of JSON on the wire. Past about
# this many, the figure Streamlit ships to the browser gets large enough to
# stall or kill the tab, so thin the scatter by default and let the user opt
# back out. Colour limits and cell-type labels are still computed on all cells.
DEFAULT_MAX_POINTS = 150_000


# cache_resource rather than cache_data: cache_data hands back a fresh copy on
# every hit, which would mean copying ~90 MB several times per rerun. Nothing
# below ever mutates this frame, so sharing the one object is safe.
@st.cache_resource(show_spinner="Loading data...", max_entries=3)
def load_data(filename):
    return sd.load_dataset(filename)


@st.cache_data(max_entries=8)
def plot_frame(filename, max_points):
    """Subsample once per (dataset, cap).

    Caching the sample keeps the view stable when only the statistic or the dot
    size changes, and avoids re-sampling a million rows on every rerun.
    """
    df = load_data(filename)
    if max_points is not None and max_points < len(df):
        df = df.sample(n=max_points, random_state=42)
    return df


@st.cache_data(max_entries=32)
def color_limit(filename, stat):
    """Symmetric colour limit from the 99.5th percentile over *all* cells."""
    values = load_data(filename)[stat].to_numpy(dtype="float32", copy=False)
    values = np.abs(values[np.isfinite(values)])
    if values.size == 0:
        return 1.0
    return float(np.percentile(values, 99.5)) or 1.0


@st.cache_data(max_entries=8)
def centroid_labels(filename):
    """Cell-type label positions, computed on all cells so they do not move
    when the render cap changes."""
    df = load_data(filename)
    label_col = sd.DATASET_CONFIG[sd.get_dataset_prefix(filename)]["label_col"]
    if label_col not in df.columns:
        return []
    medians = df.groupby(label_col, observed=True)[["UMAP_1", "UMAP_2"]].median()
    return [
        (str(label), float(row["UMAP_1"]), float(row["UMAP_2"]))
        for label, row in medians.iterrows()
        if np.isfinite(row["UMAP_1"]) and np.isfinite(row["UMAP_2"])
    ]


def build_figure(df, stat, config, filename, dot_size, max_abs, labels):
    hover_cols = [c for c in config["hover_cols"] if c in df.columns]

    hover_parts = [
        f"<b>{STAT_LABELS[stat]}</b>: %{{customdata[0]:.4e}}<br>",
        "<b>SE</b>: %{customdata[1]:.4e}<br>",
        "<b>p-value</b>: %{customdata[2]:.4e}<br>",
        "<br>",
    ]
    for i, col in enumerate(hover_cols):
        hover_parts.append(f"<b>{col}</b>: %{{customdata[{i + 3}]}}<br>")

    custom_cols = [stat, f"SE_{stat}", f"P_Z_{stat}"] + hover_cols
    customdata = df[custom_cols].to_numpy()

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
        hovertemplate="".join(hover_parts) + "<extra></extra>",
    ))

    for label, x, y in labels:
        fig.add_annotation(
            x=x,
            y=y,
            text=f"<b>{label}</b>",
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
        height=700,
        margin=dict(l=40, r=40, t=80, b=40),
        # Keep the user's zoom/pan when they switch statistic or dot size.
        uirevision=filename,
    )

    return fig


def main():
    st.title("scEPS Result Explorer")

    files = sd.list_data_files()
    if not files:
        st.error(f"No data files found in {sd.DATA_DIR}")
        return

    with st.sidebar:
        st.header("Settings")

        selected_file = st.selectbox(
            "Dataset",
            files,
            format_func=lambda f: f.split(".")[0].replace("_", "-"),
        )

        selected_stat = st.radio(
            "Statistic",
            sd.STATISTICS,
            format_func=lambda s: STAT_LABELS_PLAIN[s],
        )

        config = sd.DATASET_CONFIG[sd.get_dataset_prefix(selected_file)]

        n_cells = len(load_data(selected_file))
        st.markdown(f"**Cells**: {n_cells:,}")

        dot_size = st.slider("Dot size", min_value=0.5, max_value=10.0, value=1.5, step=0.5)

        max_points = None
        if n_cells > DEFAULT_MAX_POINTS:
            if st.checkbox(
                f"Render all {n_cells:,} cells",
                value=False,
                help=(
                    "Plotting every cell sends a very large figure to the browser "
                    "and can make the tab slow or unresponsive."
                ),
            ):
                max_points = None
            else:
                max_points = st.slider(
                    "Cells to display",
                    min_value=25_000,
                    max_value=min(n_cells, 500_000),
                    value=min(DEFAULT_MAX_POINTS, n_cells),
                    step=25_000,
                )

        if not sd.has_parquet(selected_file):
            st.caption("Run `python prepare_data.py` to speed up dataset loading.")

    df = plot_frame(selected_file, max_points)
    fig = build_figure(
        df,
        selected_stat,
        config,
        selected_file,
        dot_size,
        color_limit(selected_file, selected_stat),
        centroid_labels(selected_file),
    )
    st.plotly_chart(fig, width="stretch")

    if len(df) < n_cells:
        st.caption(
            f"Showing a random {len(df):,} of {n_cells:,} cells. The colour scale and "
            "cell-type labels are computed from all cells."
        )


if __name__ == "__main__":
    main()
