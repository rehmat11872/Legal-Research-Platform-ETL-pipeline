"""
Case.law data downloader
Downloads JSON case files from static.case.law
"""
import requests
import json
from pathlib import Path
from typing import List, Optional, Dict
from tqdm import tqdm
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from loguru import logger

from config.settings import settings


class CaselawDownloader:
    """Downloads case data from case.law"""
    
    def __init__(self, jurisdiction: str = "mont", output_dir: Optional[Path] = None):
        """
        Initialize downloader
        
        Args:
            jurisdiction: Jurisdiction code (e.g., 'mont' for Montana)
            output_dir: Directory to save downloaded files
        """
        self.jurisdiction = jurisdiction
        self.base_url = f"{settings.CASELAW_BASE_URL}/{jurisdiction}"
        self.output_dir = output_dir or settings.RAW_DATA_DIR / "caselaw" / jurisdiction
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'LegalResearchPlatform/1.0'
        })
    
    def get_volumes(self) -> List[str]:
        """
        Get list of available volumes for jurisdiction
        
        Returns:
            List of volume numbers
        """
        try:
            response = self.session.get(f"{self.base_url}/", timeout=settings.REQUEST_TIMEOUT)
            response.raise_for_status()
            
            # Parse HTML to extract volume links
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(response.content, 'html.parser')
            
            volumes = []
            for link in soup.find_all('a'):
                href = link.get('href', '')
                # Handle both relative and absolute URLs
                # Examples: "1/" or "https://static.case.law/wash/1/"
                if href.endswith('/'):
                    # Extract volume number from URL
                    # Remove trailing slash
                    volume_part = href.rstrip('/')
                    # Get last part of path (volume number)
                    volume_num = volume_part.split('/')[-1]
                    # Check if it's a digit (volume number)
                    if volume_num.isdigit():
                        volumes.append(volume_num)
            
            # Remove duplicates and sort
            volumes = sorted(set(volumes), key=int)
            logger.info(f"Found {len(volumes)} volumes for {self.jurisdiction}")
            return volumes
            
        except Exception as e:
            logger.error(f"Failed to get volumes: {e}")
            return []
    
    def get_case_files(self, volume: str) -> List[str]:
        """
        Get list of case files in a volume
        
        Args:
            volume: Volume number
            
        Returns:
            List of case file URLs
        """
        try:
            cases_url = f"{self.base_url}/{volume}/cases/"
            response = self.session.get(cases_url, timeout=settings.REQUEST_TIMEOUT)
            response.raise_for_status()
            
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(response.content, 'html.parser')
            
            case_files = []
            for link in soup.find_all('a'):
                href = link.get('href', '')
                if href.endswith('.json'):
                    # Handle both relative and absolute URLs
                    if href.startswith('http'):
                        case_files.append(href)
                    else:
                        case_files.append(f"{cases_url}{href}")
            
            logger.info(f"Found {len(case_files)} cases in volume {volume}")
            return case_files
            
        except Exception as e:
            logger.error(f"Failed to get case files for volume {volume}: {e}")
            return []
    
    def download_case(self, case_url: str, retry_count: int = 0) -> Optional[Dict]:
        """
        Download a single case JSON file
        
        Args:
            case_url: URL of case JSON file
            retry_count: Current retry attempt
            
        Returns:
            Case data as dictionary, or None if failed
        """
        try:
            response = self.session.get(case_url, timeout=settings.REQUEST_TIMEOUT)
            response.raise_for_status()
            
            case_data = response.json()
            
            # Save to local file
            # URL structure: https://static.case.law/jurisdiction/volume/cases/filename.json
            case_filename = case_url.split('/')[-1]
            volume = case_url.split('/')[-3]
            # Create directory structure: jurisdiction/volume/cases/
            cases_dir = self.output_dir / volume / "cases"
            cases_dir.mkdir(parents=True, exist_ok=True)
            
            output_file = cases_dir / case_filename
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(case_data, f, indent=2, ensure_ascii=False)
            
            return case_data
            
        except Exception as e:
            if retry_count < settings.RETRY_ATTEMPTS:
                logger.warning(f"Retry {retry_count + 1} for {case_url}: {e}")
                time.sleep(settings.RETRY_DELAY)
                return self.download_case(case_url, retry_count + 1)
            else:
                logger.error(f"Failed to download {case_url} after {settings.RETRY_ATTEMPTS} attempts: {e}")
                return None
    
    def download_volume(self, volume: str) -> int:
        """
        Download all cases in a volume
        
        Args:
            volume: Volume number
            
        Returns:
            Number of successfully downloaded cases
        """
        case_files = self.get_case_files(volume)
        if not case_files:
            return 0
        
        success_count = 0
        logger.info(f"Downloading {len(case_files)} cases from volume {volume}")
        
        with ThreadPoolExecutor(max_workers=settings.MAX_WORKERS) as executor:
            futures = {executor.submit(self.download_case, url): url for url in case_files}
            
            with tqdm(total=len(case_files), desc=f"Volume {volume}") as pbar:
                for future in as_completed(futures):
                    result = future.result()
                    if result:
                        success_count += 1
                    pbar.update(1)
        
        logger.info(f"Downloaded {success_count}/{len(case_files)} cases from volume {volume}")
        return success_count
    
    def download_all(self, volumes: Optional[List[str]] = None, limit: Optional[int] = None):
        """
        Download all cases for jurisdiction
        
        Args:
            volumes: Specific volumes to download (if None, downloads all)
            limit: Limit number of volumes to download
        """
        if volumes is None:
            volumes = self.get_volumes()
        
        if limit:
            volumes = volumes[:limit]
        
        logger.info(f"Starting download of {len(volumes)} volumes")
        
        total_cases = 0
        for volume in volumes:
            cases_downloaded = self.download_volume(volume)
            total_cases += cases_downloaded
        
        logger.info(f"Download complete! Total cases downloaded: {total_cases}")
        
        # Save metadata
        metadata = {
            'jurisdiction': self.jurisdiction,
            'volumes_downloaded': volumes,
            'total_cases': total_cases,
            'download_date': time.strftime('%Y-%m-%d %H:%M:%S')
        }
        
        with open(self.output_dir / 'download_metadata.json', 'w') as f:
            json.dump(metadata, f, indent=2)
    
    def download_metadata_files(self, volume: str):
        """
        Download VolumeMetadata.json and CasesMetadata.json
        
        Args:
            volume: Volume number
        """
        metadata_files = ['VolumeMetadata.json', 'CasesMetadata.json']
        volume_url = f"{self.base_url}/{volume}/"
        
        for metadata_file in metadata_files:
            try:
                response = self.session.get(f"{volume_url}{metadata_file}", 
                                           timeout=settings.REQUEST_TIMEOUT)
                response.raise_for_status()
                
                volume_dir = self.output_dir / f"volume_{volume}"
                volume_dir.mkdir(parents=True, exist_ok=True)
                
                with open(volume_dir / metadata_file, 'wb') as f:
                    f.write(response.content)
                
                logger.info(f"Downloaded {metadata_file} for volume {volume}")
                
            except Exception as e:
                logger.error(f"Failed to download {metadata_file}: {e}")


# CLI interface
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Download case.law data")
    parser.add_argument("--jurisdiction", default="mont", help="Jurisdiction code")
    parser.add_argument("--volumes", nargs="+", help="Specific volumes to download")
    parser.add_argument("--limit", type=int, help="Limit number of volumes")
    parser.add_argument("--output-dir", help="Output directory")
    
    args = parser.parse_args()
    
    downloader = CaselawDownloader(
        jurisdiction=args.jurisdiction,
        output_dir=Path(args.output_dir) if args.output_dir else None
    )
    
    downloader.download_all(volumes=args.volumes, limit=args.limit)