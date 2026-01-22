"""Configuration management for the MP4 Drive Converter pipeline."""

import os
from pathlib import Path
from typing import Optional
import json


class Config:
    """Central configuration for the pipeline."""
    
    def __init__(
        self,
        drive_folder_id: Optional[str] = None,
        drive_folder_name: Optional[str] = None,
        output_folder_name: str = "Processed",
        audio_bitrate: str = "64k",
        audio_channels: int = 1,
        run_transcription: bool = False,
        whisper_model: str = "large-v3",
        whisper_device: str = "cpu",
        temp_dir: str = "./temp",
        credentials_path: str = "./credentials/credentials.json",
        token_path: str = "./credentials/token.json",
        log_level: str = "INFO"
    ):
        """
        Initialize configuration.
        
        Args:
            drive_folder_id: Google Drive folder ID (takes precedence over name)
            drive_folder_name: Google Drive folder name (searched if ID not provided)
            output_folder_name: Name of output folder in Drive
            audio_bitrate: MP3 bitrate (e.g., "64k", "128k")
            audio_channels: Number of audio channels (1=mono, 2=stereo)
            run_transcription: Whether to run Whisper transcription
            whisper_model: Whisper model size (tiny, base, small, medium, large-v3)
            whisper_device: Device for Whisper ("cpu", "cuda")
            temp_dir: Local temporary directory for processing
            credentials_path: Path to Google OAuth credentials.json
            token_path: Path to store OAuth token
            log_level: Logging level (DEBUG, INFO, WARNING, ERROR)
        """
        self.drive_folder_id = drive_folder_id
        self.drive_folder_name = drive_folder_name
        self.output_folder_name = output_folder_name
        self.audio_bitrate = audio_bitrate
        self.audio_channels = audio_channels
        self.run_transcription = run_transcription
        self.whisper_model = whisper_model
        self.whisper_device = whisper_device
        self.temp_dir = Path(temp_dir)
        self.credentials_path = Path(credentials_path)
        self.token_path = Path(token_path)
        self.log_level = log_level
        
        # Create temp directory if it doesn't exist
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
    def validate(self) -> bool:
        """Validate configuration parameters."""
        if not self.drive_folder_id and not self.drive_folder_name:
            raise ValueError("Either drive_folder_id or drive_folder_name must be provided")
        
        if not self.credentials_path.exists():
            raise FileNotFoundError(
                f"Credentials file not found at {self.credentials_path}. "
                "Please download credentials.json from Google Cloud Console."
            )
        
        return True
    
    @classmethod
    def from_dict(cls, config_dict: dict) -> "Config":
        """Create Config from dictionary."""
        return cls(**config_dict)
    
    @classmethod
    def from_json_file(cls, filepath: str) -> "Config":
        """Load configuration from JSON file."""
        with open(filepath, 'r') as f:
            config_dict = json.load(f)
        return cls.from_dict(config_dict)
    
    def to_dict(self) -> dict:
        """Convert configuration to dictionary."""
        return {
            "drive_folder_id": self.drive_folder_id,
            "drive_folder_name": self.drive_folder_name,
            "output_folder_name": self.output_folder_name,
            "audio_bitrate": self.audio_bitrate,
            "audio_channels": self.audio_channels,
            "run_transcription": self.run_transcription,
            "whisper_model": self.whisper_model,
            "whisper_device": self.whisper_device,
            "temp_dir": str(self.temp_dir),
            "credentials_path": str(self.credentials_path),
            "token_path": str(self.token_path),
            "log_level": self.log_level
        }
