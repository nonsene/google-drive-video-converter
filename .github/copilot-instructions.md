# MP4 Drive Converter - AI Agent Instructions

## Project Overview
Python pipeline for automated MP4→MP3 conversion and Whisper transcription from Google Drive folders. Optimized for lecture processing and RAG applications (NotebookLM).

## Architecture

### Module Breakdown
```
src/
├── config.py          # Configuration with validation
├── drive_client.py    # Google Drive API (OAuth, list, download, upload)
├── converter.py       # MP4→MP3 (ffmpeg primary, moviepy fallback)
└── transcriber.py     # Whisper transcription (faster-whisper)
main.py                # CLI + pipeline orchestration
```

### Data Flow
1. **Authenticate** → Google Drive OAuth 2.0
2. **List** → Find MP4 files in specified folder
3. **Download** → Temp storage (`./temp/`)
4. **Convert** → MP4→MP3 (64kbps mono, 22.05kHz)
5. **Transcribe** (optional) → Whisper large-v3
6. **Upload** → Results to "Processed" folder in Drive
7. **Cleanup** → Remove temp files

## Development Environment

### Python & Packages
- **Python**: 3.13+ (see `.python-version`)
- **Package Manager**: **uv** (NOT pip) - all package operations go through uv
  - Add dependencies: `uv add <package>`
  - Sync: `uv sync`
  - Run: `uv run python main.py [args]`
  - Install script: `uv run python <script>.py`

### Key Dependencies
- `google-api-python-client` - Drive API (v3)
- `google-auth-*` - OAuth 2.0 authentication
- `moviepy` - Video processing fallback
- `faster-whisper` - Optimized Whisper (CTranslate2 backend)
- `tenacity` - Retry/backoff decorators
- `tqdm` - Progress bars for downloads

## Critical Patterns

### Error Handling
- **API calls**: `@retry` decorator with exponential backoff (5 attempts, min 4s, max 60s)
- **File processing**: Skip failed files, log errors, continue batch
- **Graceful degradation**: ffmpeg→moviepy fallback, transcribe failure doesn't block upload
- **Timeouts**: 1-hour timeout per file conversion to handle large files

### Configuration
Uses `Config` class ([src/config.py](src/config.py)):
```python
Config(
    drive_folder_id="..." or drive_folder_name="...",
    run_transcription=True/False,
    whisper_model="large-v3",
    audio_bitrate="64k",
    audio_channels=1,  # Mono
    temp_dir="./temp",
    log_level="INFO"
)
```
- Validates required params (folder ID/name, credentials)
- Supports JSON file loading via `Config.from_json_file()`
- Auto-creates temp directory on init

### Logging
- Console + file (`pipeline.log`)
- Levels: DEBUG, INFO, WARNING, ERROR
- Set via `--log-level` CLI arg
- Each module uses `logger = logging.getLogger(__name__)`

### Pipeline Architecture
All processing happens in `Pipeline` class ([main.py](main.py)):
1. **Setup phase**: Initialize Drive client, Converter, Transcriber
2. **Discovery**: Resolve folder ID, list MP4 files
3. **Output folder**: Created in Drive **root** (not in source folder) to avoid permission issues with shared folders
4. **Batch processing**: Process each file, track success/error counts
5. **Cleanup**: Temp files removed after each file processed

## Common Workflows

### Run Pipeline
```powershell
# Basic (conversion only)
uv run python main.py --folder-name "Academia Sigmoidal/Aulas Gravadas"

# With transcription
uv run python main.py --folder-id "abc123" --transcribe --whisper-model large-v3

# Full options
uv run python main.py --folder-name "Lectures" --transcribe --device cpu --bitrate 64k --output-folder "Processed"
```

### First-Time Setup
1. Create Google Cloud project, enable Drive API
2. Download `credentials.json` → `./credentials/`
3. Run pipeline → OAuth browser flow → `token.json` saved
4. Subsequent runs use saved token

### Testing Modules
```python
# Test converter only
from src.converter import Converter
conv = Converter(audio_bitrate="64k")
conv.convert_mp4_to_mp3(Path("video.mp4"))

# Test transcriber only
from src.transcriber import Transcriber
trans = Transcriber(model_size="base", device="cpu")
trans.transcribe_audio(Path("audio.mp3"))

# Test Drive client independently
from src.drive_client import DriveClient
client = DriveClient(
    Path("./credentials/credentials.json"),
    Path("./credentials/token.json")
)
files = client.list_mp4_files("folder_id")
```

### Validation
Before running pipeline, use `validate.py` to check:
- Python 3.13+ installed
- All dependencies available
- ffmpeg in PATH (optional but recommended)
- Credentials file exists
```powershell
uv run python validate.py
```

## Design Decisions

### Why ffmpeg over moviepy?
- 10-20x faster for large files
- Lower memory usage
- Falls back to moviepy if ffmpeg not in PATH

### Why faster-whisper?
- 4x faster than OpenAI Whisper
- Uses CTranslate2 quantization
- Same accuracy, lower resource usage

### Why 64kbps mono?
- Speech-optimized (doesn't need stereo/high bitrate)
- Reduces file size 90%+ vs original MP4
- Still clear for transcription

### Why separate modules?
- **Testability**: Each component can be tested independently
- **Reusability**: Converter/Transcriber can be used standalone
- **Maintainability**: Clear separation of concerns

### Why output folder in Drive root?
- Shared folders may be read-only for nested folder creation
- Creating output in root ("My Drive") avoids permission errors
- User can manually move "Processed" folder if needed

## Important Notes

### Credentials Security
- `credentials.json` and `token.json` are gitignored
- Never commit credentials to version control
- Each user needs their own Google Cloud project

### Temp Directory
- Created automatically in `./temp/`
- Files cleaned up after processing
- If process crashes, manual cleanup may be needed

### OAuth Token Refresh
- Token auto-refreshes when expired
- If refresh fails, delete `token.json` and re-authenticate

### Large Files
- Conversion has 1-hour timeout per file
- Network download/upload can take time
- Use INFO logging to track progress

## Troubleshooting Patterns

### "Credentials file not found"
→ Missing `credentials.json` in `./credentials/`

### "ffmpeg not found"
→ Script auto-falls back to moviepy (slower)

### "Folder not found"
→ Use exact folder name (case-sensitive) or folder ID
→ For shared folders ("Compartilhados comigo"), prefer folder ID
→ Nested paths don't work with --folder-name, use folder ID instead

### API rate limits
→ Exponential backoff handles automatically

### CUDA errors with Whisper
→ Use `--device cpu` (default)

## Future Enhancements (Not Implemented)
- Parallel file processing
- Resume failed batches
- Custom naming patterns
- Subtitle generation (SRT/VTT)
- Language-specific processing
