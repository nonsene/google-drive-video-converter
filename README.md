# MP4 Drive Converter

A Python-based automation pipeline to process lecture videos from Google Drive: convert MP4 to speech-optimized MP3 and optionally transcribe using OpenAI Whisper.

## Features

- 🔄 **Batch Processing**: Recursively process all MP4 files in a Google Drive folder
- 🎵 **Smart Conversion**: Convert MP4 to MP3 with speech-optimized settings (64kbps, mono)
- 🗣️ **Transcription**: Optional Whisper-based transcription (large-v3 with faster-whisper)
- ☁️ **Drive Integration**: Automatic upload of results to "Processed" folder
- 🛡️ **Error Handling**: Exponential backoff for API rate limits, skip failed files
- 🚀 **Performance**: Uses ffmpeg for fast conversion, faster-whisper for 4x speed improvement
- 📝 **Logging**: Comprehensive logging to console and file

## Requirements

- Python 3.13+
- [uv](https://github.com/astral-sh/uv) package manager
- ffmpeg (optional but recommended for better performance)
- Google Cloud project with Drive API enabled

## Installation

### 1. Clone the repository

```powershell
git clone <repository-url>
cd mp4-drive-converter
```

### 2. Install dependencies

```powershell
uv sync
```

### 3. Install ffmpeg (Recommended)

**Windows:**
- Download from https://ffmpeg.org/download.html
- Add ffmpeg to your PATH

**Alternative:** The script will use moviepy as a fallback if ffmpeg is not available.

### 4. Setup Google Drive API

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing one
3. Enable the **Google Drive API**
4. Go to **Credentials** → **Create Credentials** → **OAuth client ID**
5. Choose **Desktop app** as application type
6. Download `credentials.json`
7. Place it in `./credentials/credentials.json`

See [credentials/README.md](credentials/README.md) for detailed instructions.

### 5. Validate Setup

```powershell
uv run python validate.py
```

This will check your environment and show what's ready.

## Usage

**📌 For shared folders** (like "Compartilhados comigo > Academia Sigmoidal > Aulas Gravadas"), see [docs/SHARED_FOLDER_GUIDE.md](docs/SHARED_FOLDER_GUIDE.md) for specific instructions.

### Basic Usage (MP3 Conversion Only)

```powershell
# Using folder name (works best for "My Drive" folders)
uv run python main.py --folder-name "My Lectures"

# Using folder ID (recommended for shared folders)
uv run python main.py --folder-id "1a2b3c4d5e6f7g8h9i0j"
```

### With Transcription

```powershell
uv run python main.py --folder-name "Your Folder Name" --transcribe
```

### Advanced Options

```powershell
uv run python main.py \
  --folder-name "Academia Sigmoidal/Aulas Gravadas" \
  --transcribe \
  --whisper-model large-v3 \
  --device cpu \
  --bitrate 64k \
  --output-folder "Processed" \
  --log-level INFO
```

### Command-Line Options

| Option | Description | Default |
|--------|-------------|---------|
| `--folder-id` | Google Drive folder ID | - |
| `--folder-name` | Google Drive folder name (searched) | - |
| `--output-folder` | Output folder name in Drive | `Processed` |
| `--transcribe` | Enable Whisper transcription | `False` |
| `--whisper-model` | Whisper model size (tiny/base/small/medium/large-v3) | `large-v3` |
| `--device` | Device for Whisper (cpu/cuda) | `cpu` |
| `--bitrate` | Audio bitrate (e.g., 64k, 128k) | `64k` |
| `--log-level` | Logging level (DEBUG/INFO/WARNING/ERROR) | `INFO` |

## Project Structure

```
mp4-drive-converter/
├── main.py                    # CLI entry point and pipeline orchestration
├── src/
│   ├── __init__.py
│   ├── config.py              # Configuration management
│   ├── drive_client.py        # Google Drive API client
│   ├── converter.py           # MP4 to MP3 conversion
│   └── transcriber.py         # Whisper transcription
├── credentials/               # OAuth credentials (gitignored)
│   └── README.md             # Setup instructions
├── temp/                      # Temporary processing folder (gitignored)
├── docs/                      # Documentation
└── pyproject.toml            # Dependencies (managed by uv)
```

## How It Works

1. **Authentication**: Authenticates with Google Drive using OAuth 2.0
2. **File Discovery**: Lists all MP4 files in specified folder
3. **Download**: Downloads each video to temporary directory
4. **Conversion**: Converts MP4 to MP3 (64kbps mono, 22.05kHz sample rate)
5. **Transcription** (optional): Transcribes audio using Whisper
6. **Upload**: Uploads MP3 and transcript to "Processed" folder
7. **Cleanup**: Removes temporary files

## Technical Details

### Audio Optimization

- **Bitrate**: 64kbps (optimized for speech, reduces file size)
- **Channels**: Mono (1 channel, speech doesn't need stereo)
- **Sample Rate**: 22.05kHz (adequate for speech, half of standard 44.1kHz)

### Transcription

- **Model**: faster-whisper (4x faster than OpenAI Whisper)
- **VAD**: Voice Activity Detection filters out silence
- **Language**: Auto-detection with confidence scores
- **Output**: Clean text + optional timestamps

### Error Handling

- **API Rate Limits**: Exponential backoff (max 5 retries)
- **Failed Conversions**: Logged and skipped, processing continues
- **Failed Transcriptions**: MP3 is still uploaded
- **Network Errors**: Automatic retry with increasing delays

## Troubleshooting

### "ffmpeg not found"
Install ffmpeg or let the script use moviepy fallback (slower but functional).

### "Credentials file not found"
Download `credentials.json` from Google Cloud Console and place in `./credentials/`

### "Error 403: access_denied" (during OAuth)
Your Google Cloud app is in testing mode. Add yourself as a test user:
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Select your project → "APIs & Services" → "OAuth consent screen"
3. Scroll to "Test users" → Click "ADD USERS"
4. Add your Gmail address
5. Save and try again

See [docs/QUICKSTART.md](docs/QUICKSTART.md) for detailed OAuth setup.

### "Folder not found"
Ensure the folder name is exact (case-sensitive) or use folder ID instead.

**For shared folders** (like "Compartilhados comigo > Academia Sigmoidal > Aulas Gravadas"):
1. Open the folder in your browser
2. Copy the folder ID from the URL: `https://drive.google.com/drive/folders/YOUR_FOLDER_ID`
3. Use the folder ID instead of the name:
   ```powershell
   uv run python main.py --folder-id "YOUR_FOLDER_ID"
   ```

**Why?** Shared folders and nested paths work best with folder IDs.

### "Whisper model download slow"
First run downloads the model (~3GB for large-v3). Subsequent runs use cached model.

### "CUDA not available"
Use `--device cpu` (default). For GPU acceleration, install CUDA toolkit.

## Use Case: RAG Preprocessing

This tool is designed to prepare lecture videos for Retrieval-Augmented Generation (RAG) applications like NotebookLM:

1. **Extract Audio**: Convert video to lightweight MP3
2. **Transcribe**: Generate searchable text content
3. **Filter Noise**: Manual or automated filtering of off-topic content
4. **Feed to RAG**: Use transcripts for semantic search and Q&A

## Performance

Typical processing times (on CPU):
- **Download**: Depends on internet speed
- **Conversion**: ~0.5-1x realtime (60min video → 30-60sec)
- **Transcription**: ~2-3x realtime with large-v3 on CPU (60min video → 20-30min)

GPU (CUDA) can speed up transcription 5-10x.

## License

MIT License - See LICENSE file for details

## Contributing

Contributions welcome! Please open an issue or PR.

## Author

Built with Python 3.13, uv, and modern ML tools.
