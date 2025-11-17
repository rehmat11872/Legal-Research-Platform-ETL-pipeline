"""
Data extractors for JSON and CSV files
"""
import json
import pandas as pd
from pathlib import Path
from typing import Dict, List, Optional, Generator
from loguru import logger
import re

from config.settings import settings


class CaselawExtractor:
    """Extract data from case.law JSON files"""
    
    @staticmethod
    def extract_judges_from_case(case_data: Dict) -> List[Dict]:
        """
        Extract judge information from case JSON
        
        Args:
            case_data: Case JSON data
            
        Returns:
            List of judge dictionaries
        """
        judges = []
        
        # Extract from casebody.judges field
        if 'casebody' in case_data and 'judges' in case_data['casebody']:
            judges_text = case_data['casebody']['judges']
            if isinstance(judges_text, list):
                for judge_text in judges_text:
                    # Parse judge names from text like "Warren, C. J., and Knowles, J., concurred"
                    names = CaselawExtractor._parse_judge_names(judge_text)
                    judges.extend([{'name': name, 'role': 'panel'} for name in names])
        
        # Extract opinion authors
        if 'casebody' in case_data and 'opinions' in case_data['casebody']:
            for opinion in case_data['casebody']['opinions']:
                if 'author' in opinion and opinion['author']:
                    author_name = opinion['author']
                    # Parse author name (e.g., "Anders, O. J." -> "Anders")
                    author_names = CaselawExtractor._parse_judge_names(author_name)
                    if author_names:
                        # Use the first parsed name (usually the last name)
                        judges.append({
                            'name': author_names[0],
                            'role': 'author',
                            'opinion_type': opinion.get('type', 'majority')
                        })
                    else:
                        # Fallback: use original if parsing fails
                        judges.append({
                            'name': author_name,
                            'role': 'author',
                            'opinion_type': opinion.get('type', 'majority')
                        })
        
        return judges
    
    @staticmethod
    def _parse_judge_names(judge_text: str) -> List[str]:
        """
        Parse individual judge names from text
        
        Examples:
            "Warren, C. J., and Knowles, J., concurred" -> ["Warren", "Knowles"]
            "Hoyt, Scott and Stiles, JJ., concur." -> ["Hoyt", "Scott", "Stiles"]
            "Anders, O. J." -> ["Anders"]
            "Dunbar, J., not sitting." -> ["Dunbar"]
        
        Args:
            judge_text: Raw text containing judge names
            
        Returns:
            List of judge names
        """
        if not judge_text:
            return []
        
        # Remove common action words and phrases
        clean_text = re.sub(
            r'\b(concurred?|dissented?|participated?|sitting|not sitting|delivered|wrote)\b',
            '',
            judge_text,
            flags=re.IGNORECASE
        )
        
        # Remove titles and suffixes (C. J., J., JJ., O. J., etc.)
        clean_text = re.sub(r'\b(C\.? ?J\.|O\.? ?J\.|JJ?\.)\b', '', clean_text, flags=re.IGNORECASE)
        
        # Remove "the opinion of the court was delivered by" type phrases
        clean_text = re.sub(r'the opinion of the court was delivered by', '', clean_text, flags=re.IGNORECASE)
        
        # Split by 'and' and commas, but be careful with patterns like "Hoyt, Scott and Stiles"
        # Pattern: "Last1, Last2 and Last3" or "Last1 and Last2"
        parts = re.split(r'\s+and\s+|,\s*(?=[A-Z])', clean_text)
        
        names = []
        for part in parts:
            part = part.strip()
            if not part:
                continue
            
            # Remove any remaining punctuation except hyphens
            part = re.sub(r'[^\w\s-]', '', part)
            
            # Get the first word (last name)
            words = part.split()
            if words:
                name = words[0].strip()
                # Filter out common non-name words and abbreviations
                invalid_words = ['the', 'was', 'by', 'not', 'concur', 'dissent', 'participate', 
                               'jj', 'jj.', 'j', 'j.', 'cj', 'cj.', 'oj', 'oj.']
                if (name and 
                    len(name) > 1 and 
                    name.lower() not in invalid_words and
                    not name.lower().endswith('.')):  # Skip abbreviations ending with period
                    names.append(name)
        
        return names
    
    @staticmethod
    def extract_citations(case_data: Dict) -> List[Dict]:
        """
        Extract citations from case
        
        Args:
            case_data: Case JSON data
            
        Returns:
            List of citation dictionaries
        """
        citations = []
        
        if 'cites_to' in case_data:
            for cite in case_data['cites_to']:
                citation = {
                    'cite_string': cite.get('cite', ''),
                    'category': cite.get('category', ''),
                    'reporter': cite.get('reporter', ''),
                    'weight': cite.get('weight', 1),
                    'opinion_index': cite.get('opinion_index', -1),
                    'case_ids': cite.get('case_ids', []),
                }
                
                # Extract pin cites if present
                if 'pin_cites' in cite:
                    citation['pin_cites'] = cite['pin_cites']
                
                citations.append(citation)
        
        return citations
    
    @staticmethod
    def extract_case_metadata(case_data: Dict) -> Dict:
        """
        Extract core case metadata
        
        Args:
            case_data: Case JSON data
            
        Returns:
            Dictionary with case metadata
        """
        metadata = {
            'caselaw_id': case_data.get('id'),
            'case_name': case_data.get('name', ''),
            'name_abbreviation': case_data.get('name_abbreviation', ''),
            'docket_number': case_data.get('docket_number', ''),
            'decision_date': case_data.get('decision_date', ''),
            'first_page': case_data.get('first_page'),
            'last_page': case_data.get('last_page'),
        }
        
        # Extract court information
        if 'court' in case_data:
            metadata.update({
                'court_id': case_data['court'].get('id'),
                'court_name': case_data['court'].get('name', ''),
                'court_abbreviation': case_data['court'].get('name_abbreviation', ''),
            })
        
        # Extract jurisdiction
        if 'jurisdiction' in case_data:
            metadata.update({
                'jurisdiction_id': case_data['jurisdiction'].get('id'),
                'jurisdiction_name': case_data['jurisdiction'].get('name_long', ''),
            })
        
        # Extract official citation
        if 'citations' in case_data:
            for cite in case_data['citations']:
                if cite.get('type') == 'official':
                    metadata['official_citation'] = cite.get('cite', '')
                    break
        
        # Extract analysis data
        if 'analysis' in case_data:
            analysis = case_data['analysis']
            metadata.update({
                'word_count': analysis.get('word_count'),
                'char_count': analysis.get('char_count'),
                'ocr_confidence': analysis.get('ocr_confidence'),
                'pagerank_raw': analysis.get('pagerank', {}).get('raw'),
                'pagerank_percentile': analysis.get('pagerank', {}).get('percentile'),
            })
        
        # Extract provenance
        if 'provenance' in case_data:
            prov = case_data['provenance']
            metadata.update({
                'data_source': prov.get('source', ''),
                'source_batch': prov.get('batch', ''),
                'date_added': prov.get('date_added', ''),
            })
        
        metadata['last_updated'] = case_data.get('last_updated', '')
        
        return metadata
    
    @staticmethod
    def extract_case_text(case_data: Dict) -> Dict:
        """
        Extract full case text and opinions
        
        Args:
            case_data: Case JSON data
            
        Returns:
            Dictionary with text content
        """
        text_data = {
            'full_text': '',
            'head_matter': '',
            'opinions': []
        }
        
        if 'casebody' not in case_data:
            return text_data
        
        casebody = case_data['casebody']
        
        # Extract head matter
        text_data['head_matter'] = casebody.get('head_matter', '')
        
        # Extract opinions
        if 'opinions' in casebody:
            for opinion in casebody['opinions']:
                text_data['opinions'].append({
                    'type': opinion.get('type', 'majority'),
                    'author': opinion.get('author', ''),
                    'text': opinion.get('text', '')
                })
                
                # Accumulate full text
                if opinion.get('text'):
                    text_data['full_text'] += opinion['text'] + '\n\n'
        
        return text_data
    
    @staticmethod
    def extract_all_from_case(case_data: Dict) -> Dict:
        """
        Extract all information from case
        
        Args:
            case_data: Case JSON data
            
        Returns:
            Comprehensive case dictionary
        """
        return {
            'metadata': CaselawExtractor.extract_case_metadata(case_data),
            'text': CaselawExtractor.extract_case_text(case_data),
            'judges': CaselawExtractor.extract_judges_from_case(case_data),
            'citations': CaselawExtractor.extract_citations(case_data),
        }
    
    @staticmethod
    def load_cases_from_directory(directory: Path) -> Generator[Dict, None, None]:
        """
        Load all case JSON files from directory
        
        Args:
            directory: Directory containing JSON files (e.g., caselaw/wash/1/cases/)
            
        Yields:
            Case data dictionaries
        """
        # Look for JSON files in cases subdirectories
        # Structure: jurisdiction/volume/cases/*.json
        json_files = []
        
        # Check if we're in a cases directory
        if directory.name == 'cases':
            json_files = list(directory.glob('*.json'))
        else:
            # Look for cases subdirectories
            cases_dirs = list(directory.glob('**/cases'))
            for cases_dir in cases_dirs:
                json_files.extend(list(cases_dir.glob('*.json')))
            
            # Also check for direct JSON files
            if not json_files:
                json_files = list(directory.glob('**/*.json'))
        
        logger.info(f"Found {len(json_files)} JSON files in {directory}")
        
        for json_file in json_files:
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    case_data = json.load(f)
                    yield CaselawExtractor.extract_all_from_case(case_data)
            except Exception as e:
                logger.error(f"Failed to load {json_file}: {e}")


class FJCExtractor:
    """Extract data from FJC CSV files"""
    
    @staticmethod
    def load_judges_csv(csv_path: Path = None) -> pd.DataFrame:
        """
        Load judges CSV into DataFrame
        
        Args:
            csv_path: Path to CSV file (defaults to judges.csv in data_sources)
            
        Returns:
            DataFrame with judge data
        """
        if csv_path is None:
            csv_path = settings.BASE_DIR / "data_sources" / "judges.csv"
        
        try:
            df = pd.read_csv(csv_path, encoding='utf-8', low_memory=False)
            logger.info(f"Loaded {len(df)} judges from {csv_path}")
            return df
        except Exception as e:
            logger.error(f"Failed to load CSV: {e}")
            raise
    
    @staticmethod
    def extract_judge_record(row: pd.Series) -> Dict:
        """
        Extract judge record from CSV row
        
        Args:
            row: Pandas Series representing one judge
            
        Returns:
            Dictionary with judge information
        """
        judge = {
            'jid': row.get('jid', ''),
            'first_name': row.get('First Name', ''),
            'last_name': row.get('Last Name', ''),
            'middle_name': row.get('Middle Name', ''),
            'suffix': row.get('Suffix', ''),
            'birth_month': row.get('Birth Month'),
            'birth_day': row.get('Birth Day'),
            'birth_year': row.get('Birth Year'),
            'birth_city': row.get('Birth City', ''),
            'birth_state': row.get('Birth State', ''),
            'death_month': row.get('Death Month'),
            'death_day': row.get('Death Day'),
            'death_year': row.get('Death Year'),
            'death_city': row.get('Death City', ''),
            'death_state': row.get('Death State', ''),
            'gender': row.get('Gender', ''),
            'race_ethnicity': row.get('Race or Ethnicity', ''),
            'professional_career': row.get('Professional Career', ''),
        }
        
        return judge
    
    @staticmethod
    def extract_education_records(row: pd.Series) -> List[Dict]:
        """
        Extract education records from CSV row
        
        Args:
            row: Pandas Series
            
        Returns:
            List of education dictionaries
        """
        education = []
        
        # FJC CSV has education in columns like "School (1)", "Degree (1)", "Degree Year (1)"
        for i in range(1, 6):  # Up to 5 education records
            school = row.get(f'School ({i})', '')
            degree = row.get(f'Degree ({i})', '')
            degree_year = row.get(f'Degree Year ({i})')
            
            if school or degree:
                education.append({
                    'school_name': school,
                    'degree': degree,
                    'degree_year': degree_year,
                    'education_order': i
                })
        
        return education
    
    @staticmethod
    def extract_appointment_records(row: pd.Series) -> List[Dict]:
        """
        Extract appointment records from CSV row
        
        Args:
            row: Pandas Series
            
        Returns:
            List of appointment dictionaries
        """
        appointments = []
        
        # FJC CSV has appointments in columns like "Court Name (1)", etc.
        for i in range(1, 7):  # Up to 6 appointment records
            court_type = row.get(f'Court Type ({i})', '')
            court_name = row.get(f'Court Name ({i})', '')
            
            if not court_name:
                continue
            
            appointment = {
                'court_type': court_type,
                'court_name': court_name,
                'appointment_title': row.get(f'Appointment Title ({i})', ''),
                'appointing_president': row.get(f'Appointing President ({i})', ''),
                'president_party': row.get(f'Party of Appointing President ({i})', ''),
                'reappointing_president': row.get(f'Reappointing President ({i})', ''),
                'reappointing_party': row.get(f'Party of Reappointing President ({i})', ''),
                'aba_rating': row.get(f'ABA Rating ({i})', ''),
                'seat_id': row.get(f'Seat ID ({i})', ''),
                'nomination_date': row.get(f'Nomination Date ({i})'),
                'confirmation_date': row.get(f'Confirmation Date ({i})'),
                'commission_date': row.get(f'Commission Date ({i})'),
                'chief_judge_start': row.get(f'Service as Chief Judge, Begin ({i})'),
                'chief_judge_end': row.get(f'Service as Chief Judge, End ({i})'),
                'senior_status_date': row.get(f'Senior Status Date ({i})'),
                'termination_reason': row.get(f'Termination ({i})', ''),
                'termination_date': row.get(f'Termination Date ({i})'),
                'appointment_order': i
            }
            
            appointments.append(appointment)
        
        return appointments
    
    @staticmethod
    def extract_all_from_judge(row: pd.Series) -> Dict:
        """
        Extract all information from judge CSV row
        
        Args:
            row: Pandas Series
            
        Returns:
            Comprehensive judge dictionary
        """
        return {
            'judge': FJCExtractor.extract_judge_record(row),
            'education': FJCExtractor.extract_education_records(row),
            'appointments': FJCExtractor.extract_appointment_records(row),
        }