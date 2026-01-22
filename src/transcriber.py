"""Audio transcription using Whisper model via faster-whisper."""

import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class Transcriber:
    """Handles audio transcription using Whisper."""
    
    def __init__(
        self,
        model_size: str = "large-v3",
        device: str = "cpu",
        compute_type: str = "int8"
    ):
        """
        Initialize transcriber.
        
        Args:
            model_size: Whisper model size (tiny, base, small, medium, large-v3)
            device: Device to run inference on ("cpu", "cuda")
            compute_type: Compute type for quantization ("int8", "float16", "float32")
        """
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.model = None
        self._load_model()
    
    def _load_model(self):
        """Load Whisper model using faster-whisper."""
        try:
            from faster_whisper import WhisperModel
            
            logger.info(
                f"Loading Whisper model '{self.model_size}' "
                f"on {self.device} with {self.compute_type}..."
            )
            
            self.model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
                download_root=None  # Use default cache directory
            )
            
            logger.info("Whisper model loaded successfully")
            
        except ImportError:
            logger.error("faster-whisper is not installed")
            raise
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")
            raise
    
    def transcribe_audio(
        self,
        audio_path: Path,
        output_path: Optional[Path] = None,
        language: Optional[str] = None
    ) -> Optional[Path]:
        """
        Transcribe audio file to text.
        
        Args:
            audio_path: Path to audio file (MP3, WAV, etc.)
            output_path: Path for output text file (default: same name, .txt extension)
            language: Language code (e.g., 'pt', 'en'). None for auto-detection.
            
        Returns:
            Path to output text file if successful, None otherwise
        """
        if not audio_path.exists():
            logger.error(f"Audio file not found: {audio_path}")
            return None
        
        if output_path is None:
            output_path = audio_path.with_suffix('.txt')
        
        # Ensure output directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            logger.info(f"Transcribing {audio_path.name}...")
            
            # Transcribe audio
            segments, info = self.model.transcribe(
                str(audio_path),
                language=language,
                beam_size=5,
                vad_filter=True,  # Voice activity detection to filter silence
                vad_parameters=dict(
                    min_silence_duration_ms=500
                )
            )
            
            # Detected language info
            detected_language = info.language
            language_probability = info.language_probability
            logger.info(
                f"Detected language: {detected_language} "
                f"(probability: {language_probability:.2f})"
            )
            
            # Write transcription to file
            with open(output_path, 'w', encoding='utf-8') as f:
                # Write metadata header
                f.write(f"# Transcription of {audio_path.name}\n")
                f.write(f"# Language: {detected_language} (confidence: {language_probability:.2%})\n")
                f.write(f"# Model: {self.model_size}\n\n")
                
                # Write segments
                for segment in segments:
                    text = segment.text.strip()
                    if text:  # Skip empty segments
                        # Optionally include timestamps
                        # f.write(f"[{segment.start:.2f}s -> {segment.end:.2f}s] {text}\n")
                        f.write(f"{text}\n")
            
            logger.info(f"Transcription saved to {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return None
    
    def transcribe_with_timestamps(
        self,
        audio_path: Path,
        output_path: Optional[Path] = None,
        language: Optional[str] = None
    ) -> Optional[Path]:
        """
        Transcribe audio with detailed timestamps for each segment.
        
        Args:
            audio_path: Path to audio file
            output_path: Path for output text file
            language: Language code (None for auto-detection)
            
        Returns:
            Path to output file if successful, None otherwise
        """
        if not audio_path.exists():
            logger.error(f"Audio file not found: {audio_path}")
            return None
        
        if output_path is None:
            output_path = audio_path.with_name(audio_path.stem + '_timestamped.txt')
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            logger.info(f"Transcribing {audio_path.name} with timestamps...")
            
            segments, info = self.model.transcribe(
                str(audio_path),
                language=language,
                beam_size=5,
                vad_filter=True
            )
            
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(f"# Transcription of {audio_path.name}\n")
                f.write(f"# Language: {info.language} (confidence: {info.language_probability:.2%})\n\n")
                
                for segment in segments:
                    start_time = self._format_timestamp(segment.start)
                    end_time = self._format_timestamp(segment.end)
                    text = segment.text.strip()
                    if text:
                        f.write(f"[{start_time} -> {end_time}]\n{text}\n\n")
            
            logger.info(f"Timestamped transcription saved to {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return None
    
    @staticmethod
    def _format_timestamp(seconds: float) -> str:
        """Convert seconds to HH:MM:SS format."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
