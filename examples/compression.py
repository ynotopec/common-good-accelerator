"""Run from the repository root: python -m examples.compression"""

import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from accelerator.anchor import external_file_anchor
from accelerator.main import load_state, step


def measure(source, artifact):
    if gzip.decompress(artifact) != source:
        raise ValueError("Lossless round trip failed")
    return max(0.0, 1 - len(artifact) / len(source))


def main():
    source = b"\n".join(Path(name).read_bytes() for name in ("README.md", "project.md"))
    with TemporaryDirectory() as tmp:
        state, log, oracle = (Path(tmp) / name for name in ("state", "log", "oracle"))
        initial_level = 1 + round(8 * load_state(state)["value"])
        control = gzip.compress(source, compresslevel=initial_level, mtime=0)
        measure(source, control)
        print(f"source={len(source)} bytes, fixed level {initial_level}={len(control)} bytes")
        anchor = external_file_anchor(oracle)
        for iteration in range(11):
            value = load_state(state)["value"]
            level = 1 + round(8 * value)
            artifact = gzip.compress(source, compresslevel=level, mtime=0)
            score = measure(source, artifact)
            print(f"{iteration}: level={level} bytes={len(artifact)} score={score:.6f}")
            if iteration < 10:
                pending = oracle.with_suffix(".tmp")
                pending.write_text(json.dumps({"iteration": iteration, "score": score}))
                pending.replace(oracle)
                step(state, log, anchor)


if __name__ == "__main__":
    main()
