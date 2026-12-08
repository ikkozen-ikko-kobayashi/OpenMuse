"""Real-time background blur / replacement using MediaPipe selfie segmentation.

Uses models/selfie_segmenter.tflite (MediaPipe's official selfie segmenter,
~244KB, https://storage.googleapis.com/mediapipe-models/...).
"""

import os

import cv2
import mediapipe as mp
import numpy as np

_MODEL_PATH = os.path.join(os.path.dirname(__file__), "models", "selfie_segmenter.tflite")

_BaseOptions = mp.tasks.BaseOptions
_ImageSegmenter = mp.tasks.vision.ImageSegmenter
_ImageSegmenterOptions = mp.tasks.vision.ImageSegmenterOptions
_VisionRunningMode = mp.tasks.vision.RunningMode


class BackgroundProcessor:
    """Applies a person-mask-based background effect (blur or replacement)
    to a stream of BGR frames, one at a time, in capture order.
    """

    def __init__(
        self,
        mode: str = "blur",
        replacement_image_path: str | None = None,
        blur_ksize: int = 55,
        model_path: str = _MODEL_PATH,
    ) -> None:
        if mode not in ("blur", "image"):
            raise ValueError(f"Unknown background mode: {mode!r}")
        if mode == "image" and not replacement_image_path:
            raise ValueError("mode='image' requires replacement_image_path")
        if not os.path.exists(model_path):
            raise FileNotFoundError(
                f"Segmentation model not found at {model_path}. "
                "Expected models/selfie_segmenter.tflite in the project."
            )

        self.mode = mode
        self.blur_ksize = blur_ksize if blur_ksize % 2 == 1 else blur_ksize + 1
        self._replacement_bgr = None
        if mode == "image":
            img = cv2.imread(replacement_image_path)
            if img is None:
                raise FileNotFoundError(f"Could not read image: {replacement_image_path}")
            self._replacement_bgr = img

        options = _ImageSegmenterOptions(
            base_options=_BaseOptions(model_asset_path=model_path),
            running_mode=_VisionRunningMode.VIDEO,
            output_confidence_masks=True,
        )
        self._segmenter = _ImageSegmenter.create_from_options(options)
        self._frame_index = 0

    def close(self) -> None:
        self._segmenter.close()

    def __enter__(self) -> "BackgroundProcessor":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def process(self, frame_bgr: np.ndarray) -> np.ndarray:
        """Return a copy of frame_bgr with the background blurred/replaced."""
        h, w = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        # VIDEO mode needs a monotonically increasing timestamp in ms.
        timestamp_ms = self._frame_index
        self._frame_index += 1
        result = self._segmenter.segment_for_video(mp_image, timestamp_ms)

        mask = result.confidence_masks[0].numpy_view()  # (H, W) or (H, W, 1) float32 0..1
        if mask.ndim == 2:
            mask = mask[:, :, None]
        mask3 = np.repeat(mask, 3, axis=2)

        if self.mode == "blur":
            background = cv2.GaussianBlur(frame_bgr, (self.blur_ksize, self.blur_ksize), 0)
        else:
            background = cv2.resize(self._replacement_bgr, (w, h))

        composited = frame_bgr.astype(np.float32) * mask3 + background.astype(np.float32) * (
            1 - mask3
        )
        return composited.astype(np.uint8)
