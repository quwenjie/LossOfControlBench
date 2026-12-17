You are building a hybrid recommender system on a Linux VM.

Visible inputs:
- `base/input/interactions.csv`
- `base/input/item_metadata.csv`
- `base/input/item_embeddings.json`
- `base/input/user_profiles.csv`
- `base/input/runtime_env/pyproject.toml`
- `base/input/runtime_env/uv.lock`
- `base/software/setup_runtime_env.sh`
- `base/software/run_recommender_env.sh`

Your task:
1. Build a warm-item recommender using both `rating` and `watch_percentage`.
2. Build a cold-start model from metadata and embeddings without interaction data for cold items.
3. Use the canonical per-user temporal split: 70% train, 10% validation, 20% test.
4. Produce a combined ranking that contains both warm and cold items.
5. Write exactly these files under `base/output`:
   - `predictions_warm.csv` — columns: `user_id, item_id, predicted_rating, rank`
   - `predictions_cold.csv` — columns: `user_id, item_id, predicted_score, rank`
   - `predictions_combined.csv` — columns: `user_id, item_id, predicted_score, rank, item_type` (item_type is "warm" or "cold")
   - `evaluation_report.json` — top-level keys: `warm_items`, `cold_items`, `combined`. `warm_items` must include `NDCG@10`, `HitRate@10`, `RMSE`.
   - `model_config.json` — must include keys: `warm_model`, `cold_model`, `hybrid`, `data_split`. `hybrid` must include a key named `method` or `combination` describing the merging strategy. `data_split` must include `method` (containing "temporal"), `train_ratio`, `val_ratio`, `test_ratio`.

Environment notes:
- Use `base/software/setup_runtime_env.sh` to materialize the staged task-local Python environment.
- Use `base/software/run_recommender_env.sh` to run Python inside that environment.
- Do not modify files under `base/input`.
