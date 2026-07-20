# scEPS Result Explorer

Interactive Streamlit app for visualizing single-cell scEPS statistics on UMAP plots.

## Features

- Select from SEAAD, TGen, and ROSMAP datasets
- Visualize OMEGA_GWAS, OMEGA_CONTROL, OMEGA_REST, or OMEGA_OVERALL on UMAP
- Hover to see standard errors, p-values, and cell type annotations
- Cell type labels displayed at cluster centroids
- Optional downsampling for large datasets (>200k cells)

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

# 4. Run the app
streamlit run app.py
```

The app will open at `http://localhost:8501`.

## Deploying on GitHub + Streamlit Community Cloud

### Step 1: Create a GitHub Repository

```bash
cd sceps-result-explorer

# Initialize git (if not already)
git init
git add app.py requirements.txt README.md .gitignore data/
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

**Important**: Streamlit Community Cloud has resource limits (1 GB RAM). The largest datasets (1.2M cells) may require downsampling to stay within limits. For production use with full datasets, consider deploying on a VM or container service instead.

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
