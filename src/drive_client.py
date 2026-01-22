"""Google Drive client for listing, downloading, and uploading files."""

import io
import logging
import os
from pathlib import Path
from typing import List, Optional, Dict, Any
from tqdm import tqdm

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload
from googleapiclient.errors import HttpError
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

logger = logging.getLogger(__name__)

# Google Drive API scopes
SCOPES = ['https://www.googleapis.com/auth/drive']


class DriveClient:
    """Client for interacting with Google Drive API."""
    
    def __init__(self, credentials_path: Path, token_path: Path):
        """
        Initialize Drive client.
        
        Args:
            credentials_path: Path to credentials.json from Google Cloud Console
            token_path: Path to store/load OAuth token
        """
        self.credentials_path = credentials_path
        self.token_path = token_path
        self.service = None
        self._authenticate()
    
    def _authenticate(self):
        """Authenticate with Google Drive API using OAuth 2.0."""
        creds = None
        
        # Load existing token if available
        if self.token_path.exists():
            try:
                creds = Credentials.from_authorized_user_file(str(self.token_path), SCOPES)
            except Exception as e:
                logger.warning(f"Failed to load existing token: {e}")
        
        # Refresh or create new credentials
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                logger.info("Refreshing expired credentials...")
                creds.refresh(Request())
            else:
                logger.info("Starting OAuth flow...")
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(self.credentials_path), SCOPES
                )
                creds = flow.run_local_server(port=0)
            
            # Save credentials for future runs
            self.token_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.token_path, 'w') as token:
                token.write(creds.to_json())
            logger.info(f"Credentials saved to {self.token_path}")
        
        self.service = build('drive', 'v3', credentials=creds)
        logger.info("Successfully authenticated with Google Drive")
    
    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=4, max=60),
        retry=retry_if_exception_type(HttpError),
        reraise=True
    )
    def find_folder_by_name(self, folder_name: str) -> Optional[str]:
        """
        Find folder ID by name.
        
        Args:
            folder_name: Name of the folder to search for
            
        Returns:
            Folder ID if found, None otherwise
        """
        try:
            query = f"name='{folder_name}' and mimeType='application/vnd.google-apps.folder' and trashed=false"
            results = self.service.files().list(
                q=query,
                spaces='drive',
                fields='files(id, name)',
                pageSize=10
            ).execute()
            
            files = results.get('files', [])
            if not files:
                logger.warning(f"No folder found with name: {folder_name}")
                return None
            
            if len(files) > 1:
                logger.warning(f"Multiple folders found with name '{folder_name}'. Using first one.")
            
            folder_id = files[0]['id']
            logger.info(f"Found folder '{folder_name}' with ID: {folder_id}")
            return folder_id
            
        except HttpError as e:
            logger.error(f"Error finding folder: {e}")
            raise
    
    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=4, max=60),
        retry=retry_if_exception_type(HttpError),
        reraise=True
    )
    def list_mp4_files(self, folder_id: str) -> List[Dict[str, Any]]:
        """
        List all MP4 files in a folder.
        
        Args:
            folder_id: Google Drive folder ID
            
        Returns:
            List of file metadata dictionaries
        """
        try:
            query = f"'{folder_id}' in parents and mimeType='video/mp4' and trashed=false"
            results = self.service.files().list(
                q=query,
                spaces='drive',
                fields='files(id, name, size, createdTime)',
                pageSize=1000
            ).execute()
            
            files = results.get('files', [])
            logger.info(f"Found {len(files)} MP4 files in folder")
            return files
            
        except HttpError as e:
            logger.error(f"Error listing files: {e}")
            raise
    
    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=4, max=60),
        retry=retry_if_exception_type(HttpError),
        reraise=True
    )
    def download_file(self, file_id: str, output_path: Path) -> bool:
        """
        Download a file from Google Drive.
        
        Args:
            file_id: Google Drive file ID
            output_path: Local path to save the file
            
        Returns:
            True if successful, False otherwise
        """
        try:
            request = self.service.files().get_media(fileId=file_id)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Get file size for progress bar
            file_metadata = self.service.files().get(fileId=file_id, fields='size').execute()
            file_size = int(file_metadata.get('size', 0))
            
            with io.FileIO(str(output_path), 'wb') as fh:
                downloader = MediaIoBaseDownload(fh, request)
                done = False
                
                with tqdm(total=file_size, unit='B', unit_scale=True, unit_divisor=1024, 
                         desc=f"Downloading {output_path.name}", ncols=80) as pbar:
                    while not done:
                        status, done = downloader.next_chunk()
                        if status:
                            pbar.update(int(status.progress() * file_size) - pbar.n)
            
            logger.info(f"Downloaded file to {output_path}")
            return True
            
        except HttpError as e:
            logger.error(f"Error downloading file: {e}")
            return False
    
    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=4, max=60),
        retry=retry_if_exception_type(lambda e: isinstance(e, HttpError) and e.resp.status != 403),
        reraise=True
    )
    def create_folder(self, folder_name: str, parent_id: Optional[str] = None) -> str:
        """
        Create a folder in Google Drive.
        
        Args:
            folder_name: Name of the folder to create
            parent_id: Parent folder ID (None for root)
            
        Returns:
            Created folder ID
        """
        try:
            file_metadata = {
                'name': folder_name,
                'mimeType': 'application/vnd.google-apps.folder'
            }
            if parent_id:
                file_metadata['parents'] = [parent_id]
                
            folder = self.service.files().create(
                body=file_metadata,
                fields='id'
            ).execute()
            
            folder_id = folder.get('id')
            location = "root Drive" if not parent_id else f"parent folder {parent_id}"
            logger.info(f"Created folder '{folder_name}' in {location} with ID: {folder_id}")
            return folder_id
            
        except HttpError as e:
            if e.resp.status == 403:
                # Don't retry permission errors
                logger.error(f"Permission denied creating folder '{folder_name}': {e}")
                logger.error("Tip: Shared folders typically don't allow subfolder creation")
            else:
                logger.error(f"Error creating folder: {e}")
            raise
    
    def get_or_create_folder(self, folder_name: str, parent_id: Optional[str] = None) -> str:
        """
        Get existing folder or create if it doesn't exist.
        
        Args:
            folder_name: Name of the folder
            parent_id: Parent folder ID
            
        Returns:
            Folder ID
        """
        # Search for existing folder
        try:
            query = f"name='{folder_name}' and mimeType='application/vnd.google-apps.folder' and trashed=false"
            if parent_id:
                query += f" and '{parent_id}' in parents"
            
            results = self.service.files().list(
                q=query,
                spaces='drive',
                fields='files(id, name)',
                pageSize=1
            ).execute()
            
            files = results.get('files', [])
            if files:
                folder_id = files[0]['id']
                logger.info(f"Found existing folder '{folder_name}' with ID: {folder_id}")
                return folder_id
            
        except HttpError as e:
            logger.warning(f"Error searching for folder: {e}")
        
        # Create new folder if not found
        return self.create_folder(folder_name, parent_id)
    
    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=4, max=60),
        retry=retry_if_exception_type(HttpError),
        reraise=True
    )
    def upload_file(self, file_path: Path, parent_folder_id: str, file_name: Optional[str] = None) -> str:
        """
        Upload a file to Google Drive.
        
        Args:
            file_path: Local file path to upload
            parent_folder_id: Parent folder ID in Drive
            file_name: Custom name for uploaded file (default: use local filename)
            
        Returns:
            Uploaded file ID
        """
        try:
            if not file_path.exists():
                raise FileNotFoundError(f"File not found: {file_path}")
            
            file_name = file_name or file_path.name
            
            # Determine MIME type
            mime_type = 'audio/mpeg' if file_path.suffix == '.mp3' else 'text/plain'
            
            file_metadata = {
                'name': file_name,
                'parents': [parent_folder_id]
            }
            
            file_size = file_path.stat().st_size
            media = MediaFileUpload(str(file_path), mimetype=mime_type, resumable=True)
            request = self.service.files().create(
                body=file_metadata,
                media_body=media,
                fields='id'
            )
            
            response = None
            with tqdm(total=file_size, unit='B', unit_scale=True, unit_divisor=1024,
                     desc=f"Uploading {file_name}", ncols=80) as pbar:
                while response is None:
                    status, response = request.next_chunk()
                    if status:
                        pbar.update(int(status.progress() * file_size) - pbar.n)
            
            file_id = response.get('id')
            logger.info(f"Uploaded '{file_name}' to Drive with ID: {file_id}")
            return file_id
            
        except HttpError as e:
            logger.error(f"Error uploading file: {e}")
            raise
