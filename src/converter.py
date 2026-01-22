"""MP4 to MP3 converter using ffmpeg."""

import logging
import subprocess
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class Converter:
    """Handles video to audio conversion."""
    
    def __init__(self, audio_bitrate: str = "64k", audio_channels: int = 1):
        """
        Initialize converter.
        
        Args:
            audio_bitrate: Output audio bitrate (e.g., "64k", "128k")
            audio_channels: Number of audio channels (1=mono, 2=stereo)
        """
        self.audio_bitrate = audio_bitrate
        self.audio_channels = audio_channels
        self._check_ffmpeg()
    
    def _check_ffmpeg(self):
        """Check if ffmpeg is available in system PATH."""
        try:
            result = subprocess.run(
                ['ffmpeg', '-version'],
                capture_output=True,
                text=True,
                check=True
            )
            logger.info("ffmpeg is available")
        except (subprocess.CalledProcessError, FileNotFoundError):
            logger.warning(
                "ffmpeg not found in PATH. Will attempt to use moviepy fallback. "
                "For better performance, install ffmpeg: https://ffmpeg.org/download.html"
            )
    
    def convert_mp4_to_mp3(
        self,
        input_path: Path,
        output_path: Optional[Path] = None
    ) -> Optional[Path]:
        """
        Convert MP4 video to MP3 audio.
        
        Args:
            input_path: Path to input MP4 file
            output_path: Path for output MP3 file (default: same name, .mp3 extension)
            
        Returns:
            Path to output MP3 file if successful, None otherwise
        """
        if not input_path.exists():
            logger.error(f"Input file not found: {input_path}")
            return None
        
        if output_path is None:
            output_path = input_path.with_suffix('.mp3')
        
        # Ensure output directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Try ffmpeg first (faster and more efficient)
        try:
            return self._convert_with_ffmpeg(input_path, output_path)
        except Exception as e:
            logger.warning(f"ffmpeg conversion failed: {e}. Trying moviepy fallback...")
            try:
                return self._convert_with_moviepy(input_path, output_path)
            except Exception as e2:
                logger.error(f"moviepy conversion also failed: {e2}")
                return None
    
    def _convert_with_ffmpeg(self, input_path: Path, output_path: Path) -> Path:
        """
        Convert using ffmpeg subprocess.
        
        Optimized for speech with lower bitrate and mono channel.
        """
        logger.info(f"Converting {input_path.name} to MP3 using ffmpeg...")
        
        cmd = [
            'ffmpeg',
            '-i', str(input_path),
            '-vn',  # No video
            '-acodec', 'libmp3lame',  # MP3 codec
            '-b:a', self.audio_bitrate,  # Audio bitrate
            '-ac', str(self.audio_channels),  # Audio channels
            '-ar', '22050',  # Sample rate (22.05kHz is fine for speech)
            '-y',  # Overwrite output file
            str(output_path)
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True,
                timeout=3600  # 1 hour timeout for large files
            )
            
            if output_path.exists():
                input_size = input_path.stat().st_size / (1024 * 1024)  # MB
                output_size = output_path.stat().st_size / (1024 * 1024)  # MB
                compression_ratio = (1 - output_size / input_size) * 100
                logger.info(
                    f"Conversion successful: {input_path.name} "
                    f"({input_size:.1f}MB → {output_size:.1f}MB, "
                    f"{compression_ratio:.1f}% reduction)"
                )
                return output_path
            else:
                raise RuntimeError("Output file was not created")
                
        except subprocess.CalledProcessError as e:
            logger.error(f"ffmpeg error: {e.stderr}")
            raise
        except subprocess.TimeoutExpired:
            logger.error("ffmpeg conversion timed out (>1 hour)")
            raise
    
    def _convert_with_moviepy(self, input_path: Path, output_path: Path) -> Path:
        """
        Convert using moviepy as fallback.
        
        This is slower but doesn't require ffmpeg in PATH.
        """
        logger.info(f"Converting {input_path.name} to MP3 using moviepy...")
        
        try:
            from moviepy.editor import VideoFileClip
            
            # Load video file
            video = VideoFileClip(str(input_path))
            
            # Extract audio
            audio = video.audio
            if audio is None:
                raise RuntimeError("Video file has no audio track")
            
            # Write audio file
            audio.write_audiofile(
                str(output_path),
                bitrate=self.audio_bitrate,
                fps=22050,  # Sample rate
                nbytes=2,
                codec='libmp3lame',
                logger=None  # Suppress moviepy's verbose output
            )
            
            # Clean up
            audio.close()
            video.close()
            
            if output_path.exists():
                input_size = input_path.stat().st_size / (1024 * 1024)  # MB
                output_size = output_path.stat().st_size / (1024 * 1024)  # MB
                compression_ratio = (1 - output_size / input_size) * 100
                logger.info(
                    f"Conversion successful: {input_path.name} "
                    f"({input_size:.1f}MB → {output_size:.1f}MB, "
                    f"{compression_ratio:.1f}% reduction)"
                )
                return output_path
            else:
                raise RuntimeError("Output file was not created")
                
        except ImportError:
            logger.error("moviepy is not installed")
            raise
        except Exception as e:
            logger.error(f"moviepy conversion error: {e}")
            raise
