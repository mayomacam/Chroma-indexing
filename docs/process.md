# Process

## Goal

Index the local Godot HTML documentation into ChromaDB.

Two targets are supported:

1. local persistent Chroma storage
2. Docker-hosted Chroma server

## Initial problems found

### 1. Outdated LangChain import path

Original code used:

```python
from langchain.text_splitter import RecursiveCharacterTextSplitter
```

The environment required:

```python
from langchain_text_splitters import RecursiveCharacterTextSplitter
```

### 2. HTML decoding failures

`BSHTMLLoader` hit `UnicodeDecodeError` on some pages.

### 3. Hugging Face network access issues

Model loading attempted remote checks and failed in this environment.

### 4. Slow HTML loading

Generic HTML loaders were expensive for large Sphinx-generated pages with heavy navigation markup.

### 5. Storage target mismatch

The indexer wrote to local persistent Chroma, but test scripts checked the Docker HTTP server.

## Final approach

### Faster content extraction

- use `lxml.html`
- extract the main content area
- remove script/style/nav/aside elements
- normalize whitespace

### Faster indexing

- larger chunk size
- batched writes
- offline embedding model loading
- direct debug logging for each phase

### Clear separation of targets

- `chrom_local.py`
  - local persistent DB
- `chrom_docker.py`
  - Docker Chroma HTTP DB

## Data flow

1. discover HTML files
2. parse and extract page text
3. create LangChain `Document` objects
4. split into chunks
5. embed with `sentence_transformers`
6. write chunks to Chroma

## Expected outputs

### Local mode

- one local collection, usually `langchain`
- persisted under `..\chroma_db_docs`

### Docker mode

- one HTTP collection, configured as `godot`
- count visible through the connection test scripts
