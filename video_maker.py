"""
Video generation logic: combines a music file with a sequence of images
into an MP4 video suitable for YouTube upload (1920x1080, H.264/AAC).
"""

import os

import numpy as np
import proglog
from PIL import Image
from moviepy.editor import AudioFileClip, ImageClip, concatenate_videoclips

TARGET_SIZE = (1920, 1080)
FPS = 30


def _prepare_frame(img_path: str) -> np.ndarray:
    """
    Open an image, scale it to fit within 1920x1080 (maintaining aspect ratio),
    and center it on a black background.  Returns a uint8 RGB numpy array.
    """
    with Image.open(img_path) as img:
        img = img.convert("RGB")
        img.thumbnail(TARGET_SIZE, Image.LANCZOS)
        bg = Image.new("RGB", TARGET_SIZE, (0, 0, 0))
        x = (TARGET_SIZE[0] - img.width) // 2
        y = (TARGET_SIZE[1] - img.height) // 2
        bg.paste(img, (x, y))
        return np.array(bg)


class _EncodingLogger(proglog.ProgressBarLogger):
    """proglog logger that forwards ffmpeg frame progress to a callback."""

    def __init__(self, total_duration: float, callback):
        super().__init__()
        self._total = total_duration
        self._cb = callback

    def bars_callback(self, bar, attr, value, old_value=None):
        if bar == "t" and attr == "index" and self._total > 0:
            pct = min(100.0, value / self._total * 100)
            self._cb(pct)


class VideoMaker:
    def __init__(
        self,
        music_file: str,
        image_files: list,
        output_file: str,
        min_image_time: int = 5,
        progress_callback=None,
        encode_progress_callback=None,
        status_callback=None,
        warning_callback=None,
    ):
        self.music_file = music_file
        self.image_files = image_files
        self.output_file = output_file
        self.min_image_time = max(1, min_image_time)
        self._progress = progress_callback or (lambda v: None)
        self._encode_progress = encode_progress_callback or (lambda v: None)
        self._status = status_callback or (lambda m: None)
        self._warn = warning_callback or (lambda m: None)

    def generate(self):
        self._status("Loading audio...")
        self._progress(3)

        audio = AudioFileClip(self.music_file)
        total_duration = audio.duration
        num_images = len(self.image_files)

        # Calculate per-image duration
        time_per_image = total_duration / num_images

        if time_per_image < self.min_image_time:
            self._warn(
                f"The audio is {total_duration:.1f}s long with {num_images} images, "
                f"giving {time_per_image:.1f}s per image — below the minimum of "
                f"{self.min_image_time}s.\n\n"
                f"The video will be generated using equal spacing to match the audio length. "
                f"Consider removing some images or using longer audio."
            )

        self._status(f"Processing {num_images} images ({time_per_image:.1f}s each)...")
        self._progress(5)

        clips = []
        for i, img_path in enumerate(self.image_files):
            self._status(f"Processing image {i + 1}/{num_images}: {os.path.basename(img_path)}")
            self._progress(5 + int((i / num_images) * 65))

            frame = _prepare_frame(img_path)
            clip = ImageClip(frame).set_duration(time_per_image)
            clips.append(clip)

        self._status("Assembling clips...")
        self._progress(72)

        video = concatenate_videoclips(clips, method="compose")

        # Sync audio/video lengths: video always follows audio length
        video_duration = video.duration
        if audio.duration > video_duration:
            audio = audio.subclip(0, video_duration)

        video = video.set_audio(audio)

        self._status("Encoding video — this may take a while...")
        self._progress(78)
        self._encode_progress(0)

        enc_logger = _EncodingLogger(
            total_duration=video.duration,
            callback=self._encode_progress,
        )
        video.write_videofile(
            self.output_file,
            fps=FPS,
            codec="libx264",
            audio_codec="aac",
            ffmpeg_params=["-crf", "18", "-preset", "medium"],
            logger=enc_logger,
        )
        self._encode_progress(100)
        self._progress(100)
        self._status("Done!")
