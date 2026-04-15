from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

from PIL import Image, UnidentifiedImageError

from app.models.settings import ProcessSettings, ResizeMode
from app.utils.file_utils import create_unique_output_path


class ImageProcessError(Exception):
    pass


@dataclass
class ProcessResult:
    input_path: Path
    output_path: Path


class ImageProcessor:
    def process_single(
        self,
        input_path: Path,
        output_dir: Path,
        settings: ProcessSettings,
        crop_rect: Optional[Tuple[int, int, int, int]] = None,
    ) -> ProcessResult:
        if not input_path.exists():
            raise ImageProcessError(f"入力ファイルが見つかりません: {input_path}")

        output_dir.mkdir(parents=True, exist_ok=True)

        try:
            with Image.open(input_path) as src:
                image = src.copy()

                # 単体処理時のみ切り抜き
                if settings.crop_enabled and crop_rect is not None:
                    image = self._apply_crop(image, crop_rect)
                image = self._apply_resize(image, settings)

                if settings.overwrite:
                    output_path = input_path
                else:
                    output_path = create_unique_output_path(
                        output_dir=output_dir,
                        base_name=input_path.stem,
                        suffix=input_path.suffix.lower(),
                    )
                self._save_image(image, output_path, settings)

                return ProcessResult(input_path=input_path, output_path=output_path)
        except UnidentifiedImageError as ex:
            raise ImageProcessError(f"画像を読み込めません: {input_path}") from ex
        except OSError as ex:
            raise ImageProcessError(f"画像処理に失敗しました: {input_path} ({ex})") from ex

    def _apply_resize(self, image: Image.Image, settings: ProcessSettings) -> Image.Image:
        original_width, original_height = image.size

        if settings.resize_mode == ResizeMode.NONE:
            return image

        if settings.resize_mode == ResizeMode.SCALE:
            if settings.scale_percent <= 0:
                raise ImageProcessError("倍率は 0 より大きい値を指定してください")
            ratio = settings.scale_percent / 100.0
            new_width = max(1, int(round(original_width * ratio)))
            new_height = max(1, int(round(original_height * ratio)))

        elif settings.resize_mode == ResizeMode.WIDTH:
            if settings.width <= 0:
                raise ImageProcessError("幅は 1 以上を指定してください")
            ratio = settings.width / original_width
            new_width = settings.width
            new_height = max(1, int(round(original_height * ratio)))

        elif settings.resize_mode == ResizeMode.HEIGHT:
            if settings.height <= 0:
                raise ImageProcessError("高さは 1 以上を指定してください")
            ratio = settings.height / original_height
            new_height = settings.height
            new_width = max(1, int(round(original_width * ratio)))

        elif settings.resize_mode == ResizeMode.LONG_EDGE:
            if settings.long_edge <= 0:
                raise ImageProcessError("長辺は 1 以上を指定してください")
            long_side = max(original_width, original_height)
            ratio = settings.long_edge / long_side
            new_width = max(1, int(round(original_width * ratio)))
            new_height = max(1, int(round(original_height * ratio)))

        else:
            raise ImageProcessError("不明なリサイズモードです")

        return image.resize((new_width, new_height), Image.Resampling.LANCZOS)

    def _apply_crop(self, image: Image.Image, crop_rect: Tuple[int, int, int, int]) -> Image.Image:
        left, top, right, bottom = crop_rect
        width, height = image.size

        if left < 0 or top < 0 or right > width or bottom > height:
            raise ImageProcessError("切り抜き範囲が画像サイズを超えています")
        if right <= left or bottom <= top:
            raise ImageProcessError("切り抜き範囲が不正です")

        return image.crop((left, top, right, bottom))

    def _strip_metadata_copy(self, image: Image.Image) -> Image.Image:
        # 画像ピクセルのみ新規 Image にコピーし、付随情報を落とす
        stripped = Image.new(image.mode, image.size)
        stripped.putdata(list(image.getdata()))
        return stripped

    def _save_image(self, image: Image.Image, output_path: Path, settings: ProcessSettings) -> None:
        image_format = "PNG" if output_path.suffix.lower() == ".png" else "JPEG"

        save_image = image
        if settings.remove_metadata:
            save_image = self._strip_metadata_copy(image)

        save_kwargs = {}
        if image_format == "JPEG":
            if save_image.mode not in ("RGB", "L"):
                save_image = save_image.convert("RGB")
            save_kwargs["quality"] = settings.jpg_quality
            save_kwargs["optimize"] = True
            if settings.remove_metadata:
                save_kwargs["exif"] = b""
        else:
            if settings.remove_metadata:
                # pnginfo を渡さないことでテキストメタデータを持ち越さない
                save_kwargs["pnginfo"] = None

        save_image.save(output_path, format=image_format, **save_kwargs)
