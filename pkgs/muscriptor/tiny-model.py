"""Write a randomly initialised muscriptor model of the published architecture into a directory.

The published weights are gated on Hugging Face and the build sandbox has no network, so the checks serve this
model instead. The weights and the config file are the two files `muscriptor serve --model` reads.
"""

import dataclasses
import json
import sys
from pathlib import Path

import torch
from muscriptor.transcription_model import _CONFIG_FILENAME, _build_model, _ModelConfig
from safetensors.torch import save_file

# Same vocabulary size as the published variants; everything else is small.
CONFIG = _ModelConfig(dim=64, num_heads=4, num_layers=2, card=1395)


def write_model(directory: Path) -> Path:
    torch.manual_seed(0)
    model = _build_model(torch.device("cpu"), CONFIG)
    weights = directory / "tiny.safetensors"
    save_file({name: tensor.clone() for name, tensor in model.state_dict().items()}, weights)
    (directory / _CONFIG_FILENAME).write_text(json.dumps(dataclasses.asdict(CONFIG)))
    return weights


if __name__ == "__main__":
    write_model(Path(sys.argv[1]))
