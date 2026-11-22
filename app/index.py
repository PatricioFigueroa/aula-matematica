import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

import chromadb
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from app.catalog import ROOT, load_catalog
from app.search import activity_text

REVISION = "761b726dd34fb83930e26aab4e9ac3899aa1fa78"
MODEL_DIR = ROOT / ".models"
INDEX_DIR = ROOT / ".chroma"
MODEL_FILES = ("tokenizer.json", "onnx/model_quantized.onnx")


def download_model():
    MODEL_DIR.mkdir(exist_ok=True)
    base = f"https://huggingface.co/Xenova/multilingual-e5-small/resolve/{REVISION}"
    for remote in MODEL_FILES:
        target = MODEL_DIR / Path(remote).name
        if target.is_file():
            continue
        with urlopen(f"{base}/{remote}", timeout=90) as response, NamedTemporaryFile(dir=MODEL_DIR, delete=False) as output:
            temporary_path = Path(output.name)
            try:
                while chunk := response.read(1024 * 1024):
                    output.write(chunk)
                output.close()
                temporary_path.replace(target)
            finally:
                temporary_path.unlink(missing_ok=True)


class Embeddings:
    def __init__(self):
        if any(not (MODEL_DIR / Path(name).name).is_file() for name in MODEL_FILES):
            raise FileNotFoundError("Genera el índice con python -m app.index.")
        self.tokenizer = Tokenizer.from_file(str(MODEL_DIR / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=384)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        options.enable_cpu_mem_arena = False
        self.session = ort.InferenceSession(str(MODEL_DIR / "model_quantized.onnx"), options, providers=["CPUExecutionProvider"])

    def encode(self, text: str, role: str):
        encoding = self.tokenizer.encode(f"{role}: {text}")
        inputs = {"input_ids": encoding.ids, "attention_mask": encoding.attention_mask, "token_type_ids": encoding.type_ids}
        feed = {item.name: np.asarray([inputs[item.name]], dtype=np.int64) for item in self.session.get_inputs()}
        output = self.session.run(None, feed)[0]
        vector = output[0].mean(axis=0)
        return (vector / np.linalg.norm(vector)).tolist()


class ActivityIndex:
    def __init__(self, raw: bytes, activities: dict, embeddings: Embeddings):
        self.activities = activities
        self.embeddings = embeddings
        client = chromadb.PersistentClient(path=str(INDEX_DIR))
        self.collection = client.get_or_create_collection(
            "actividades", embedding_function=None, configuration={"hnsw": {"space": "cosine", "num_threads": 1}},
        )
        digest = hashlib.sha256(raw + REVISION.encode() + b"|activity-text-v1-384").hexdigest()
        current_ids = set(self.collection.get(include=[])["ids"])
        if (self.collection.metadata or {}).get("digest") == digest and current_ids == set(activities):
            return
        for identifier, item in activities.items():
            text = f'{activity_text(item)}\n{item["alignment"]}\n{item["oa"]}'
            self.collection.upsert(ids=[identifier], documents=[text], embeddings=[embeddings.encode(text, "passage")],
                                   metadatas=[{"representation": item["representation"]}])
        if stale := current_ids - set(activities):
            self.collection.delete(ids=sorted(stale))
        self.collection.modify(metadata={"digest": digest})

    def retrieve(self, query: str, representation: str | None):
        filters = {"representation": representation} if representation else None
        matches = self.collection.query(query_embeddings=[self.embeddings.encode(query, "query")],
                                        n_results=5, where=filters, include=["distances"])
        return [self.activities[identifier] for identifier in matches["ids"][0]]


if __name__ == "__main__":
    os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
    download_model()
    index = ActivityIndex(*load_catalog(), Embeddings())
    print(f"Índice listo con {index.collection.count()} actividades.")
