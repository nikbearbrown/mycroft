# Studio

Embedding projections, confusion heatmaps, experiment tracking, what-if simulation, annotations, and the data-quality board. Dashboard navigation lives in [`dashboard/shell.py`](../dashboard/shell.py).

```bash
python -m ecis.main --studio
```

t-SNE / UMAP use numpy stand-ins unless sklearn / umap-learn are installed. No live 25-ticker re-run.

Guide: [`docs/studio.md`](../../../docs/studio.md).
