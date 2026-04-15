from pathlib import Path

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png"}


def is_supported_image(path: Path) -> bool:
    return path.suffix.lower() in SUPPORTED_EXTENSIONS


def iter_images_recursive(root: Path):
    for path in root.rglob("*"):
        if path.is_file() and is_supported_image(path):
            yield path


def create_unique_output_path(output_dir: Path, base_name: str, suffix: str) -> Path:
    candidate = output_dir / f"{base_name}{suffix}"
    if not candidate.exists():
        return candidate

    index = 1
    while True:
        candidate = output_dir / f"{base_name}_{index}{suffix}"
        if not candidate.exists():
            return candidate
        index += 1
