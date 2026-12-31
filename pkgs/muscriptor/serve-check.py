"""Start `muscriptor serve` on a local tiny model and fetch its web UI.

The published weights are gated on Hugging Face and the Nix sandbox has no
network, so the check writes a randomly initialised model of the same
architecture into a directory and serves that. The serve command, the model
loader and the mount of the web UI are the ones a user runs.
"""

import dataclasses
import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import torch
from muscriptor.transcription_model import _CONFIG_FILENAME, _build_model, _ModelConfig
from safetensors.torch import save_file

# Same vocabulary size as the published variants; everything else is small.
CONFIG = _ModelConfig(dim=64, num_heads=4, num_layers=2, card=1395)
TIMEOUT_S = 180


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def write_model(directory: Path) -> Path:
    torch.manual_seed(0)
    model = _build_model(torch.device("cpu"), CONFIG)
    weights = directory / "tiny.safetensors"
    save_file({name: tensor.clone() for name, tensor in model.state_dict().items()}, weights)
    (directory / _CONFIG_FILENAME).write_text(json.dumps(dataclasses.asdict(CONFIG)))
    return weights


def fetch_when_up(url: str, server: subprocess.Popen) -> str:
    deadline = time.monotonic() + TIMEOUT_S
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise SystemExit(f"muscriptor serve exited early with {server.returncode}")
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                return response.read().decode("utf-8", "replace")
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            time.sleep(1)
    raise SystemExit(f"no answer from {url} within {TIMEOUT_S}s")


def main(argv: list[str]) -> int:
    muscriptor_bin, workdir = argv[1], Path(argv[2])
    workdir.mkdir(parents=True, exist_ok=True)
    weights = write_model(workdir)
    port = free_port()
    with (workdir / "serve.log").open("w") as log:
        server = subprocess.Popen(
            [
                muscriptor_bin,
                "serve",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--model",
                str(weights),
                "--device",
                "cpu",
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            page = fetch_when_up(f"http://127.0.0.1:{port}/", server)
        finally:
            server.terminate()
            try:
                server.wait(timeout=30)
            except subprocess.TimeoutExpired:
                server.kill()
    if "<html" not in page.lower():
        raise SystemExit("the answer on / is not the web UI")
    print(f"muscriptor serve answered on 127.0.0.1:{port} with {len(page)} characters of HTML")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
