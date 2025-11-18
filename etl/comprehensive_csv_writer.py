"""
Comprehensive CSV writer for legal research platform
Includes all fields needed for dashboard: case type, citations, legal principles, judge analytics, etc.
"""
import pandas as pd
from pathlib import Path
from typing import List, Dict, Optional
from loguru import logger
from datetime import datetime
import json

from config.settings import settings


class ComprehensiveCSVWriter:
    """Write comprehensive case-judge data for legal research platform"""
    
    def __init__(self, output_path: Path = None):
        """
        Initialize CSV writer
        
        Args:
            output_path: Path to output CSV file
        """
        if output_path is None:
            output_path = settings.PROCESSED_DATA_DIR / f"comprehensive_legal_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        self.output_path = output_path
        self.records = []
    
    def _infer_case_type(self, case_name: str, head_matter: str, citations: List[Dict]) -> str:
        """
        Infer case type from case data (basic heuristic)
        
        Args:
            case_name: Case name
            head_matter: Head matter text
            citations: Citations list
            
        Returns:
            Inferred case type or "Unknown"
        """
        text = (case_name + " " + head_matter).lower()
        
        # Criminal indicators
        if any(word in text for word in ['criminal', 'indictment', 'prosecution', 'defendant', 'guilty', 'sentencing', 'arrest']):
            return "Criminal"
        
        # Civil indicators
        if any(word in text for word in ['contract', 'breach', 'tort', 'negligence', 'damages', 'plaintiff', 'defendant']):
            return "Civil"
        
        # Family law
        if any(word in text for word in ['divorce', 'custody', 'alimony', 'child support', 'marriage', 'family']):
            return "Family Law"
        
        # Employment
        if any(word in text for word in ['employment', 'discrimination', 'harassment', 'wage', 'labor', 'employee', 'employer']):
            return "Employment"
        
        # Contract
        if any(word in text for word in ['contract', 'agreement', 'breach', 'performance', 'obligation']):
            return "Contract"
        
        # Constitutional
        if any(word in text for word in ['constitutional', 'amendment', 'rights', 'due process', 'equal protection']):
            return "Constitutional"
        
        return "Unknown"
    
    def _extract_legal_principles(self, head_matter: str, full_text: str) -> str:
        """
        Extract legal principles (placeholder - requires NLP/AI)
        
        Args:
            head_matter: Head matter text
            full_text: Full case text
            
        Returns:
            JSON string of legal principles or empty
        """
        # TODO: Implement NLP extraction or AI-based extraction
        # For now, return empty - will be filled by AI processing later
        return ""
    
    def _format_citations_outgoing(self, citations: List[Dict]) -> str:
        """
        Format outgoing citations as JSON string
        
        Args:
            citations: List of citation dictionaries
            
        Returns:
            JSON string of citations
        """
        if not citations:
            return ""
        
        formatted = []
        for cite in citations[:20]:  # Limit to 20 citations
            formatted.append({
                'cite_string': cite.get('cite_string', ''),
                'reporter': cite.get('reporter', ''),
                'category': cite.get('category', ''),
                'weight': cite.get('weight', 1),
                'case_ids': cite.get('case_ids', [])
            })
        
        return json.dumps(formatted) if formatted else ""
    
    def add_match(
        self,
        case_data: Dict,
        judge_match: Dict,
        judge_info: Dict = None
    ):
        """
        Add a comprehensive matched case-judge record
        
        Args:
            case_data: Extracted case data from CaselawExtractor
            judge_match: Match result from JudgeMatcher
            judge_info: Additional judge information
        """
        metadata = case_data.get('metadata', {})
        text_data = case_data.get('text', {})
        citations = case_data.get('citations', [])
        
        # Extract judge information from FJC record
        fjc_record = judge_match.get('fjc_record', {})
        
        # Infer case type
        case_type = self._infer_case_type(
            metadata.get('case_name', ''),
            text_data.get('head_matter', ''),
            citations
        )
        
        # Extract decision year
        decision_date = metadata.get('decision_date', '')
        decision_year = decision_date.split('-')[0] if decision_date else None
        
        # Build comprehensive record
        record = {
            # ============================================
            # BASIC CASE METADATA (✅ Available)
            # ============================================
            'case_id': metadata.get('caselaw_id'),
            'case_name': metadata.get('case_name', ''),
            'name_abbreviation': metadata.get('name_abbreviation', ''),
            'docket_number': metadata.get('docket_number', ''),
            'official_citation': metadata.get('official_citation', ''),
            'decision_date': decision_date,
            'decision_year': decision_year,
            'first_page': metadata.get('first_page'),
            'last_page': metadata.get('last_page'),
            
            # ============================================
            # COURT INFORMATION (✅ Available)
            # ============================================
            'court_id': metadata.get('court_id'),
            'court_name': metadata.get('court_name', ''),
            'court_abbreviation': metadata.get('court_abbreviation', ''),
            'jurisdiction_id': metadata.get('jurisdiction_id'),
            'jurisdiction_name': metadata.get('jurisdiction_name', ''),
            
            # ============================================
            # CASE TYPE & CATEGORIZATION (⚠️ Inferred)
            # ============================================
            'case_type': case_type,  # Inferred from text
            'case_type_source': 'inferred' if case_type != 'Unknown' else 'missing',
            
            # ============================================
            # CASE SUMMARY & TEXT (✅ Available)
            # ============================================
            'case_summary': text_data.get('head_matter', '')[:1000] if text_data.get('head_matter') else '',  # Truncated
            'head_matter': text_data.get('head_matter', ''),
            'full_text_available': 'yes' if text_data.get('full_text') else 'no',
            'word_count': metadata.get('word_count'),
            'char_count': metadata.get('char_count'),
            
            # ============================================
            # LEGAL PRINCIPLES (❌ Missing - Requires AI)
            # ============================================
            'legal_principles': '',  # TODO: Extract via NLP/AI
            'legal_principles_available': 'no',
            
            # ============================================
            # CITATIONS - OUTGOING (✅ Available)
            # ============================================
            'citations_outgoing': self._format_citations_outgoing(citations),
            'citations_outgoing_count': len(citations),
            'citations_outgoing_available': 'yes' if citations else 'no',
            
            # ============================================
            # CITATIONS - INCOMING (❌ Missing - Requires reverse lookup)
            # ============================================
            'citations_incoming': '',  # TODO: Reverse citation lookup
            'citations_incoming_count': 0,
            'citations_incoming_available': 'no',
            
            # ============================================
            # CITATION NETWORK DATA (⚠️ Partial)
            # ============================================
            'citation_network_available': 'partial',  # Only outgoing available
            'influence_score': metadata.get('pagerank_percentile'),  # From case.law analysis
            
            # ============================================
            # JUDGE INFORMATION - FROM CASE.LAW (✅ Available)
            # ============================================
            'caselaw_judge_name': judge_match.get('caselaw_judge_name', ''),
            'judge_role': judge_info.get('role', '') if judge_info else '',
            'judge_role_detailed': judge_info.get('role', '') + (' - ' + judge_info.get('opinion_type', '')) if judge_info and judge_info.get('opinion_type') else (judge_info.get('role', '') if judge_info else ''),
            'opinion_type': judge_info.get('opinion_type', '') if judge_info else '',
            
            # ============================================
            # JUDGE INFORMATION - FROM FJC (✅ Available)
            # ============================================
            'judge_jid': judge_match.get('jid'),
            'judge_first_name': fjc_record.get('First Name', ''),
            'judge_middle_name': fjc_record.get('Middle Name', ''),
            'judge_last_name': fjc_record.get('Last Name', ''),
            'judge_suffix': fjc_record.get('Suffix', ''),
            'judge_full_name': judge_match.get('fjc_judge_name', ''),
            
            # ============================================
            # JUDGE DEMOGRAPHICS (✅ Available)
            # ============================================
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
            
            # ============================================
            # JUDGE EDUCATION (✅ Available)
            # ============================================
            'judge_school_1': fjc_record.get('School (1)', ''),
            'judge_degree_1': fjc_record.get('Degree (1)', ''),
            'judge_degree_year_1': fjc_record.get('Degree Year (1)'),
            'judge_school_2': fjc_record.get('School (2)', ''),
            'judge_degree_2': fjc_record.get('Degree (2)', ''),
            'judge_degree_year_2': fjc_record.get('Degree Year (2)'),
            
            # ============================================
            # JUDGE APPOINTMENT & COURT (✅ Available)
            # ============================================
            'judge_court_type_1': fjc_record.get('Court Type (1)', ''),
            'judge_court_name_1': fjc_record.get('Court Name (1)', ''),
            'judge_appointment_title_1': fjc_record.get('Appointment Title (1)', ''),
            'judge_appointing_president_1': fjc_record.get('Appointing President (1)', ''),
            'judge_president_party_1': fjc_record.get('Party of Appointing President (1)', ''),
            'judge_commission_date_1': fjc_record.get('Commission Date (1)'),
            'judge_termination_date_1': fjc_record.get('Termination Date (1)'),
            'judge_senior_status_date_1': fjc_record.get('Senior Status Date (1)'),
            'judge_professional_career': fjc_record.get('Professional Career', ''),
            
            # ============================================
            # JUDGE ANALYTICS (❌ Missing - Requires Calculation)
            # ============================================
            'judge_total_cases': None,  # TODO: Calculate from all cases
            'judge_grant_rate_civil': None,  # TODO: Calculate from case outcomes
            'judge_grant_rate_criminal': None,  # TODO: Calculate from case outcomes
            'judge_avg_decision_days': None,  # TODO: Calculate from decision dates
            'judge_recent_cases_count': None,  # TODO: Count recent cases
            'judge_analytics_available': 'no',
            
            # ============================================
            # MATCHING INFORMATION (✅ Available)
            # ============================================
            'match_method': judge_match.get('match_method', ''),
            'name_similarity': judge_match.get('name_similarity', 0.0),
            'court_match': judge_match.get('court_match', False),
            'date_overlap': judge_match.get('date_overlap', False),
            'overall_confidence': judge_match.get('overall_confidence', 0.0),
            
            # ============================================
            # CASE OUTCOME (❌ Missing - Requires Text Analysis)
            # ============================================
            'case_outcome': '',  # TODO: Extract from text (granted/denied/affirmed/reversed)
            'case_outcome_available': 'no',
            
            # ============================================
            # AI PREDICTION DATA (❌ Missing - Requires AI)
            # ============================================
            'ai_predicted_success_rate': None,  # TODO: AI prediction
            'ai_prediction_explanation': '',  # TODO: AI explanation
            'ai_prediction_available': 'no',
            
            # ============================================
            # ADDITIONAL METADATA (✅ Available)
            # ============================================
            'ocr_confidence': metadata.get('ocr_confidence'),
            'pagerank_percentile': metadata.get('pagerank_percentile'),
            'data_source': metadata.get('data_source', 'case.law'),
            'source_batch': metadata.get('source_batch', ''),
            'date_added': metadata.get('date_added', ''),
            'last_updated': metadata.get('last_updated', ''),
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
            df = pd.DataFrame()
        else:
            df = pd.DataFrame(self.records)
        
        # Save to CSV
        df.to_csv(self.output_path, index=False, encoding='utf-8')
        
        logger.info(f"Saved {len(self.records)} comprehensive records to {self.output_path}")
        
        return self.output_path
    
    def get_statistics(self) -> Dict:
        """
        Get statistics about the data availability
        
        Returns:
            Dictionary with statistics
        """
        if not self.records:
            return {
                'total_records': 0,
                'data_availability': {}
            }
        
        df = pd.DataFrame(self.records)
        
        stats = {
            'total_records': len(self.records),
            'unique_cases': df['case_id'].nunique(),
            'unique_judges': df['judge_jid'].nunique(),
            'data_availability': {
                'case_type_available': (df['case_type'] != 'Unknown').sum(),
                'citations_outgoing_available': (df['citations_outgoing_available'] == 'yes').sum(),
                'citations_incoming_available': (df['citations_incoming_available'] == 'yes').sum(),
                'legal_principles_available': (df['legal_principles_available'] == 'yes').sum(),
                'judge_analytics_available': (df['judge_analytics_available'] == 'yes').sum(),
                'case_outcome_available': (df['case_outcome_available'] == 'yes').sum(),
                'ai_prediction_available': (df['ai_prediction_available'] == 'yes').sum(),
            },
            'case_types': df['case_type'].value_counts().to_dict(),
            'avg_confidence': df['overall_confidence'].mean(),
        }
        
        return stats

