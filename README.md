# Muxly

A simple desktop app that combines a single music file with multiple images to produce an MP4 video ready for YouTube upload (1920×1080, H.264/AAC).

## Features

- Select one audio file (MP3, WAV, FLAC, AAC, OGG, M4A, …)
- Add and reorder multiple images (JPG, PNG, BMP, WEBP, …)
- Images are evenly distributed across the full audio duration
- Configurable minimum display time per image (default: 5 s)
- If the calculated time per image falls below the minimum a warning is shown, and the video is generated using equal spacing to match the audio length
- Output: 1920×1080, 30 fps, H.264 video + AAC audio

## Download (pre-built binaries)

Go to the [Releases](../../releases) page and download the binary for your platform:

| Platform | File |
|----------|------|
| Windows  | `muxly-windows.exe` |
| macOS    | `muxly-macos` |
| Linux    | `muxly-linux` |

### macOS / Linux — make the binary executable

```bash
chmod +x muxly-macos   # or muxly-linux
./muxly-macos
```

## Run from source

### Requirements

- Python 3.9 or later
- `tkinter` (included with most Python distributions; on Ubuntu: `sudo apt install python3-tk`)

### Install and run

```bash
git clone https://github.com/YOUR_USERNAME/muxly.git
cd muxly
pip install -r requirements.txt
python main.py
```

## Usage

1. Click **Select Music File** and choose your audio track.
2. Click **Add Images** and select one or more image files. Use **Move Up / Move Down** to reorder them.
3. Set the **Minimum display time** (how many seconds each image should be shown at least).
4. Click **Select Output Path** and choose where to save the MP4.
5. Click **Generate Video** and wait for the progress bar to finish.

## Building from source

```bash
pip install -r requirements.txt pyinstaller
pyinstaller --onefile --windowed --name muxly \
    --hidden-import imageio_ffmpeg \
    --hidden-import PIL._tkinter_finder \
    main.py
# Output: dist/muxly  (or dist/muxly.exe on Windows)
```

## License

MIT
