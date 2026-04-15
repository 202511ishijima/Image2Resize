from dataclasses import dataclass
from enum import Enum


class ResizeMode(str, Enum):
    NONE = "none"
    SCALE = "scale"
    WIDTH = "width"
    HEIGHT = "height"
    LONG_EDGE = "long_edge"


@dataclass
class ProcessSettings:
    resize_mode: ResizeMode = ResizeMode.SCALE
    scale_percent: float = 100.0
    width: int = 0
    height: int = 0
    long_edge: int = 0
    crop_enabled: bool = False
    crop_width: int = 0
    crop_height: int = 0
    remove_metadata: bool = True
    jpg_quality: int = 95
    overwrite: bool = False
