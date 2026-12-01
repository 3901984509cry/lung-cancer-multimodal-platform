"""Strict patch input policy; no implicit resizing or WSI preprocessing."""
from pathlib import Path
import warnings

import numpy as np
from PIL import Image, UnidentifiedImageError


class ModuleError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def read_patch(path):
    if Path(path).suffix.lower() not in {'.png', '.jpg', '.jpeg', '.tif', '.tiff'}:
        raise ModuleError('invalid_input', 'UNSUPPORTED_FORMAT', '请提供 PNG、JPEG 或单页 TIFF 图块。')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(path) as image:
                if image.format not in {'PNG', 'JPEG', 'TIFF'}:
                    raise ModuleError('invalid_input', 'UNSUPPORTED_FORMAT', '文件内容不是支持的图像格式。')
                if image.size != (256, 256):
                    raise ModuleError('invalid_input', 'INVALID_IMAGE_SIZE', '首版仅接受已切好的 256×256 图块；不自动缩放整张切片。')
                if image.mode != 'RGB' or getattr(image, 'n_frames', 1) != 1:
                    raise ModuleError('invalid_input', 'INVALID_IMAGE_MODE', '需要单页、8 位、三通道 RGB 图块。')
                if image.getexif().get(274, 1) != 1:
                    raise ModuleError('invalid_input', 'IMAGE_ORIENTATION', '请先校正 EXIF 方向再提交图块。')
                return np.array(image, dtype=np.uint8, copy=True)
    except ModuleError:
        raise
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombWarning,
            Image.DecompressionBombError):
        raise ModuleError('invalid_input', 'UNREADABLE_IMAGE', '无法读取图像，请检查文件是否完整。') from None


def preprocess(rgb):
    # Same arithmetic order as torchvision ToTensor + Normalize(0.5, 0.5).
    array = rgb.astype(np.float32) / np.float32(255.0)
    array = (array - np.float32(0.5)) / np.float32(0.5)
    return np.ascontiguousarray(array.transpose(2, 0, 1)[None])


def postprocess(array):
    array = np.asarray(array)
    if array.shape != (1, 3, 256, 256) or not np.isfinite(array).all():
        raise ModuleError('inference_error', 'INVALID_MODEL_OUTPUT', '模型输出尺寸或数值无效。')
    if array.min() < -1.00001 or array.max() > 1.00001:
        raise ModuleError('inference_error', 'INVALID_MODEL_RANGE', '模型输出超出预期的 [-1, 1] 范围。')
    rgb = ((array[0].transpose(1, 2, 0).clip(-1, 1) * 0.5 + 0.5) * 255)
    return np.rint(rgb).astype(np.uint8)
