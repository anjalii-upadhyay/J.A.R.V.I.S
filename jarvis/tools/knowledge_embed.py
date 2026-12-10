# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L55-57 def dtype
# L60-65 def output_dim
# L68-69 def model_dir
# L72-74 def files_needed
# L77-78 def is_installed
# L81-88 def download: Fetch the text model and its tokenizer (a few hundred MB). Only `tools/…
# L91-93 def document_text
# L96-184 class GemmaEmbedder: Lazy: the model loads on first use (a few seconds). Few threads on purp…
#   L100-114 __init__
#   L116-134 _load
#   L136-166 _run
#   L168-177 _embed
#   L179-181 embed_documents
#   L183-184 embed_query
# L190-195 def shared_embedder: One embedder for the whole process, so the model is loaded once. A chan…
# ==== END FILE MAP ====
"""EmbeddingGemma 2 on this laptop (Roadmap 3.19, D155): text to vectors with onnxruntime, no torch.

The model is Google's open multimodal embedder (Apache 2.0). Only its text part is used here (about 270M parameters;
the vision and audio parts are never downloaded). Files come from the `onnx-community/embeddinggemma-2-ONNX` repo
into `~/.jarvis/models/embeddinggemma-2`; `tools/setup_knowledge.py` downloads them once. Nothing is downloaded by
itself.

Things the model card asks for, all done here:
- queries and documents carry a short task prefix ("task: search result | query: ...", "title: ... | text: ...");
- the vector may be cut to 512, 256 or 128 numbers and must be re-normalised afterwards (the cut is optional,
  JARVIS_EMBED_DIM; the default keeps all 768).

The ONNX graph's input and output names have not been checked on this laptop yet (D155), so `_run` feeds whichever of
input_ids / attention_mask / position_ids the graph declares and takes "sentence_embedding", else the first output
(mean-pooled if it is per-token). An input it does not know is an error that names it.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path

import numpy as np

from jarvis.core.store import home

REPO = "onnx-community/embeddinggemma-2-ONNX"
MODEL_NAME = "embeddinggemma-2"
# Precision -> the base name of the text model's file in the repo's onnx/ folder. q8 is 314 MB and almost identical to
# full precision (cosine 0.9997); q4 is 175 MB and a little less exact (0.988).
DTYPES = {"fp32": "model", "fp16": "model_fp16", "q8": "model_quantized", "q4": "model_q4", "q4f16": "model_q4f16"}
DEFAULT_DTYPE = "q8"
SIZES = (128, 256, 512, 768)
QUERY_PREFIX = "task: search result | query: "


def dtype() -> str:
    value = os.getenv("JARVIS_EMBED_DTYPE", DEFAULT_DTYPE).strip().lower()
    return value if value in DTYPES else DEFAULT_DTYPE


def output_dim() -> int:
    try:
        value = int(os.getenv("JARVIS_EMBED_DIM", "768"))
    except ValueError:
        return 768
    return value if value in SIZES else 768


def model_dir() -> Path:
    return home() / "models" / MODEL_NAME


def files_needed(kind: str | None = None) -> list[str]:
    base = DTYPES[kind or dtype()]
    return [f"onnx/{base}.onnx", f"onnx/{base}.onnx_data", "tokenizer.json"]


def is_installed(kind: str | None = None) -> bool:
    return all((model_dir() / name).is_file() for name in files_needed(kind))


def download(kind: str | None = None, log=print) -> Path:
    """Fetch the text model and its tokenizer (a few hundred MB). Only `tools/setup_knowledge.py` calls this."""
    from huggingface_hub import hf_hub_download

    for name in files_needed(kind):
        log(f"Downloading {name} ...")
        hf_hub_download(REPO, name, local_dir=str(model_dir()))
    return model_dir()


def document_text(title: str, text: str) -> str:
    title = " ".join(str(title or "").split())[:80] or "none"
    return f"title: {title} | text: {text}"


class GemmaEmbedder:
    """Lazy: the model loads on first use (a few seconds). Few threads on purpose: indexing runs next to the voice
    loop, and this laptop has lost power under heavy sustained load (D132)."""

    def __init__(self, kind: str | None = None, dim: int | None = None, max_tokens: int = 512, threads: int | None = None,
                 batch: int = 8) -> None:
        self.kind = kind or dtype()
        self.dim = dim or output_dim()
        self.model_id = f"{MODEL_NAME}-{self.kind}-{self.dim}"
        self.max_tokens = max_tokens
        self.batch = max(1, batch)
        try:
            self.threads = int(os.getenv("JARVIS_EMBED_THREADS", "")) if threads is None else threads
        except ValueError:
            self.threads = 2
        self.threads = max(1, min(self.threads or 2, os.cpu_count() or 2))
        self._lock = threading.Lock()
        self._session = None
        self._tokenizer = None

    def _load(self) -> None:
        with self._lock:
            if self._session is not None:
                return
            path = model_dir() / "onnx" / f"{DTYPES[self.kind]}.onnx"
            if not is_installed(self.kind):
                raise RuntimeError("EmbeddingGemma 2 is not downloaded yet. Run: .venv\\Scripts\\python.exe tools\\setup_knowledge.py")
            import onnxruntime as ort
            from tokenizers import Tokenizer

            options = ort.SessionOptions()
            options.intra_op_num_threads = self.threads
            options.inter_op_num_threads = 1
            tokenizer = Tokenizer.from_file(str(model_dir() / "tokenizer.json"))
            pad_id = tokenizer.token_to_id("<pad>")
            tokenizer.enable_truncation(max_length=self.max_tokens)
            tokenizer.enable_padding(pad_id=0 if pad_id is None else pad_id, pad_token="<pad>")
            self._tokenizer = tokenizer
            self._session = ort.InferenceSession(str(path), sess_options=options, providers=["CPUExecutionProvider"])

    def _run(self, texts: list[str]) -> np.ndarray:
        encodings = self._tokenizer.encode_batch(texts)
        ids = np.array([e.ids for e in encodings], dtype=np.int64)
        mask = np.array([e.attention_mask for e in encodings], dtype=np.int64)
        declared = {item.name: item for item in self._session.get_inputs()}
        wanted = set(declared)
        feeds: dict[str, np.ndarray] = {}
        # The ONNX build is multimodal: it also takes image, video and audio features. For text only these are
        # empty ([0, 512]), which I confirmed on the real graph on 2026-12-10.
        for name, item in declared.items():
            shape = list(getattr(item, "shape", None) or [])
            if name.endswith("_features") and len(shape) == 2 and isinstance(shape[1], int):
                feeds[name] = np.zeros((0, shape[1]), dtype=np.float32)
        if "input_ids" in wanted:
            feeds["input_ids"] = ids
        if "attention_mask" in wanted:
            feeds["attention_mask"] = mask
        if "position_ids" in wanted:
            feeds["position_ids"] = np.maximum(np.cumsum(mask, axis=1) - 1, 0).astype(np.int64)
        unknown = wanted - set(feeds)
        if unknown:
            raise RuntimeError(f"EmbeddingGemma 2's model asks for inputs I do not know: {sorted(unknown)}.")
        outputs = self._session.run(None, feeds)
        names = [item.name for item in self._session.get_outputs()]
        picked = np.asarray(outputs[names.index("sentence_embedding")] if "sentence_embedding" in names else outputs[0])
        if picked.ndim == 3:  # per-token states: mean over the real tokens
            weights = mask[:, :, None].astype(np.float32)
            picked = (picked * weights).sum(axis=1) / np.maximum(weights.sum(axis=1), 1.0)
        vectors = picked[:, : self.dim].astype(np.float32)
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        return vectors / np.maximum(norms, 1e-9)

    def _embed(self, prepared: list[str]) -> np.ndarray:
        if not prepared:
            return np.zeros((0, self.dim), dtype=np.float32)
        self._load()
        result = np.zeros((len(prepared), self.dim), dtype=np.float32)
        order = sorted(range(len(prepared)), key=lambda i: len(prepared[i]))  # similar lengths pad less
        for start in range(0, len(order), self.batch):
            chunk = order[start:start + self.batch]
            result[chunk] = self._run([prepared[i] for i in chunk])
        return result

    def embed_documents(self, texts: list[str], titles: list[str] | None = None) -> np.ndarray:
        titles = titles or [""] * len(texts)
        return self._embed([document_text(title, text) for title, text in zip(titles, texts)])

    def embed_query(self, text: str) -> np.ndarray:
        return self._embed([QUERY_PREFIX + " ".join(str(text).split())])[0]


_shared: GemmaEmbedder | None = None


def shared_embedder() -> GemmaEmbedder:
    """One embedder for the whole process, so the model is loaded once. A changed setting makes a new one."""
    global _shared
    if _shared is None or (_shared.kind, _shared.dim) != (dtype(), output_dim()):
        _shared = GemmaEmbedder()
    return _shared
