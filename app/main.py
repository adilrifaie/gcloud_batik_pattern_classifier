"""Single-process CPU inference service for the supplied batik classifier."""

import json
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import BinaryIO, NamedTuple

import numpy as np
import onnxruntime as ort
from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "model" / "model.onnx"
STATIC = ROOT / "static"
MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 16_000_000
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


class Classifier(NamedTuple):
    session: ort.InferenceSession
    input_name: str
    classes: list[str]
    notes: dict[str, str]


class Prediction(BaseModel):
    predicted_class: str
    confidence: float
    all_probabilities: dict[str, float]
    inference_time_ms: float
    cultural_info: str


def load_classifier(path: Path) -> Classifier:
    labels = json.loads(path.with_name("labels.json").read_text(encoding="utf-8-sig"))
    notes = json.loads(path.with_name("cultural_info.json").read_text(encoding="utf-8-sig"))
    classes = [labels[str(i)] for i in range(len(labels))]
    if not classes or len(set(classes)) != len(classes):
        raise ValueError("Expected unique labels indexed from zero.")
    for label in classes:
        if not isinstance(notes.get(label), str) or not notes[label].strip():
            raise ValueError(f"Missing cultural note for {label!r} in cultural_info.json")

    # This PyTorch export may store weights separately. Check before native ORT
    # initialization, which can abort the process on a missing external file.
    data = path.with_name("model.onnx.data")
    if not data.is_file() and b"model.onnx.data" in path.read_bytes():
        raise FileNotFoundError(f"Missing {data}. Copy the original weights next to {path.name}.")

    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    session = ort.InferenceSession(str(path), sess_options=options, providers=["CPUExecutionProvider"])
    (image,) = session.get_inputs()
    (output,) = session.get_outputs()
    if (
        image.type != "tensor(float)"
        or image.shape[1:] != [3, 224, 224]
        or output.shape[1:] != [len(classes)]
    ):
        raise ValueError("Expected NCHW float32 images and one logit per label.")
    return Classifier(session, image.name, classes, notes)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.classifier = load_classifier(MODEL)
    try:
        yield
    finally:
        del app.state.classifier


app = FastAPI(title="Malaysian Batik Motif Classifier", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def limit_upload(request: Request, call_next):
    # Reject oversized requests before multipart parsing. Allow space for headers.
    if request.method == "POST" and request.url.path == "/predict":
        size = request.headers.get("content-length")
        if size is not None and int(size) > MAX_BYTES + 65536:
            return JSONResponse({"detail": "Upload exceeds 8 MiB."}, status_code=413)
    return await call_next(request)


@app.get("/", include_in_schema=False)
async def home():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
async def health(request: Request):
    return {"status": "ok", "classes": request.app.state.classifier.classes}


def preprocess(stream: BinaryIO) -> np.ndarray:
    try:
        with Image.open(stream, formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > MAX_PIXELS:
                raise HTTPException(413, "Choose an image with up to 16 million pixels.")
            if getattr(image, "is_animated", False):
                raise HTTPException(415, "Choose a still image.")
            image = ImageOps.exif_transpose(image).convert("RGB")
            pixels = np.asarray(image.resize((224, 224), Image.Resampling.BILINEAR), dtype=np.float32)
    except Image.DecompressionBombError as exc:
        raise HTTPException(413, "Image dimensions are too large.") from exc
    except (OSError, ValueError, SyntaxError) as exc:
        raise HTTPException(415, "Upload a valid JPEG, PNG or WebP image.") from exc
    normalized = (pixels / 255.0 - MEAN) / STD
    return np.ascontiguousarray(normalized.transpose(2, 0, 1)[None])


# FastAPI runs synchronous endpoints in a worker thread, keeping /health responsive.
@app.post("/predict")
def predict(request: Request, file: UploadFile) -> Prediction:
    if file.size is not None and file.size > MAX_BYTES:
        raise HTTPException(413, "Choose a file of 8 MiB or less.")
    batch = preprocess(file.file)
    session, input_name, classes, notes = request.app.state.classifier
    feeds = {input_name: batch}
    start = time.perf_counter()
    outputs = session.run(None, feeds)
    elapsed = (time.perf_counter() - start) * 1000

    logits = outputs[0][0].astype(np.float64)
    if not np.isfinite(logits).all():
        raise HTTPException(500, "The model returned invalid scores.")
    weights = np.exp(logits - logits.max())
    percentages = 100 * weights / weights.sum()
    scores = {name: round(float(score), 4) for name, score in zip(classes, percentages)}
    winner = classes[int(logits.argmax())]
    return Prediction(
        predicted_class=winner,
        confidence=scores[winner],
        all_probabilities=scores,
        inference_time_ms=round(elapsed, 3),
        cultural_info=notes[winner],
    )
