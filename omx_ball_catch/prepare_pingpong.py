#!/usr/bin/env python3
"""Restore the published OMX ping-pong ACT model for Physical AI Tools."""

from concurrent.futures import ThreadPoolExecutor
import itertools
import json
from pathlib import Path
import shutil
import string
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile


SOURCE = (
    'https://raw.githubusercontent.com/junstudy111/omx-ai-act-model/'
    '00cb8cea7b3fce3ab64518ee26942c7c14a231cd/pingpong/'
)
TARGET = Path.home() / 'physical_ai_tools/lerobot/outputs/train/act_pick_pingpong'
MODEL_FILES = ('config.json', 'model.safetensors', 'train_config.json')


def validate_model(folder):
    config = json.loads((folder / 'config.json').read_text())
    assert config['type'] == 'act', 'Expected an ACT checkpoint.'
    for name in MODEL_FILES:
        if (folder / name).stat().st_size == 0:
            raise ValueError(f'Model file is empty: {name}')
    for key, feature in config['input_features'].items():
        print(f"{key}: {feature['shape']}")


def main():
    if TARGET.exists():
        validate_model(TARGET / 'pretrained_model')
        print(TARGET / 'pretrained_model')
        return
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    parts = [
        'act_pick_pingpong.zip.part_' + ''.join(pair)
        for pair in itertools.islice(itertools.product(string.ascii_lowercase, repeat=2), 27)
    ]
    with tempfile.TemporaryDirectory(prefix='.pingpong-', dir=TARGET.parent) as directory:
        staging = Path(directory)

        def download(name):
            with urlopen(SOURCE + name, timeout=45) as response, (staging / name).open('wb') as out:
                shutil.copyfileobj(response, out)

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(download, parts))

        archive_path = staging / 'model.zip'
        with archive_path.open('wb') as archive_file:
            for part in parts:
                with (staging / part).open('rb') as fragment:
                    shutil.copyfileobj(fragment, archive_file)

        output = staging / 'output'
        model = output / 'pretrained_model'
        model.mkdir(parents=True)
        with ZipFile(archive_path) as archive:
            for name in MODEL_FILES:
                with archive.open('pretrained_model/' + name) as source, (model / name).open('wb') as out:
                    shutil.copyfileobj(source, out)
        validate_model(model)
        output.rename(TARGET)
    print(TARGET / 'pretrained_model')


if __name__ == '__main__':
    main()
