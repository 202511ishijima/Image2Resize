from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from app.core.image_processor import ImageProcessError, ImageProcessor, ProcessResult
from app.models.settings import ProcessSettings
from app.utils.file_utils import iter_images_recursive


@dataclass
class BatchProcessSummary:
    success: List[ProcessResult] = field(default_factory=list)
    skipped: List[str] = field(default_factory=list)


class BatchProcessor:
    def __init__(self, image_processor: ImageProcessor):
        self.image_processor = image_processor

    def process_folder(
        self,
        input_dir: Path,
        output_dir: Path,
        settings: ProcessSettings,
    ) -> BatchProcessSummary:
        summary = BatchProcessSummary()

        if not input_dir.exists() or not input_dir.is_dir():
            raise ImageProcessError(f"入力フォルダが見つかりません: {input_dir}")

        for image_path in iter_images_recursive(input_dir):
            try:
                result = self.image_processor.process_single(
                    input_path=image_path,
                    output_dir=output_dir,
                    settings=settings,
                    crop_rect=None,  # 一括処理では切り抜きしない
                )
                summary.success.append(result)
            except Exception as ex:  # 個別失敗は継続
                summary.skipped.append(f"{image_path}: {ex}")

        return summary
