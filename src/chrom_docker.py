from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter

import chromadb
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from lxml import html


REPO_ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = REPO_ROOT.parent
DOCS_DIR = WORKSPACE_ROOT / "godot-docs-html-master"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
SKIP_FILES = {"404.html", "genindex.html", "search.html", "py-modindex.html"}
MAX_WORKERS = 12
CHUNK_SIZE = 2000
CHUNK_OVERLAP = 100
BATCH_SIZE = 256
DEBUG_SAMPLE_SIZE = 5
CHROMA_HOST = "127.0.0.1"
CHROMA_PORT = 15000
COLLECTION_NAME = "godot"
RESET_COLLECTION = True


def log(message: str) -> None:
    print(f"[chrom-docker] {message}", flush=True)


def format_seconds(seconds: float) -> str:
    return f"{seconds:.2f}s"


class LocalSentenceTransformerEmbeddings(Embeddings):
    def __init__(self, model_name: str) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise SystemExit(
                "Missing dependency: install 'sentence-transformers' in the 'chroma' "
                "environment before running this script."
            ) from exc

        start = perf_counter()
        log(f"Loading local embedding model: {model_name}")
        self.model = SentenceTransformer(model_name, local_files_only=True)
        log(f"Embedding model ready in {format_seconds(perf_counter() - start)}")

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        log(f"Embedding batch with {len(texts)} chunks")
        start = perf_counter()
        vectors = self.model.encode(
            texts,
            batch_size=64,
            show_progress_bar=True,
            convert_to_numpy=True,
        ).tolist()
        log(f"Finished embedding batch in {format_seconds(perf_counter() - start)}")
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self.model.encode(
            text,
            show_progress_bar=False,
            convert_to_numpy=True,
        ).tolist()


def normalize_text(text: str) -> str:
    return " ".join(text.split())


def extract_main_text(file_path: Path) -> Document | None:
    raw = file_path.read_bytes()
    tree = html.fromstring(raw)
    content_nodes = tree.xpath(
        (
            "//*[@role='main']"
            " | //main"
            " | //article"
            " | //div[contains(@class, 'document')]"
            " | //div[contains(@class, 'section')]"
        )
    )

    if content_nodes:
        node = content_nodes[0]
    else:
        body_nodes = tree.xpath("//body")
        if not body_nodes:
            return None
        node = body_nodes[0]

    for removable in node.xpath(".//script | .//style | .//nav | .//aside"):
        removable.drop_tree()

    title = tree.xpath("string(//title)").strip()
    text = normalize_text(" ".join(node.itertext()))
    if not text:
        return None

    if title:
        text = f"{title}\n\n{text}"

    return Document(page_content=text, metadata={"source": str(file_path)})


def discover_html_files() -> list[Path]:
    return [
        path
        for path in DOCS_DIR.rglob("*.html")
        if "_static" not in path.parts and path.name not in SKIP_FILES
    ]


def load_documents(html_files: list[Path]) -> list[Document]:
    start = perf_counter()
    log(
        "Loading HTML documents "
        f"(files={len(html_files)}, workers={MAX_WORKERS}, skipped={len(SKIP_FILES)})"
    )
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        documents = list(executor.map(extract_main_text, html_files))

    filtered_documents = [doc for doc in documents if doc is not None]
    log(
        "Finished loading HTML documents "
        f"(documents={len(filtered_documents)}/{len(html_files)}) "
        f"in {format_seconds(perf_counter() - start)}"
    )
    return filtered_documents


def print_file_debug(html_files: list[Path]) -> None:
    log(f"Docs directory: {DOCS_DIR.resolve()}")
    log(f"Chroma server: {CHROMA_HOST}:{CHROMA_PORT}")
    log(f"Target collection: {COLLECTION_NAME}")
    log(f"HTML files discovered: {len(html_files)}")
    sample_files = [str(path.relative_to(DOCS_DIR)) for path in html_files[:DEBUG_SAMPLE_SIZE]]
    if sample_files:
        log(f"Sample files: {sample_files}")


def main() -> None:
    total_start = perf_counter()
    if not DOCS_DIR.exists():
        raise SystemExit(f"Docs directory not found: {DOCS_DIR}")

    log("Starting Docker Chroma indexing run")
    html_files = discover_html_files()
    if not html_files:
        raise SystemExit(f"No HTML files found under {DOCS_DIR}")

    print_file_debug(html_files)
    embeddings = LocalSentenceTransformerEmbeddings(model_name=MODEL_NAME)
    documents = load_documents(html_files)
    if not documents:
        raise SystemExit(f"No HTML documents found under {DOCS_DIR}")

    split_start = perf_counter()
    log(f"Splitting documents into chunks (chunk_size={CHUNK_SIZE}, overlap={CHUNK_OVERLAP})")
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )
    chunks = splitter.split_documents(documents)
    log(f"Finished splitting documents (chunks={len(chunks)}) in {format_seconds(perf_counter() - split_start)}")

    log("Connecting to Chroma HTTP server")
    client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)
    heartbeat = client.heartbeat()
    log(f"Chroma heartbeat: {heartbeat}")

    if RESET_COLLECTION:
        existing_collections = {collection.name for collection in client.list_collections()}
        if COLLECTION_NAME in existing_collections:
            log(f"Deleting existing collection: {COLLECTION_NAME}")
            client.delete_collection(COLLECTION_NAME)

    log("Opening Docker-backed Chroma vector store")
    vectorstore = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        client=client,
    )

    total_batches = (len(chunks) + BATCH_SIZE - 1) // BATCH_SIZE
    log(f"Writing vectors to Docker Chroma DB (chunks={len(chunks)}, batch_size={BATCH_SIZE}, batches={total_batches})")
    write_start = perf_counter()
    for batch_index, start in enumerate(range(0, len(chunks), BATCH_SIZE), start=1):
        end = min(start + BATCH_SIZE, len(chunks))
        batch = chunks[start:end]
        log(f"Batch {batch_index}/{total_batches}: chunk_range={start + 1}-{end}, chunk_count={len(batch)}")
        vectorstore.add_documents(batch)

    final_count = client.get_collection(COLLECTION_NAME).count()
    log(f"Finished writing vectors in {format_seconds(perf_counter() - write_start)}")
    log(f"Final collection count: {final_count}")
    log(f"Total runtime: {format_seconds(perf_counter() - total_start)}")


if __name__ == "__main__":
    main()
