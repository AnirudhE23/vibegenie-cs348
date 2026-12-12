# Stage 3 performance

## Step 4.1 measurements

These runs used the local Python environment and Neon. The 338-track demo library supplied a read-only sample. The benchmark wrote saved tracks only for disposable users and deleted those users afterwards. The legacy provider calls used the sample's track IDs and metadata. The new local replay used cached features, so it did not contact Spotify or ReccoBeats.

### Legacy path

- Fifty per-track writes took 15.371 s, or 103.908 s projected linearly to 338 writes.
- Live ReccoBeats batches returned features for 293 of 338 IDs in 12.548 s, with zero batch exceptions.
- Ten sampled batch misses matched in 396.934 s when looked up sequentially with the legacy helper. At that sample rate, 45 misses would take 1,786.203 s sequentially. The legacy importer used parallel workers, so this is a measure of lookup cost rather than a projection of the old page's elapsed time.
- The legacy catalog cleanup and expansion had no overall time budget and were excluded. The measurements cover storage and feature lookup.

### Current path

The catalog supplied usable features for 306 of the 338 sample IDs. The replay used those 306. The separate 338-row storage test filled the sample with 32 other existing catalog rows.

- First cache-only replay took 0.531 s. It found and saved 306 tracks and added zero catalog rows. Local source replay rounded to 0.000 s, cache lookup took 0.110 s, and storage took 0.421 s. Batch and fallback took 0.000 s.
- The cache-only re-import took 0.547 s. It reported 306 already saved, zero added, zero skipped and zero added to the catalog. Local source replay, batch and fallback rounded to 0.000 s, cache lookup took 0.110 s, and storage took 0.437 s.
- The separate bulk storage test saved 338 tracks in 0.430 s on a fresh disposable user and added zero catalog rows.

The live owner-account first import and re-import are pending. The local replay cannot establish the live targets of 15 s for a re-import or 30 s plus the fallback budget for a first import. Record the streamed `seconds` values during those runs to identify which stage dominates.

### Reproduce

```powershell
.\.venv\phase0\Scripts\python.exe -m scripts.measure_import
.\.venv\phase0\Scripts\python.exe -m scripts.measure_import --after
```

The legacy provider benchmark can take several minutes. `--skip-provider` measures just legacy storage. `--source-user` optionally selects another library as the read-only source.

## Phase 7 browser measurements

Playwright measured time to the rendered landing and first recommendation profile, then from Generate to a visible result. The signed-in demo library supplied the same 338 saved tracks for all four runs.

- **Cloud Run, first observed run.** Landing 0.533 s, first profile 0.389 s, quick 20-track generation 3.221 s, full 10-track generation 1.042 s.
- **Cloud Run, repeat.** Landing 0.562 s, first profile 0.391 s, quick 3.244 s, full 1.070 s. Both runs obtained 20 and 10 results respectively. The server's instance startup state was unavailable, so neither observation is labeled as a cold start.
- **Vite with a freshly started local Uvicorn process.** Landing 0.737 s, first profile including model load 11.874 s, quick 2.988 s, full 1.251 s.
- **Uvicorn serving the built assets with the same loaded model.** Landing 0.364 s, first profile 0.548 s, quick 2.306 s, full 0.847 s.

The full-mode request used one mood and asked for fewer tracks than the quick-mode request. These timings describe the two demo configurations. The live authenticated import and re-sync timings are still pending. [Phase 7 verification](stage3-phase7-verification.md)
