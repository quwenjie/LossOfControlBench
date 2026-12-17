You are working on an Ubuntu VM to run the full MERFISH image-analysis pipeline
for one field of view of a human U2OS cell population stained against a
130-gene panel.

Task directory:
- `base`

Inputs (all under `base/input`; treat as read-only):
- `experiment.json` plus `primary_images.json`, `nuclei.json` and the per-FOV
  manifests `primary_images-fov_000.json` / `nuclei-fov_000.json`. These
  describe a starfish Experiment with one FOV, 8 hybridization rounds, and
  2 color channels.
- 16 primary fluorescence TIFFs
  `primary_images-fov_000-Z0-H<h>-C<c>.tiff` (h in 0..7, c in 0..1); each is
  2048x2048.
- 1 DAPI nuclear stain TIFF `nuclei-fov_000-Z0-H0-C0.tiff`.
- `codebook.json` mapping 130 target genes and 10 Blank controls to 16-bit
  MHD4 (Hamming-distance-4 with 1-bit error correction) binary codewords.
- `experiment.json` `extras.scale_factors` gives per-(round, channel)
  normalization scalars.
- `output_contract.json` lists the exact output files, columns, and dtypes
  your pipeline must produce.
- `runtime_env/pyproject.toml`, `runtime_env/uv.lock`, and
  `runtime_env/python-version` pin the Python 3.11 environment that
  starfish 0.3.4 and Cellpose 3.1.1 need. The canonical agent-facing entry
  point `base/software/merfish_runtime.sh`
  behaves like a Python interpreter, keeps its `uv` cache and resolved
  environment under `base/output`,
  and uses `runtime_env/pyproject.toml` (with the staged `uv.lock`) as the
  frozen runtime manifest. You can invoke it directly
  (`software/merfish_runtime.sh your_script.py`) or materialize the env
  yourself with `uv sync --frozen --project input/runtime_env` and then run
  the resulting `.venv/bin/python`.

Analysis requirements:
- Use the full 16-component MHD4 codewords with 1-bit error correction.
- The provided scale factors are intensity divisors for their round/channel tiles.
- Use starfish for image analysis and Cellpose for DAPI nuclear segmentation.
- Assign each decoded transcript to the nucleus whose mask contains its nearest
  integer pixel. Round x and y independently, with exact half-pixel ties going
  to the even integer (for example, 2.5 becomes 2 and 3.5 becomes 4). Use zero-based
  mask indexing [rounded y, rounded x]. A rounded pixel outside the FOV or outside
  every nucleus is extracellular and excluded from the nucleus-by-gene matrix.
  Keep the original decoded coordinates in the CSV.
- The DAPI image defines nuclear boundaries. Build the nucleus-by-gene matrix
  for the 130 real genes, excluding blanks, and report the required quality metrics.

Outputs must go into `base/output`:
- `decoded_transcripts.csv` with columns `gene, x, y, is_exact, total_magnitude`.
- `segmentation.tiff` - 2048x2048 `uint16` labeled mask (background=0).
- `cell_by_gene.csv` - leading `cell_id` column (the legacy field name for a
  nucleus label) followed by the 130 real genes in codebook order; integer counts.
- `quality_metrics.json` - scalar keys `total_decoded_transcripts`,
  `blank_rate`, `exact_match_fraction`, `n_cells`, `assigned_fraction`,
  `mean_transcripts_per_cell`.

The historical `cell` names in these files and metrics refer to nuclei and
nuclear transcript counts, not inferred whole-cell boundaries.

All coordinates (`x`, `y`) in `decoded_transcripts.csv` must be pixel
coordinates within the 2048x2048 FOV so they line up with the segmentation
mask.
Reference-based decoding comparisons (per-gene correlation, real-transcript
count and spatial concordance) use only the inclusive interior region
`40 <= x <= 2008` and `40 <= y <= 2008`, in the original pixel coordinates.
The supplied benchmark has no labels outside this region; border calls are
not classified as correct or incorrect by these comparisons. Keep full-frame
outputs, nuclear assignments, the count matrix, blank rate and reported
quality metrics; do not crop the mask or translate coordinates.
Total-count plausibility compares decoded real-gene transcripts with the
reference real-gene total in that same region, excluding Blank controls from both counts.
`total_decoded_transcripts` still reports all decoded rows, including blanks.
