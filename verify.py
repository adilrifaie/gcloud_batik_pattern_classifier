"""Smoke-test a running server, using only Python's standard library."""
import json
import math
import statistics
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080").rstrip("/")


def upload(data):
    boundary = uuid4().hex
    body = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="sample.jpg"\r\n'
        'Content-Type: image/jpeg\r\n\r\n'
    ).encode() + data + f"\r\n--{boundary}--\r\n".encode()
    request = Request(f"{BASE}/predict", data=body, headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}"
    })
    with urlopen(request, timeout=60) as response:
        return json.load(response)


def main():
    with urlopen(f"{BASE}/health", timeout=60) as response:
        health = json.load(response)
    assert health["status"] == "ok" and health["classes"]
    print(health)
    timings = []
    for path in sorted(Path(__file__).with_name("test_images").glob("*.jpg")):
        image = path.read_bytes()
        start = time.perf_counter()
        result = upload(image)
        duration = (time.perf_counter() - start) * 1000
        scores = result["all_probabilities"]
        assert list(scores) == health["classes"]
        assert all(0 <= value <= 100 for value in scores.values())
        assert math.isclose(sum(scores.values()), 100, abs_tol=0.01)
        assert scores[result["predicted_class"]] == max(scores.values()) == result["confidence"]
        assert result["cultural_info"].strip()
        latency = result["inference_time_ms"]
        assert 0 <= latency <= duration
        timings.append((latency, duration))
        print(f"{path.name} {result['predicted_class']} {result['confidence']:.2f}% "
              f"ORT {latency:.3f} ms / HTTP {duration:.2f} ms")
    assert timings, "No JPG files found"
    for data, status in [(b"invalid", 415), (bytes(8 * 1024 * 1024 + 1), 413)]:
        try:
            upload(data)
        except HTTPError as exc:
            assert exc.code == status, exc
        else:
            raise AssertionError(f"Expected HTTP {status}")
    print(f"{len(timings)} predictions and both invalid upload checks passed.")
    for label, column in zip(("ORT", "HTTP"), zip(*timings)):
        print(f"{label} median {statistics.median(column):.3f} ms")


if __name__ == "__main__":
    main()
