# Chroma Indexing Repo

Local repository for indexing the Godot HTML docs into ChromaDB, with both storage modes:

- local persistent Chroma DB
- Docker-hosted Chroma HTTP server

## What is included

- `src/chrom_local.py`
  - writes vectors into a local persistent Chroma directory
- `src/chrom_docker.py`
  - writes vectors into the Docker-hosted Chroma server on `127.0.0.1:15000`
- `tests/test_chroma_connection.py`
  - checks Chroma HTTP heartbeat
- `tests/test_collections.py`
  - lists Chroma HTTP collections and counts
- `docs/process.md`
  - end-to-end setup and workflow
- `docs/troubleshooting.md`
  - issues found during debugging and how they were resolved

## Repository layout

```text
chroma-indexing-repo/
  README.md
  .gitignore
  docs/
  src/
  tests/
```

## Expected local environment

- Python virtual environment already available at `..\chroma`
- Godot docs extracted at `..\godot-docs-html-master`
- optional local Chroma storage folder at `..\chroma_db_docs`
- optional Docker Chroma server at `127.0.0.1:15000`

## Install

If your environment is not already prepared, install dependencies with:

```powershell
.\chroma\Scripts\python.exe -m pip install -r .\chroma-indexing-repo\requirements.txt
```

If you run the command from inside the repo folder:

```powershell
..\chroma\Scripts\python.exe -m pip install -r .\requirements.txt
```

## Main difference between the two script versions

### Local version

`src/chrom_local.py` writes to:

```python
persist_directory="../chroma_db_docs"
```

This creates and uses a local on-disk Chroma database.

### Docker version

`src/chrom_docker.py` writes to:

```python
chromadb.HttpClient(host="127.0.0.1", port=15000)
```

This writes to the Chroma server exposed by Docker.

## Why Docker looked empty before

The earlier mismatch was:

- indexing script wrote to local persistent storage
- test scripts read from Docker HTTP Chroma

So:

- local DB had data
- Docker collection was empty

That is now documented and separated clearly in this repo.

## Run commands

From the parent workspace folder that contains both `chroma/` and `chroma-indexing-repo/`:

```powershell
.\chroma\Scripts\python.exe .\chroma-indexing-repo\tests\test_chroma_connection.py
.\chroma\Scripts\python.exe .\chroma-indexing-repo\tests\test_collections.py
.\chroma\Scripts\python.exe .\chroma-indexing-repo\src\chrom_local.py
.\chroma\Scripts\python.exe .\chroma-indexing-repo\src\chrom_docker.py
```

The scripts resolve the docs/database paths from their own file location, so they do not depend on the current shell directory.

## Notes

- The scripts use the cached model `sentence-transformers/all-MiniLM-L6-v2`
- The Docker test scripts use `127.0.0.1`, not `localhost`
- `localhost` was hanging in this environment because of hostname resolution behavior
