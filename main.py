"""Main pipeline orchestrator for MP4 to MP3 conversion and transcription."""

import logging
import sys
from pathlib import Path
from typing import Optional
import argparse

from src.config import Config
from src.drive_client import DriveClient
from src.converter import Converter
from src.transcriber import Transcriber

logger = logging.getLogger(__name__)


class Pipeline:
    """Main pipeline for processing videos from Google Drive."""
    
    def __init__(self, config: Config):
        """
        Initialize pipeline.
        
        Args:
            config: Configuration object
        """
        self.config = config
        self.drive_client: Optional[DriveClient] = None
        self.converter: Optional[Converter] = None
        self.transcriber: Optional[Transcriber] = None
        
    def setup(self):
        """Initialize all components."""
        logger.info("Setting up pipeline...")
        
        # Validate configuration
        self.config.validate()
        
        # Initialize Drive client
        logger.info("Initializing Google Drive client...")
        self.drive_client = DriveClient(
            self.config.credentials_path,
            self.config.token_path
        )
        
        # Initialize converter
        logger.info("Initializing converter...")
        self.converter = Converter(
            audio_bitrate=self.config.audio_bitrate,
            audio_channels=self.config.audio_channels
        )
        
        # Initialize transcriber if needed
        if self.config.run_transcription:
            logger.info("Initializing transcriber...")
            self.transcriber = Transcriber(
                model_size=self.config.whisper_model,
                device=self.config.whisper_device
            )
        
        logger.info("Pipeline setup complete")
    
    def run(self):
        """Execute the complete pipeline."""
        try:
            # Setup components
            self.setup()
            
            # Resolve folder ID
            folder_id = self._resolve_folder_id()
            if not folder_id:
                logger.error("Could not resolve Drive folder")
                return False
            
            # List MP4 files
            logger.info("Listing MP4 files in Drive folder...")
            files = self.drive_client.list_mp4_files(folder_id)
            
            if not files:
                logger.warning("No MP4 files found in the specified folder")
                return True
            
            logger.info(f"Found {len(files)} MP4 file(s) to process")
            
            # Create output folder in Drive (in root, not inside source folder)
            # This prevents permission errors when source folder is shared/read-only
            output_folder_id = self.drive_client.get_or_create_folder(
                self.config.output_folder_name,
                parent_id=None  # Create in root Drive folder
            )
            
            # Process each file
            success_count = 0
            error_count = 0
            
            for i, file_info in enumerate(files, 1):
                file_id = file_info['id']
                file_name = file_info['name']
                file_size_mb = int(file_info.get('size', 0)) / (1024 * 1024)
                
                logger.info(f"\n{'='*60}")
                logger.info(f"Processing file {i}/{len(files)}: {file_name} ({file_size_mb:.1f} MB)")
                logger.info(f"{'='*60}")
                
                try:
                    # Process single file
                    if self._process_file(file_id, file_name, output_folder_id):
                        success_count += 1
                    else:
                        error_count += 1
                        
                except Exception as e:
                    logger.error(f"Error processing {file_name}: {e}", exc_info=True)
                    error_count += 1
            
            # Summary
            logger.info(f"\n{'='*60}")
            logger.info("PIPELINE COMPLETE")
            logger.info(f"Total files: {len(files)}")
            logger.info(f"Successful: {success_count}")
            logger.info(f"Failed: {error_count}")
            logger.info(f"{'='*60}")
            
            return error_count == 0
            
        except Exception as e:
            logger.error(f"Pipeline failed: {e}", exc_info=True)
            return False
    
    def _resolve_folder_id(self) -> Optional[str]:
        """Resolve folder ID from name or ID."""
        if self.config.drive_folder_id:
            logger.info(f"Using provided folder ID: {self.config.drive_folder_id}")
            return self.config.drive_folder_id
        
        if self.config.drive_folder_name:
            logger.info(f"Searching for folder: {self.config.drive_folder_name}")
            return self.drive_client.find_folder_by_name(self.config.drive_folder_name)
        
        return None
    
    def _process_file(self, file_id: str, file_name: str, output_folder_id: str) -> bool:
        """
        Process a single file: download, convert, transcribe, upload.
        
        Args:
            file_id: Google Drive file ID
            file_name: Original file name
            output_folder_id: Output folder ID in Drive
            
        Returns:
            True if successful, False otherwise
        """
        # Prepare local paths
        video_path = self.config.temp_dir / file_name
        audio_name = Path(file_name).stem + '.mp3'
        audio_path = self.config.temp_dir / audio_name
        transcript_name = Path(file_name).stem + '_transcript.txt'
        transcript_path = self.config.temp_dir / transcript_name
        
        try:
            # Step 1: Download video
            logger.info(f"Step 1/4: Downloading {file_name}...")
            if not self.drive_client.download_file(file_id, video_path):
                logger.error("Download failed")
                return False
            
            # Step 2: Convert to MP3
            logger.info(f"Step 2/4: Converting to MP3...")
            result_audio_path = self.converter.convert_mp4_to_mp3(video_path, audio_path)
            if not result_audio_path:
                logger.error("Conversion failed")
                return False
            
            # Step 3: Transcribe (if enabled)
            transcript_result = None
            if self.config.run_transcription and self.transcriber:
                logger.info(f"Step 3/4: Transcribing audio...")
                transcript_result = self.transcriber.transcribe_audio(
                    audio_path,
                    transcript_path
                )
                if not transcript_result:
                    logger.warning("Transcription failed, but continuing with MP3 upload")
            else:
                logger.info("Step 3/4: Transcription disabled, skipping...")
            
            # Step 4: Upload results
            logger.info(f"Step 4/4: Uploading results to Drive...")
            
            # Upload MP3
            self.drive_client.upload_file(audio_path, output_folder_id, audio_name)
            
            # Upload transcript if available
            if transcript_result and transcript_result.exists():
                self.drive_client.upload_file(transcript_path, output_folder_id, transcript_name)
            
            logger.info(f"✓ Successfully processed {file_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error processing file: {e}", exc_info=True)
            return False
            
        finally:
            # Cleanup temporary files
            self._cleanup_temp_files([video_path, audio_path, transcript_path])
    
    def _cleanup_temp_files(self, paths: list[Path]):
        """Remove temporary files."""
        for path in paths:
            try:
                if path.exists():
                    path.unlink()
                    logger.debug(f"Cleaned up: {path.name}")
            except Exception as e:
                logger.warning(f"Failed to cleanup {path.name}: {e}")


def setup_logging(level: str = "INFO"):
    """Configure logging."""
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('pipeline.log', encoding='utf-8')
        ]
    )


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Convert MP4 videos from Google Drive to MP3 with optional transcription'
    )
    
    # Required arguments
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        '--folder-id',
        help='Google Drive folder ID'
    )
    group.add_argument(
        '--folder-name',
        help='Google Drive folder name (will be searched)'
    )
    
    # Optional arguments
    parser.add_argument(
        '--output-folder',
        default='Processed',
        help='Name of output folder in Drive (default: Processed)'
    )
    parser.add_argument(
        '--transcribe',
        action='store_true',
        help='Enable audio transcription with Whisper'
    )
    parser.add_argument(
        '--whisper-model',
        default='large-v3',
        choices=['tiny', 'base', 'small', 'medium', 'large-v3'],
        help='Whisper model size (default: large-v3)'
    )
    parser.add_argument(
        '--bitrate',
        default='64k',
        help='Audio bitrate (default: 64k for speech)'
    )
    parser.add_argument(
        '--device',
        default='cpu',
        choices=['cpu', 'cuda'],
        help='Device for Whisper transcription (default: cpu)'
    )
    parser.add_argument(
        '--log-level',
        default='INFO',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
        help='Logging level (default: INFO)'
    )
    
    args = parser.parse_args()
    
    # Setup logging
    setup_logging(args.log_level)
    
    # Create configuration
    config = Config(
        drive_folder_id=args.folder_id,
        drive_folder_name=args.folder_name,
        output_folder_name=args.output_folder,
        audio_bitrate=args.bitrate,
        run_transcription=args.transcribe,
        whisper_model=args.whisper_model,
        whisper_device=args.device,
        log_level=args.log_level
    )
    
    # Run pipeline
    pipeline = Pipeline(config)
    success = pipeline.run()
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
