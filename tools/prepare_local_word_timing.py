"""Install a pinned optional model into a new local directory, never into Helix."""
import argparse
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.local_word_timing import MODEL_FILES, MODEL_REVISION, validate_model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    directory = parser.parse_args().directory.expanduser().resolve()
    if directory.exists():
        validate_model(directory)
        print(directory)
        return
    directory.parent.mkdir(parents=True, exist_ok=True)
    base = "https://huggingface.co/Systran/faster-whisper-small/resolve"
    with TemporaryDirectory(dir=directory.parent) as tmp:
        staging = Path(tmp) / "model"
        staging.mkdir()
        for name in MODEL_FILES:
            with urlopen(f"{base}/{MODEL_REVISION}/{name}", timeout=60) as src, (
                staging / name
            ).open("xb") as dst:
                shutil.copyfileobj(src, dst)
        validate_model(staging)
        # Never replace a valid existing model or a nonempty destination.
        if directory.exists():
            validate_model(directory)
        else:
            staging.rename(directory)
    print(directory)


if __name__ == "__main__":
    main()
