"""
CSV writer for saving final matched case-judge data
"""
import pandas as pd
from pathlib import Path
from typing import List, Dict
from loguru import logger
from datetime import datetime

from config.settings import settings


class CSVWriter:
    """Write matched case-judge data to CSV"""
    
    def __init__(self, output_path: Path = None):
        """
        Initialize CSV writer
        
        Args:
            output_path: Path to output CSV file (defaults to processed_data_dir)
        """
        if output_path is None:
            output_path = settings.PROCESSED_DATA_DIR / f"matched_cases_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        self.output_path = output_path
        self.records = []
    
    def add_match(
        self,
        case_data: Dict,
        judge_match: Dict,
        judge_info: Dict = None
    ):
        """
        Add a matched case-judge record
        
        Args:
            case_data: Extracted case data
            judge_match: Match result from JudgeMatcher
            judge_info: Additional judge information from FJC
        """
        metadata = case_data.get('metadata', {})
        text_data = case_data.get('text', {})
        
        # Extract judge information from FJC record
        fjc_record = judge_match.get('fjc_record', {})
        
        # Build record
        record = {
            # Case information
            'case_id': metadata.get('caselaw_id'),
            'case_name': metadata.get('case_name', ''),
            'name_abbreviation': metadata.get('name_abbreviation', ''),
            'docket_number': metadata.get('docket_number', ''),
            'official_citation': metadata.get('official_citation', ''),
            'decision_date': metadata.get('decision_date', ''),
            'first_page': metadata.get('first_page'),
            'last_page': metadata.get('last_page'),
            
            # Court information
            'court_id': metadata.get('court_id'),
            'court_name': metadata.get('court_name', ''),
            'court_abbreviation': metadata.get('court_abbreviation', ''),
            'jurisdiction_id': metadata.get('jurisdiction_id'),
            'jurisdiction_name': metadata.get('jurisdiction_name', ''),
            
            # Judge information from case.law
            'caselaw_judge_name': judge_match.get('caselaw_judge_name', ''),
            'judge_role': judge_info.get('role', '') if judge_info else '',
            'opinion_type': judge_info.get('opinion_type', '') if judge_info else '',
            
            # Judge information from FJC
            'judge_jid': judge_match.get('jid'),
            'judge_first_name': fjc_record.get('First Name', ''),
            'judge_middle_name': fjc_record.get('Middle Name', ''),
            'judge_last_name': fjc_record.get('Last Name', ''),
            'judge_suffix': fjc_record.get('Suffix', ''),
            'judge_full_name': judge_match.get('fjc_judge_name', ''),
            
            # Judge demographics
            'judge_birth_year': fjc_record.get('Birth Year'),
            'judge_birth_month': fjc_record.get('Birth Month'),
            'judge_birth_day': fjc_record.get('Birth Day'),
            'judge_birth_city': fjc_record.get('Birth City', ''),
            'judge_birth_state': fjc_record.get('Birth State', ''),
            'judge_death_year': fjc_record.get('Death Year'),
            'judge_death_month': fjc_record.get('Death Month'),
            'judge_death_day': fjc_record.get('Death Day'),
            'judge_gender': fjc_record.get('Gender', ''),
            'judge_race_ethnicity': fjc_record.get('Race or Ethnicity', ''),
            
            # Judge education (first education record)
            'judge_school_1': fjc_record.get('School (1)', ''),
            'judge_degree_1': fjc_record.get('Degree (1)', ''),
            'judge_degree_year_1': fjc_record.get('Degree Year (1)'),
            'judge_school_2': fjc_record.get('School (2)', ''),
            'judge_degree_2': fjc_record.get('Degree (2)', ''),
            'judge_degree_year_2': fjc_record.get('Degree Year (2)'),
            
            # Judge appointment (first appointment)
            'judge_court_type_1': fjc_record.get('Court Type (1)', ''),
            'judge_court_name_1': fjc_record.get('Court Name (1)', ''),
            'judge_appointment_title_1': fjc_record.get('Appointment Title (1)', ''),
            'judge_appointing_president_1': fjc_record.get('Appointing President (1)', ''),
            'judge_president_party_1': fjc_record.get('Party of Appointing President (1)', ''),
            'judge_commission_date_1': fjc_record.get('Commission Date (1)'),
            'judge_termination_date_1': fjc_record.get('Termination Date (1)'),
            'judge_senior_status_date_1': fjc_record.get('Senior Status Date (1)'),
            
            # Professional career
            'judge_professional_career': fjc_record.get('Professional Career', ''),
            
            # Matching information
            'match_method': judge_match.get('match_method', ''),
            'name_similarity': judge_match.get('name_similarity', 0.0),
            'court_match': judge_match.get('court_match', False),
            'date_overlap': judge_match.get('date_overlap', False),
            'overall_confidence': judge_match.get('overall_confidence', 0.0),
            
            # Case text (truncated for CSV)
            'head_matter': text_data.get('head_matter', '')[:1000] if text_data.get('head_matter') else '',
            'word_count': metadata.get('word_count'),
            'char_count': metadata.get('char_count'),
            
            # Analysis
            'pagerank_percentile': metadata.get('pagerank_percentile'),
            'ocr_confidence': metadata.get('ocr_confidence'),
        }
        
        self.records.append(record)
    
    def save(self) -> Path:
        """
        Save all records to CSV file
        
        Returns:
            Path to saved CSV file
        """
        # Ensure output directory exists
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        
        if not self.records:
            logger.warning("No records to save - creating empty CSV with headers")
            # Create empty DataFrame with expected columns
            df = pd.DataFrame(columns=[
                'case_id', 'case_name', 'name_abbreviation', 'docket_number', 'official_citation',
                'decision_date', 'first_page', 'last_page', 'court_id', 'court_name',
                'court_abbreviation', 'jurisdiction_id', 'jurisdiction_name',
                'caselaw_judge_name', 'judge_role', 'opinion_type',
                'judge_jid', 'judge_first_name', 'judge_middle_name', 'judge_last_name',
                'judge_suffix', 'judge_full_name', 'judge_birth_year', 'judge_birth_month',
                'judge_birth_day', 'judge_birth_city', 'judge_birth_state', 'judge_death_year',
                'judge_death_month', 'judge_death_day', 'judge_gender', 'judge_race_ethnicity',
                'judge_school_1', 'judge_degree_1', 'judge_degree_year_1', 'judge_school_2',
                'judge_degree_2', 'judge_degree_year_2', 'judge_court_type_1', 'judge_court_name_1',
                'judge_appointment_title_1', 'judge_appointing_president_1', 'judge_president_party_1',
                'judge_commission_date_1', 'judge_termination_date_1', 'judge_senior_status_date_1',
                'judge_professional_career', 'match_method', 'name_similarity', 'court_match',
                'date_overlap', 'overall_confidence', 'head_matter', 'word_count', 'char_count',
                'pagerank_percentile', 'ocr_confidence'
            ])
        else:
            df = pd.DataFrame(self.records)
        
        # Save to CSV
        df.to_csv(self.output_path, index=False, encoding='utf-8')
        
        logger.info(f"Saved {len(self.records)} matched records to {self.output_path}")
        
        return self.output_path
    
    def get_statistics(self) -> Dict:
        """
        Get statistics about the matched records
        
        Returns:
            Dictionary with statistics
        """
        if not self.records:
            return {
                'total_records': 0,
                'unique_cases': 0,
                'unique_judges': 0,
                'avg_confidence': 0.0,
                'high_confidence': 0,
                'medium_confidence': 0,
                'low_confidence': 0,
                'court_matches': 0,
                'date_overlaps': 0,
                'exact_matches': 0,
            }
        
        df = pd.DataFrame(self.records)
        
        stats = {
            'total_records': len(self.records),
            'unique_cases': df['case_id'].nunique(),
            'unique_judges': df['judge_jid'].nunique(),
            'avg_confidence': df['overall_confidence'].mean(),
            'high_confidence': len(df[df['overall_confidence'] >= 0.95]),
            'medium_confidence': len(df[(df['overall_confidence'] >= 0.80) & (df['overall_confidence'] < 0.95)]),
            'low_confidence': len(df[df['overall_confidence'] < 0.80]),
            'court_matches': df['court_match'].sum(),
            'date_overlaps': df['date_overlap'].sum(),
            'exact_matches': len(df[df['match_method'] == 'exact']),
        }
        
        return stats

