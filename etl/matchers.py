"""
Judge matching logic - matches case.law judges with FJC records
"""
from typing import Dict, List, Optional, Tuple
from datetime import datetime, date
import pandas as pd
from loguru import logger

from utils.name_matcher import NameMatcher
from config.settings import settings


class JudgeMatcher:
    """Matches judges from case.law with FJC CSV data"""
    
    def __init__(self, fjc_judges_df: pd.DataFrame):
        """
        Initialize matcher with FJC judges data
        
        Args:
            fjc_judges_df: DataFrame with FJC judge records
        """
        self.fjc_judges = fjc_judges_df
        self._prepare_matching_index()
    
    def _prepare_matching_index(self):
        """Prepare index for efficient matching"""
        # Create full name column if not exists
        if 'full_name' not in self.fjc_judges.columns:
            self.fjc_judges['full_name'] = self.fjc_judges.apply(
                lambda row: ' '.join(filter(None, [
                    str(row.get('First Name', '')),
                    str(row.get('Middle Name', '')),
                    str(row.get('Last Name', '')),
                    str(row.get('Suffix', ''))
                ])).strip(),
                axis=1
            )
        
        # Create search pool: (jid, full_name) tuples
        self.candidate_pool = list(
            zip(self.fjc_judges['jid'].tolist(), self.fjc_judges['full_name'].tolist())
        )
        
        logger.info(f"Prepared matching index with {len(self.candidate_pool)} FJC judges")
    
    def match_judge(
        self,
        caselaw_judge_name: str,
        case_court_name: Optional[str] = None,
        case_decision_date: Optional[str] = None,
        match_threshold: float = None
    ) -> Optional[Dict]:
        """
        Match a single judge from case.law to FJC CSV data
        
        Args:
            caselaw_judge_name: Judge name from case.law
            case_court_name: Court name from case
            case_decision_date: Date case was decided
            match_threshold: Minimum similarity threshold (uses setting if None)
            
        Returns:
            Dictionary with match information, or None if no match
        """
        if match_threshold is None:
            match_threshold = settings.FUZZY_MATCH_THRESHOLD
        
        # Find name matches
        name_match = NameMatcher.find_best_match(
            caselaw_judge_name,
            self.candidate_pool,
            threshold=match_threshold
        )
        
        if not name_match:
            logger.debug(f"No name match found for: {caselaw_judge_name}")
            return None
        
        jid, matched_name, name_similarity = name_match
        
        # Get FJC record
        fjc_record = self.fjc_judges[self.fjc_judges['jid'] == jid].iloc[0]
        
        # Validate with court and date if provided
        # Court matching can be disabled via settings (useful when matching state courts with federal judges)
        if settings.REQUIRE_COURT_MATCH and case_court_name:
            court_match = self._validate_court(fjc_record, case_court_name)
        else:
            # Don't require court match - still check and report, but don't penalize
            court_match = self._validate_court(fjc_record, case_court_name) if case_court_name else True
        
        date_overlap = self._validate_date(fjc_record, case_decision_date) if case_decision_date else True
        
        # Calculate overall confidence
        confidence = self._calculate_confidence(
            name_similarity,
            court_match,
            date_overlap,
            require_court_match=settings.REQUIRE_COURT_MATCH
        )
        
        # Determine match method
        if name_similarity >= 0.99:
            match_method = 'exact'
        elif name_similarity >= settings.HIGH_CONFIDENCE_THRESHOLD:
            match_method = 'high_confidence_fuzzy'
        else:
            match_method = 'fuzzy'
        
        return {
            'jid': jid,
            'fjc_judge_name': matched_name,
            'caselaw_judge_name': caselaw_judge_name,
            'name_similarity': name_similarity,
            'court_match': court_match,
            'date_overlap': date_overlap,
            'overall_confidence': confidence,
            'match_method': match_method,
            'fjc_record': fjc_record.to_dict()
        }
    
    def _validate_court(self, fjc_record: pd.Series, case_court_name: str) -> bool:
        """
        Validate that judge served in the case's court
        
        Args:
            fjc_record: FJC judge record
            case_court_name: Court name from case
            
        Returns:
            True if court matches
        """
        if not case_court_name:
            return False
        
        # Check all appointment courts
        for i in range(1, 7):
            court_col = f'Court Name ({i})'
            if court_col in fjc_record and pd.notna(fjc_record[court_col]):
                fjc_court = str(fjc_record[court_col]).lower()
                case_court = case_court_name.lower()
                
                # Fuzzy match court names
                if fjc_court in case_court or case_court in fjc_court:
                    return True
                
                # Check for abbreviations
                similarity = NameMatcher.calculate_name_similarity(fjc_court, case_court)
                if similarity > 0.7:
                    return True
        
        return False
    
    def _validate_date(self, fjc_record: pd.Series, case_decision_date: str) -> bool:
        """
        Validate that judge was in office when case was decided
        
        Args:
            fjc_record: FJC judge record
            case_decision_date: Decision date string (YYYY-MM-DD or YYYY-MM)
            
        Returns:
            True if date overlaps with service period
        """
        try:
            # Parse decision date
            if isinstance(case_decision_date, str):
                if len(case_decision_date) == 7:  # YYYY-MM format
                    decision_date = datetime.strptime(case_decision_date, '%Y-%m').date()
                else:  # YYYY-MM-DD format
                    decision_date = datetime.strptime(case_decision_date, '%Y-%m-%d').date()
            else:
                decision_date = case_decision_date
            
            # Check each appointment period
            for i in range(1, 7):
                commission_col = f'Commission Date ({i})'
                termination_col = f'Termination Date ({i})'
                
                if commission_col not in fjc_record:
                    continue
                
                commission_date = fjc_record.get(commission_col)
                termination_date = fjc_record.get(termination_col)
                
                # Parse commission date
                if pd.notna(commission_date):
                    try:
                        if isinstance(commission_date, str):
                            start_date = datetime.strptime(commission_date, '%Y-%m-%d').date()
                        else:
                            start_date = commission_date
                    except:
                        continue
                    
                    # Parse termination date
                    end_date = None
                    if pd.notna(termination_date):
                        try:
                            if isinstance(termination_date, str):
                                end_date = datetime.strptime(termination_date, '%Y-%m-%d').date()
                            else:
                                end_date = termination_date
                        except:
                            pass
                    
                    # Check if decision date falls within service period
                    if start_date <= decision_date:
                        if end_date is None or decision_date <= end_date:
                            return True
            
            return False
            
        except Exception as e:
            logger.debug(f"Date validation failed: {e}")
            return False
    
    def _calculate_confidence(
        self,
        name_similarity: float,
        court_match: bool,
        date_overlap: bool,
        require_court_match: bool = False
    ) -> float:
        """
        Calculate overall match confidence score
        
        Args:
            name_similarity: Name similarity score (0.0-1.0)
            court_match: Whether courts match
            date_overlap: Whether dates overlap
            require_court_match: If False, don't penalize for court mismatch
            
        Returns:
            Confidence score (0.0-1.0)
        """
        # Base confidence from name similarity
        if require_court_match:
            # Original weighting: name 70%, court 15%, date 15%
            confidence = name_similarity * 0.7
            if court_match:
                confidence += 0.15
            if date_overlap:
                confidence += 0.15
        else:
            # When court matching is disabled: name 80%, date 20%
            confidence = name_similarity * 0.8
            if date_overlap:
                confidence += 0.20
        
        # Cap at 1.0
        return min(confidence, 1.0)
    
    def batch_match_judges(
        self,
        judges_to_match: List[Dict],
        match_threshold: float = None
    ) -> List[Dict]:
        """
        Match multiple judges in batch
        
        Args:
            judges_to_match: List of judge dictionaries with 'name', 'court', 'date'
            match_threshold: Minimum similarity threshold
            
        Returns:
            List of match results
        """
        results = []
        
        for judge_info in judges_to_match:
            match_result = self.match_judge(
                caselaw_judge_name=judge_info.get('name', ''),
                case_court_name=judge_info.get('court'),
                case_decision_date=judge_info.get('date'),
                match_threshold=match_threshold
            )
            
            if match_result:
                match_result['original_info'] = judge_info
                results.append(match_result)
        
        logger.info(f"Matched {len(results)}/{len(judges_to_match)} judges")
        return results
    
    def get_match_statistics(self, matches: List[Dict]) -> Dict:
        """
        Get statistics on match quality
        
        Args:
            matches: List of match results
            
        Returns:
            Dictionary with statistics
        """
        if not matches:
            return {'total': 0}
        
        high_confidence = sum(1 for m in matches if m['overall_confidence'] >= settings.HIGH_CONFIDENCE_THRESHOLD)
        medium_confidence = sum(1 for m in matches if settings.MEDIUM_CONFIDENCE_THRESHOLD <= m['overall_confidence'] < settings.HIGH_CONFIDENCE_THRESHOLD)
        low_confidence = sum(1 for m in matches if m['overall_confidence'] < settings.MEDIUM_CONFIDENCE_THRESHOLD)
        
        exact_matches = sum(1 for m in matches if m['match_method'] == 'exact')
        court_matches = sum(1 for m in matches if m.get('court_match', False))
        date_matches = sum(1 for m in matches if m.get('date_overlap', False))
        
        return {
            'total': len(matches),
            'high_confidence': high_confidence,
            'medium_confidence': medium_confidence,
            'low_confidence': low_confidence,
            'exact_matches': exact_matches,
            'court_matches': court_matches,
            'date_matches': date_matches,
            'avg_confidence': sum(m['overall_confidence'] for m in matches) / len(matches)
        }
