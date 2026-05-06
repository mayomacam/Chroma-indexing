# Troubleshooting

## `HttpClient(host="localhost")` hangs

Use:

```python
chromadb.HttpClient(host="127.0.0.1", port=15000)
```

In this environment:

- `localhost` stalled
- `127.0.0.1` connected immediately

## Docker Chroma is reachable but empty

This usually means the indexer wrote to local persistent storage instead of the Docker server.

Check both:

```powershell
.\chroma\Scripts\python.exe .\chroma-indexing-repo\tests\test_chroma_connection.py
.\chroma\Scripts\python.exe .\chroma-indexing-repo\tests\test_collections.py
```

If Docker shows `godot: 0`, but local persistent storage has data, you ran the local variant.

## `UnicodeDecodeError` while reading HTML

The fast parser variants avoid this by reading bytes directly and parsing with `lxml.html`.

## Hugging Face request warnings or failures

The scripts use:

```python
SentenceTransformer(model_name, local_files_only=True)
```

This avoids network dependence if the model is already cached.

## Duplicate data in Docker collection

`src/chrom_docker.py` deletes and recreates the collection by default:

```python
RESET_COLLECTION = True
```

If you disable that, reruns may append duplicates.

## Run takes a long time

Large HTML documentation sets still take time to embed. Use the debug logs to see whether time is spent in:

- document parsing
- chunking
- embedding
- Chroma writes
