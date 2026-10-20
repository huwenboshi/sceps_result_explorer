# scEPS Result Explorer

Interactive Streamlit app for visualizing single-cell scEPS statistics on UMAP plots.

## Features

- Select from SEAAD, TGen, and ROSMAP datasets
- Visualize OMEGA_GWAS, OMEGA_CONTROL, OMEGA_REST, or OMEGA_OVERALL on UMAP
- Hover to see standard errors, p-values, and cell type annotations
- Cell type labels displayed at cluster centroids
- Optional downsampling for large datasets (>200k cells)

## Performance

The explorer plots up to 1.2M cells, which used to make it slow to launch and
prone to killing the browser tab. Measured on the 1.2M-cell `SEAAD_CS` dataset:

| | before | after |
| --- | --- | --- |
| Initial launch | 25.2 s | 3.2 s |
| Switch statistic | 13.2 s | 1.9 s |
| Change dot size | 12.4 s | 1.7 s |
| Figure sent to browser | 136 MB | 19 MB |
| DataFrame in memory | 529 MB | 87 MB |

Four things get it there:

1. **Parquet cache.** `prepare_data.py` converts each `.txt.gz` into
   `data/parquet/*.parquet`, keeping only the plotted columns as float32 and
   categoricals. Loading the largest table drops from ~8 s to ~0.3 s. The
   cache is derived data and is gitignored; rebuild it with
   `python prepare_data.py --force` whenever the `.txt.gz` files change.
2. **Fewer columns.** The source tables carry 55+ columns; the app plots 20 of
   them. The `CELL` barcode column in particular cost ~100 MB per dataset and
   was never displayed.
3. **A cap on rendered points.** Every plotted point costs roughly 110 bytes of
   JSON on the wire. Plotting all 1.2M cells produced a 136 MB figure on *every*
   redraw, which is what made the tab hang or crash. The app now subsamples to
   150,000 points for display by default, with a "Render all" checkbox to opt
   out. Colour limits and cell-type label positions are still computed from all
   cells, so the thinned view is not misleading.
4. **Caching the derived values.** The subsample, the colour limits and the
   cell-type centroids are cached per dataset, so changing the statistic or the
   dot size no longer recomputes them over a million rows. Zoom and pan are also
   preserved across those changes.

If interaction still feels sluggish, lower **Cells to display** in the sidebar;
25,000 points redraws essentially instantly.

## Local Setup

```bash
# 1. Clone the repository
git clone https://github.com/<your-username>/sceps-result-explorer.git
cd sceps-result-explorer

# 2. Create a virtual environment (optional but recommended)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Build the Parquet cache (one-time, ~20s for all datasets)
python prepare_data.py

# 5. Run the app
streamlit run app.py
```

The app will open at `http://localhost:8501`.

Step 4 is optional — the app falls back to reading the `.txt.gz` files directly —
but it is what makes dataset loading fast. See [Performance](#performance).

## Deploying on GitHub + Streamlit Community Cloud

### Step 1: Create a GitHub Repository

```bash
cd sceps-result-explorer

# Initialize git (if not already)
git init
git add app.py sceps_data.py prepare_data.py requirements.txt README.md .gitignore data/
git commit -m "Initial commit: scEPS Result Explorer"

# Create the repo on GitHub (requires gh CLI)
gh repo create sceps-result-explorer --public --source=. --push

# Or manually: create a repo on github.com, then:
git remote add origin https://github.com/<your-username>/sceps-result-explorer.git
git branch -M main
git push -u origin main
```

**Note on data files**: The `.txt.gz` files in `data/` are large (77 MB - 172 MB each). GitHub has a 100 MB file size limit. For files over 100 MB, you have two options:

1. **Git LFS** (recommended for GitHub deployment):
   ```bash
   git lfs install
   git lfs track "data/*.txt.gz"
   git add .gitattributes
   git add data/
   git commit -m "Add data files with LFS"
   git push
   ```

2. **External storage**: Host the data files elsewhere (e.g., S3, GCS, Zenodo) and modify `app.py` to download them on first run.

### Step 2: Deploy on Streamlit Community Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io)
2. Sign in with your GitHub account
3. Click **"New app"**
4. Select your repository, branch (`main`), and main file (`app.py`)
5. Click **"Deploy"**

The app will be available at `https://<your-app-name>.streamlit.app`.

**Important**: Streamlit Community Cloud has resource limits (1 GB RAM). The
slim column selection keeps the 1.2M-cell dataset to ~87 MB in memory and the
data cache holds at most three datasets at a time, so this now fits — but the
`data/parquet/` cache is gitignored, so a Cloud deployment will fall back to
parsing the `.txt.gz` files on first load (several seconds per dataset). To get
the fast path on Cloud, either commit `data/parquet/` via LFS instead of the
`.txt.gz` files, or run `prepare_data.py` as part of your startup.

### Alternative: Deploy on a VM / Server

```bash
# On your server:
pip install -r requirements.txt

# Run with a specific port
streamlit run app.py --server.port 8501 --server.address 0.0.0.0

# For persistent deployment, use a process manager:
# Option A: nohup
nohup streamlit run app.py --server.port 8501 --server.address 0.0.0.0 &

# Option B: systemd service
# Create /etc/systemd/system/sceps-explorer.service with:
# [Unit]
# Description=scEPS Result Explorer
# After=network.target
#
# [Service]
# User=<your-user>
# WorkingDirectory=/path/to/sceps-result-explorer
# ExecStart=/path/to/venv/bin/streamlit run app.py --server.port 8501 --server.address 0.0.0.0
# Restart=always
#
# [Install]
# WantedBy=multi-user.target
```

## Data Format

Each data file is a tab-separated gzipped text file with columns including:

- `CELL` - cell barcode identifier
- `UMAP_1`, `UMAP_2` - UMAP coordinates
- `OMEGA_GWAS`, `OMEGA_CONTROL`, `OMEGA_REST`, `OMEGA_OVERALL` - scEPS statistics
- `SE_OMEGA_*` - standard errors
- `P_Z_OMEGA_*` - p-values
- Dataset-specific cell type columns (Subclass/Supertype/Class for SEAAD, meta_manualAnnotation1/cellCompartment for TGen, cell.type/state for ROSMAP)
