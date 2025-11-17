"""
Fuzzy name matching utilities for judge identification
"""
from typing import Dict, List, Tuple, Optional
from fuzzywuzzy import fuzz
from unidecode import unidecode
import re
from loguru import logger


class NameMatcher:
    """Advanced name matching for judge identification"""
    
    # Common honorifics and titles to remove
    HONORIFICS = [
        'hon.', 'hon', 'honorable', 'judge', 'justice', 'chief', 'associate',
        'j.', 'jj.', 'c.j.', 'c. j.', 'jr.', 'sr.', 'ii', 'iii', 'iv',
        'mr.', 'mrs.', 'ms.', 'dr.', 'prof.', 'professor'
    ]
    
    # Common suffixes
    SUFFIXES = ['jr', 'sr', 'ii', 'iii', 'iv', 'v', 'esq']
    
    @staticmethod
    def normalize_name(name: str) -> str:
        """
        Normalize name for matching
        
        Args:
            name: Raw name string
            
        Returns:
            Normalized name
        """
        if not name:
            return ""
        
        # Convert to lowercase
        name = name.lower().strip()
        
        # Remove unicode accents
        name = unidecode(name)
        
        # Remove honorifics and titles
        for honorific in NameMatcher.HONORIFICS:
            name = re.sub(rf'\b{re.escape(honorific)}\b', '', name, flags=re.IGNORECASE)
        
        # Remove punctuation except hyphens and apostrophes
        name = re.sub(r'[^\w\s\'-]', '', name)
        
        # Remove extra whitespace
        name = ' '.join(name.split())
        
        return name
    
    @staticmethod
    def extract_name_parts(name: str) -> Dict[str, str]:
        """
        Extract first, middle, last name, and suffix
        
        Args:
            name: Full name string (can be just last name or full name)
            
        Returns:
            Dictionary with name parts
        """
        normalized = NameMatcher.normalize_name(name)
        parts = normalized.split()
        
        result = {
            'first': '',
            'middle': '',
            'last': '',
            'suffix': ''
        }
        
        if not parts:
            return result
        
        # Check for suffix at end
        if parts[-1] in NameMatcher.SUFFIXES:
            result['suffix'] = parts.pop()
        
        # Handle comma-separated names like "Smith, John" or "Smith, John A."
        if ',' in normalized:
            comma_parts = normalized.split(',')
            if len(comma_parts) >= 2:
                result['last'] = comma_parts[0].strip()
                remaining = ' '.join(comma_parts[1:]).strip().split()
                if remaining:
                    result['first'] = remaining[0]
                    if len(remaining) > 1:
                        result['middle'] = ' '.join(remaining[1:])
                return result
        
        # Assign name parts (standard order: first middle last)
        if len(parts) == 1:
            # Could be last name only or first name only - assume last name
            result['last'] = parts[0]
        elif len(parts) == 2:
            result['first'] = parts[0]
            result['last'] = parts[1]
        elif len(parts) >= 3:
            result['first'] = parts[0]
            result['middle'] = ' '.join(parts[1:-1])
            result['last'] = parts[-1]
        
        return result
    
    @staticmethod
    def calculate_name_similarity(name1: str, name2: str, method: str = 'token_sort') -> float:
        """
        Calculate similarity score between two names
        
        Args:
            name1: First name
            name2: Second name
            method: Matching method ('simple', 'partial', 'token_sort', 'token_set')
            
        Returns:
            Similarity score (0.0 to 1.0)
        """
        # Normalize both names
        norm1 = NameMatcher.normalize_name(name1)
        norm2 = NameMatcher.normalize_name(name2)
        
        if not norm1 or not norm2:
            return 0.0
        
        # Choose matching method
        if method == 'simple':
            score = fuzz.ratio(norm1, norm2)
        elif method == 'partial':
            score = fuzz.partial_ratio(norm1, norm2)
        elif method == 'token_sort':
            score = fuzz.token_sort_ratio(norm1, norm2)
        elif method == 'token_set':
            score = fuzz.token_set_ratio(norm1, norm2)
        else:
            score = fuzz.token_sort_ratio(norm1, norm2)
        
        return score / 100.0
    
    @staticmethod
    def match_name_components(name1_parts: Dict[str, str], name2_parts: Dict[str, str]) -> Dict[str, float]:
        """
        Match individual name components
        
        Args:
            name1_parts: Name parts dictionary
            name2_parts: Name parts dictionary
            
        Returns:
            Dictionary with component similarity scores
        """
        scores = {}
        
        # Match last names (most important) - this is critical
        if name1_parts['last'] and name2_parts['last']:
            scores['last'] = NameMatcher.calculate_name_similarity(
                name1_parts['last'],
                name2_parts['last'],
                method='simple'
            )
        else:
            scores['last'] = 0.0
        
        # Match first names (if both present)
        if name1_parts['first'] and name2_parts['first']:
            scores['first'] = NameMatcher.calculate_name_similarity(
                name1_parts['first'], 
                name2_parts['first'],
                method='simple'
            )
        elif name1_parts['last'] and name2_parts['last']:
            # If we only have last names, don't penalize for missing first name
            # This allows matching "Smith" with "John Smith"
            scores['first'] = 0.7  # Partial credit for last name match without first
        else:
            scores['first'] = 0.0
        
        # Match middle names/initials
        if name1_parts['middle'] and name2_parts['middle']:
            scores['middle'] = NameMatcher.calculate_name_similarity(
                name1_parts['middle'],
                name2_parts['middle'],
                method='simple'
            )
        else:
            scores['middle'] = 0.5  # Neutral if missing
        
        return scores
    
    @staticmethod
    def compute_overall_score(component_scores: Dict[str, float]) -> float:
        """
        Compute weighted overall match score
        
        Args:
            component_scores: Individual component scores
            
        Returns:
            Overall similarity score (0.0 to 1.0)
        """
        # If we have a strong last name match, that's most important
        last_score = component_scores.get('last', 0.0)
        first_score = component_scores.get('first', 0.0)
        middle_score = component_scores.get('middle', 0.5)
        
        # If last name matches well and first name is missing/partial, still give good score
        if last_score >= 0.9:
            # Strong last name match - weight it heavily
            if first_score > 0.5:
                # Both first and last match
                overall = last_score * 0.7 + first_score * 0.3
            else:
                # Only last name match (common when case only has last name)
                overall = last_score * 0.85 + middle_score * 0.15
        else:
            # Standard weighted average
            weights = {
                'first': 0.3,
                'last': 0.6,
                'middle': 0.1
            }
            overall = sum(
                component_scores.get(component, 0.0) * weight
                for component, weight in weights.items()
            )
        
        return overall
    
    @staticmethod
    def find_best_match(
        target_name: str,
        candidate_names: List[Tuple[int, str]],
        threshold: float = 0.8
    ) -> Optional[Tuple[int, str, float]]:
        """
        Find best matching name from candidates
        
        Args:
            target_name: Name to match
            candidate_names: List of (id, name) tuples
            threshold: Minimum similarity threshold
            
        Returns:
            Tuple of (id, name, score) for best match, or None
        """
        best_match = None
        best_score = 0.0
        
        target_parts = NameMatcher.extract_name_parts(target_name)
        
        for candidate_id, candidate_name in candidate_names:
            candidate_parts = NameMatcher.extract_name_parts(candidate_name)
            
            # Calculate component scores
            component_scores = NameMatcher.match_name_components(target_parts, candidate_parts)
            
            # Compute overall score
            overall_score = NameMatcher.compute_overall_score(component_scores)
            
            # Update best match if better
            if overall_score > best_score and overall_score >= threshold:
                best_score = overall_score
                best_match = (candidate_id, candidate_name, overall_score)
        
        return best_match
    
    @staticmethod
    def batch_match_names(
        target_names: List[str],
        candidate_pool: List[Tuple[int, str]],
        threshold: float = 0.8
    ) -> Dict[str, Optional[Tuple[int, str, float]]]:
        """
        Batch match multiple names
        
        Args:
            target_names: List of names to match
            candidate_pool: Pool of (id, name) candidates
            threshold: Minimum similarity threshold
            
        Returns:
            Dictionary mapping target names to best matches
        """
        results = {}
        
        for target_name in target_names:
            match = NameMatcher.find_best_match(
                target_name,
                candidate_pool,
                threshold
            )
            results[target_name] = match
        
        return results


# Test functions
def test_name_matcher():
    """Test name matching functions"""
    test_cases = [
        ("Hon. John A. Smith, J.", "John Smith"),
        ("Warren, C. J.", "Warren"),
        ("Knowles, J., concurred", "Knowles"),
        ("Justice Ruth Bader Ginsburg", "Ruth Ginsburg"),
    ]
    
    print("Name Matching Tests:")
    print("=" * 60)
    
    for name1, name2 in test_cases:
        norm1 = NameMatcher.normalize_name(name1)
        norm2 = NameMatcher.normalize_name(name2)
        similarity = NameMatcher.calculate_name_similarity(name1, name2)
        
        print(f"\nOriginal 1: {name1}")
        print(f"Original 2: {name2}")
        print(f"Normalized 1: {norm1}")
        print(f"Normalized 2: {norm2}")
        print(f"Similarity: {similarity:.2%}")


if __name__ == "__main__":
    test_name_matcher()