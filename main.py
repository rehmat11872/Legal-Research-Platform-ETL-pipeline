"""
Main orchestration script for Legal Research Platform ETL
"""
import sys
from pathlib import Path
from loguru import logger
from tqdm import tqdm
import pandas as pd

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from config.settings import settings
from data_sources.caselaw_downloader import CaselawDownloader
from etl.extractors import CaselawExtractor, FJCExtractor
from etl.matchers import JudgeMatcher
from etl.csv_writer import CSVWriter
from etl.comprehensive_csv_writer import ComprehensiveCSVWriter


# Configure logging
logger.remove()
logger.add(
    sys.stdout,
    format=settings.LOG_FORMAT,
    level=settings.LOG_LEVEL
)
logger.add(
    settings.LOGS_DIR / "etl_{time}.log",
    rotation="1 day",
    retention="30 days",
    level="DEBUG"
)


class LegalResearchETL:
    """Main ETL orchestrator"""
    
    def __init__(self):
        self.caselaw_dir = settings.RAW_DATA_DIR / "caselaw"
        self.processed_dir = settings.PROCESSED_DATA_DIR
    
    def download_data(self, jurisdiction: str = "mont", force: bool = False, limit: int = None):
        """
        Download case.law JSON data
        
        Args:
            jurisdiction: Case.law jurisdiction code
            force: Force re-download
            limit: Limit number of volumes to download (None = all volumes)
        """
        logger.info("=" * 60)
        logger.info("STEP 1: DOWNLOADING CASELAW DATA")
        logger.info("=" * 60)
        
        # Download case.law data
        logger.info(f"Downloading case.law data for {jurisdiction}...")
        caselaw_downloader = CaselawDownloader(jurisdiction=jurisdiction)
        
        # Download metadata first
        volumes = caselaw_downloader.get_volumes()
        logger.info(f"Found {len(volumes)} volumes")
        
        # Download volumes (limit if specified, default to 2 for testing)
        if limit is None and not force:
            limit = 2  # Default: download first 2 volumes for testing
            logger.info(f"Downloading first {limit} volumes (use --limit to change)")
        elif limit is None:
            logger.info("Downloading all volumes...")
        
        caselaw_downloader.download_all(limit=limit)
        
        logger.info("Data download complete")
    
    def load_judges_from_csv(self):
        """Load all judges from existing judges.csv"""
        logger.info("=" * 60)
        logger.info("STEP 2: LOADING JUDGES FROM CSV")
        logger.info("=" * 60)
        
        fjc_df = FJCExtractor.load_judges_csv()
        
        logger.info(f"Loaded {len(fjc_df)} judge records from CSV")
        
        return fjc_df
    
    def process_cases(self, jurisdiction: str = "mont", fjc_df: pd.DataFrame = None, output_csv: Path = None):
        """
        Process cases from case.law and match with judges, save to CSV
        
        Args:
            jurisdiction: Jurisdiction code
            fjc_df: FJC judges DataFrame for matching
            output_csv: Output CSV path (optional)
        """
        logger.info("=" * 60)
        logger.info("STEP 3: PROCESSING CASES AND MATCHING JUDGES")
        logger.info("=" * 60)
        
        caselaw_dir = self.caselaw_dir / jurisdiction
        
        if not caselaw_dir.exists():
            logger.error(f"Case.law directory not found: {caselaw_dir}")
            return
        
        # Load FJC data if not provided
        if fjc_df is None:
            fjc_df = FJCExtractor.load_judges_csv()
        
        # Initialize judge matcher
        matcher = JudgeMatcher(fjc_df)
        
        # Initialize CSV writer (use comprehensive writer for full data)
        csv_writer = ComprehensiveCSVWriter(output_path=output_csv)
        
        # Process each case file
        case_generator = CaselawExtractor.load_cases_from_directory(caselaw_dir)
        
        cases_processed = 0
        judges_matched = []
        
        for case_data in tqdm(case_generator, desc="Processing cases"):
            try:
                # Match judges for this case
                for judge_info in case_data.get('judges', []):
                    match_result = matcher.match_judge(
                        caselaw_judge_name=judge_info.get('name', ''),
                        case_court_name=case_data['metadata'].get('court_name'),
                        case_decision_date=case_data['metadata'].get('decision_date')
                    )
                    
                    if match_result:
                        # Add to CSV writer
                        csv_writer.add_match(
                            case_data=case_data,
                            judge_match=match_result,
                            judge_info=judge_info
                        )
                        judges_matched.append(match_result)
                
                cases_processed += 1
                
                # Log progress
                if cases_processed % 10 == 0:
                    logger.info(f"Processed {cases_processed} cases, {len(judges_matched)} matches...")
            
            except Exception as e:
                logger.error(f"Failed to process case: {e}")
                continue
        
        # Save to CSV
        output_path = csv_writer.save()
        
        # Print matching statistics
        if judges_matched:
            stats = matcher.get_match_statistics(judges_matched)
            logger.info("=" * 60)
            logger.info("JUDGE MATCHING STATISTICS")
            logger.info("=" * 60)
            logger.info(f"Total matches: {stats['total']}")
            logger.info(f"High confidence: {stats['high_confidence']}")
            logger.info(f"Medium confidence: {stats['medium_confidence']}")
            logger.info(f"Low confidence: {stats['low_confidence']}")
            logger.info(f"Exact matches: {stats['exact_matches']}")
            logger.info(f"Court matches: {stats['court_matches']}")
            logger.info(f"Date matches: {stats['date_matches']}")
            logger.info(f"Average confidence: {stats['avg_confidence']:.2%}")
        
            # Print CSV statistics
            csv_stats = csv_writer.get_statistics()
            logger.info("=" * 60)
            logger.info("CSV OUTPUT STATISTICS")
            logger.info("=" * 60)
            logger.info(f"Total records: {csv_stats['total_records']}")
            logger.info(f"Unique cases: {csv_stats['unique_cases']}")
            logger.info(f"Unique judges: {csv_stats['unique_judges']}")
            logger.info(f"Average confidence: {csv_stats.get('avg_confidence', 0):.2%}")
            logger.info(f"Output file: {output_path}")
            
            # Print data availability
            if 'data_availability' in csv_stats:
                logger.info("=" * 60)
                logger.info("DATA AVAILABILITY STATUS")
                logger.info("=" * 60)
                avail = csv_stats['data_availability']
                logger.info(f"✅ Case type inferred: {avail.get('case_type_available', 0)}/{csv_stats['total_records']}")
                logger.info(f"✅ Citations outgoing: {avail.get('citations_outgoing_available', 0)}/{csv_stats['total_records']}")
                logger.info(f"❌ Citations incoming: {avail.get('citations_incoming_available', 0)}/{csv_stats['total_records']} (requires reverse lookup)")
                logger.info(f"❌ Legal principles: {avail.get('legal_principles_available', 0)}/{csv_stats['total_records']} (requires AI/NLP)")
                logger.info(f"❌ Judge analytics: {avail.get('judge_analytics_available', 0)}/{csv_stats['total_records']} (requires calculation)")
                logger.info(f"❌ Case outcomes: {avail.get('case_outcome_available', 0)}/{csv_stats['total_records']} (requires text analysis)")
                logger.info(f"❌ AI predictions: {avail.get('ai_prediction_available', 0)}/{csv_stats['total_records']} (requires AI)")
            
            if 'case_types' in csv_stats:
                logger.info("=" * 60)
                logger.info("CASE TYPE DISTRIBUTION")
                logger.info("=" * 60)
                for case_type, count in csv_stats['case_types'].items():
                    logger.info(f"  {case_type}: {count}")
        
        logger.info(f"Case processing complete: {cases_processed} cases processed")
    
    
    def run_full_pipeline(self, jurisdiction: str = "mont", skip_download: bool = False, output_csv: Path = None, limit: int = None, force: bool = False):
        """
        Run complete ETL pipeline
        
        Args:
            jurisdiction: Jurisdiction code
            skip_download: Skip data download step
            output_csv: Output CSV path (optional)
            limit: Limit number of volumes to download
            force: Force re-download and download all volumes
        """
        logger.info("=" * 80)
        logger.info("LEGAL RESEARCH PLATFORM - FULL ETL PIPELINE")
        logger.info("=" * 80)
        
        try:
            # Download data
            if not skip_download:
                self.download_data(jurisdiction=jurisdiction, force=force, limit=limit)
            
            # Load judges from CSV
            fjc_df = self.load_judges_from_csv()
            
            # Process cases and save to CSV
            self.process_cases(jurisdiction=jurisdiction, fjc_df=fjc_df, output_csv=output_csv)
            
            logger.info("=" * 80)
            logger.info("ETL PIPELINE COMPLETE!")
            logger.info("=" * 80)
            
            return True
            
        except Exception as e:
            logger.error(f"Pipeline failed: {e}")
            import traceback
            traceback.print_exc()
            return False


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Legal Research Platform ETL Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run full pipeline for Montana
  python main.py --full --jurisdiction mont
  
  # Download data only
  python main.py --download --jurisdiction mont
  
  # Load judges only (from CSV)
  python main.py --load-judges
  
  # Process cases only (requires judges.csv)
  python main.py --process-cases --jurisdiction mont
  
  # Process cases with custom output CSV
  python main.py --process-cases --jurisdiction mont --output-csv results.csv
        """
    )
    
    parser.add_argument("--full", action="store_true", help="Run full pipeline")
    parser.add_argument("--download", action="store_true", help="Download data only")
    parser.add_argument("--load-judges", action="store_true", help="Load judges only")
    parser.add_argument("--process-cases", action="store_true", help="Process cases only")
    parser.add_argument("--jurisdiction", default="mont", help="Jurisdiction code (default: mont)")
    parser.add_argument("--skip-download", action="store_true", help="Skip download step in full pipeline")
    parser.add_argument("--output-csv", type=str, help="Output CSV file path")
    parser.add_argument("--limit", type=int, help="Limit number of volumes to download (default: 2, use 0 for all)")
    parser.add_argument("--force", action="store_true", help="Force re-download and download all volumes")
    
    args = parser.parse_args()
    
    etl = LegalResearchETL()
    
    output_path = Path(args.output_csv) if args.output_csv else None
    
    # Handle limit: 0 means all volumes (None), None means use default (2)
    download_limit = None
    if args.limit is not None:
        if args.limit == 0:
            download_limit = None  # None means download all volumes
        else:
            download_limit = args.limit
    
    if args.full:
        etl.run_full_pipeline(
            jurisdiction=args.jurisdiction,
            skip_download=args.skip_download,
            output_csv=output_path,
            limit=download_limit,
            force=args.force
        )
    elif args.download:
        etl.download_data(
            jurisdiction=args.jurisdiction,
            force=args.force,
            limit=download_limit
        )
    elif args.load_judges:
        etl.load_judges_from_csv()
    elif args.process_cases:
        etl.process_cases(jurisdiction=args.jurisdiction, output_csv=output_path)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
