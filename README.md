# Legal Research Platform - ETL Pipeline

A data pipeline that extracts case data from case.law JSON files, matches judges with FJC (Federal Judicial Center) data from `judges.csv`, and outputs matched case-judge records to CSV.

## 🎯 Overview

This pipeline:
1. **Downloads** JSON case files from case.law (optional - if you already have JSON files, skip this step)
2. **Extracts** case data and judge names from JSON files
3. **Matches** judges from cases with FJC judge data using 3-level validation
4. **Outputs** final CSV with all matched case-judge records

## 📊 How It Works

```
┌─────────────────────┐         ┌──────────────────┐
│  Case.law JSON      │         │  judges.csv      │
│  (data/raw/caselaw/ │         │  (FJC data)      │
│   wash/1/cases/*.json)│        │                  │
└──────────┬──────────┘         └────────┬─────────┘
           │                              │
           │  Extract                     │  Load
           │  • Case info                 │  • Judge names
           │  • Judge names               │  • Court history
           │  • Court, dates             │  • Dates
           │                              │
           └──────────┬───────────────────┘
                      │
                      ▼
           ┌──────────────────────┐
           │   Judge Matcher      │
           │  3-Level Validation: │
           │  1. Name similarity  │
           │  2. Court alignment  │
           │  3. Date overlap     │
           └──────────┬───────────┘
                      │
                      ▼
           ┌──────────────────────┐
           │   final_results.csv  │
           │  Matched records     │
           └──────────────────────┘
```

## 🚀 Quick Start

### Prerequisites

1. **Python 3.8+**
2. **Virtual environment** (recommended)
3. **judges.csv** file in `data_sources/` directory (already included)

### Installation

```bash
# Activate virtual environment
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## ⚡ Quick Reference Commands

### If You Already Have JSON Files

If JSON files exist in `data/raw/caselaw/wash/1/cases/`:

```bash
# Process and create CSV
python main.py --process-cases --jurisdiction wash --output-csv final_results.csv
```

### Download One Volume Then Process

```bash
# Step 1: Download volume 1
python main.py --download --jurisdiction wash --limit 1

# Step 2: Process and create CSV
python main.py --process-cases --jurisdiction wash --output-csv final_results.csv
```

### Download All Volumes Then Process

```bash
# Step 1: Download all volumes
python main.py --download --jurisdiction wash --limit 0

# Step 2: Process and create CSV
python main.py --process-cases --jurisdiction wash --output-csv final_results.csv
```

### Download All Volumes for Multiple Jurisdictions

```bash
# Download all volumes for each jurisdiction
python main.py --download --jurisdiction wash --limit 0
python main.py --download --jurisdiction mont --limit 0
python main.py --download --jurisdiction cal --limit 0
python main.py --download --jurisdiction us --limit 0

# Then process each
python main.py --process-cases --jurisdiction wash --output-csv wash_results.csv
python main.py --process-cases --jurisdiction mont --output-csv mont_results.csv
python main.py --process-cases --jurisdiction cal --output-csv cal_results.csv
python main.py --process-cases --jurisdiction us --output-csv us_results.csv
```

## 📥 Step 1: Download Case Data (Optional)

**Note:** If you already have JSON files in `data/raw/caselaw/wash/1/cases/`, you can skip this step and go directly to Step 2.

### Download One Volume (For Testing)

```bash
python main.py --download --jurisdiction wash --limit 1
```

This downloads volume 1 and saves JSON files to:
```
data/raw/caselaw/wash/1/cases/*.json
```

### Download All Volumes for One Jurisdiction

```bash
# Download all volumes for Washington
python main.py --download --jurisdiction wash --limit 0

# Or use --force flag
python main.py --download --jurisdiction wash --force
```

### Download All Volumes for Multiple Jurisdictions

```bash
# Download all volumes for Washington
python main.py --download --jurisdiction wash --limit 0

# Download all volumes for Montana
python main.py --download --jurisdiction mont --limit 0

# Download all volumes for California
python main.py --download --jurisdiction cal --limit 0

# Download all volumes for US Supreme Court
python main.py --download --jurisdiction us --limit 0
```

**What happens:**
- Connects to `https://static.case.law/<jurisdiction>/`
- Finds all available volumes (can be 100-200+ per jurisdiction)
- Downloads JSON files from each volume's `cases/` directory
- Saves to: `data/raw/caselaw/<jurisdiction>/<volume>/cases/*.json`

**Note:** Downloading all volumes can take hours depending on the number of volumes and cases.

### Download Specific Number of Volumes

```bash
# Download first 5 volumes
python main.py --download --jurisdiction wash --limit 5

# Download first 10 volumes
python main.py --download --jurisdiction wash --limit 10
```

## 🔄 Step 2: Process Cases and Generate Final CSV

After you have JSON files (either downloaded or already existing), process them to match with judges:

```bash
python main.py --process-cases --jurisdiction wash --output-csv final_results.csv
```

**What happens:**
1. Loads judges from `data_sources/judges.csv`
2. Reads JSON files from `data/raw/caselaw/wash/*/cases/*.json`
3. Extracts case data (name, citation, dates, court, judges)
4. Matches judges using 3-level validation:
   - **Name similarity** (fuzzy matching)
   - **Court alignment** (judge served in case's court)
   - **Date overlap** (judge was in office when case decided)
5. Calculates confidence scores
6. Creates CSV with all matched records

**Output:** `final_results.csv` (or custom filename if specified)

## 📋 Complete Workflow Examples

### Example 1: Download One Volume and Process

```bash
# Step 1: Download volume 1
python main.py --download --jurisdiction wash --limit 1

# Step 2: Process and create CSV
python main.py --process-cases --jurisdiction wash --output-csv results.csv
```

### Example 2: Process Existing JSON Files

If you already have JSON files in `data/raw/caselaw/wash/1/cases/`:

```bash
# Just process (no download needed)
python main.py --process-cases --jurisdiction wash --output-csv final_results.csv
```

### Example 3: Full Pipeline (Download + Process)

```bash
# Download all volumes and process in one command
python main.py --full --jurisdiction wash --limit 0 --output-csv final_results.csv
```

## 📁 File Structure

```
Legal Research Platform ETL pipeline/
├── main.py                      # Main entry point
├── config/
│   └── settings.py              # Configuration
├── data_sources/
│   ├── caselaw_downloader.py    # Download JSON from case.law
│   └── judges.csv               # FJC judge data (required)
├── data/
│   ├── raw/
│   │   └── caselaw/
│   │       └── wash/            # Downloaded JSON files
│   │           └── 1/
│   │               └── cases/
│   │                   ├── 0001-01.json
│   │                   ├── 0004-01.json
│   │                   └── ...
│   └── processed/
│       └── matched_cases_*.csv  # Final output (if no custom path)
├── etl/
│   ├── extractors.py            # Extract from JSON/CSV
│   ├── matchers.py              # Match judges (3-level validation)
│   └── csv_writer.py            # Write final CSV
└── utils/
    └── name_matcher.py          # Fuzzy name matching
```

## 🔍 Judge Matching Process

### 3-Level Validation System

1. **Name Similarity (70% weight)**
   - Uses fuzzy matching to find similar names
   - Handles variations: "John A. Smith" vs "John Smith"
   - Threshold: 0.85 (configurable in `config/settings.py`)

2. **Court Alignment (15% weight)**
   - Validates judge served in the case's court
   - Checks appointment records in judges.csv
   - Example: Case from "Washington Supreme Court" → checks if judge served there

3. **Date Overlap (15% weight)**
   - Validates decision date falls within judge's service period
   - Compares case decision date with judge's commission/termination dates
   - Example: Case decided 2020-05-10 → judge must have been in office then

### Match Confidence Levels

- **High (0.95+)**: Exact name + court + date match
- **Medium (0.80-0.95)**: Strong name match + one validation
- **Low (0.60-0.80)**: Name match only, may need review

## 📊 Output CSV Structure

The final CSV contains one row per case-judge match with:

### Case Information
- `case_id`, `case_name`, `name_abbreviation`
- `official_citation`, `docket_number`
- `decision_date`, `first_page`, `last_page`
- `court_name`, `court_abbreviation`, `jurisdiction_name`

### Judge Information (from FJC)
- `judge_jid`, `judge_first_name`, `judge_last_name`
- `judge_birth_year`, `judge_birth_city`, `judge_birth_state`
- `judge_school_1`, `judge_degree_1`, `judge_degree_year_1`
- `judge_court_name_1`, `judge_appointing_president_1`
- `judge_commission_date_1`, `judge_termination_date_1`

### Matching Information
- `match_method` - How match was made (exact, fuzzy, etc.)
- `name_similarity` - Name match score (0.0-1.0)
- `court_match` - True if court matches
- `date_overlap` - True if dates overlap
- `overall_confidence` - Overall match confidence (0.0-1.0)

### Case Text
- `head_matter` - Case summary (truncated to 1000 chars)
- `word_count`, `char_count`
- `pagerank_percentile`, `ocr_confidence`

## 🎛️ Available Commands

### Download Commands

```bash
# Download first volume (default)
python main.py --download --jurisdiction wash

# Download specific number of volumes
python main.py --download --jurisdiction wash --limit 5

# Download ALL volumes
python main.py --download --jurisdiction wash --limit 0

# Force re-download all volumes
python main.py --download --jurisdiction wash --force
```

### Process Commands

```bash
# Process cases and create CSV
python main.py --process-cases --jurisdiction wash --output-csv results.csv

# Process with auto-generated filename
python main.py --process-cases --jurisdiction wash
# Creates: data/processed/matched_cases_TIMESTAMP.csv
```

### Full Pipeline

```bash
# Download and process in one command
python main.py --full --jurisdiction wash --output-csv results.csv

# Full pipeline with all volumes
python main.py --full --jurisdiction wash --limit 0 --output-csv results.csv
```

## 🌍 Jurisdiction Codes & Downloading Multiple Jurisdictions

Common jurisdiction codes:
- `wash` - Washington
- `mont` - Montana
- `cal` - California
- `ny` - New York
- `us` - US Supreme Court

Find more at: https://case.law/caselaw/

### Download All Volumes for Multiple Jurisdictions

```bash
# Download all volumes for Washington
python main.py --download --jurisdiction wash --limit 0

# Download all volumes for Montana
python main.py --download --jurisdiction mont --limit 0

# Download all volumes for California
python main.py --download --jurisdiction cal --limit 0

# Download all volumes for US Supreme Court
python main.py --download --jurisdiction us --limit 0
```

**Note:** Downloading all volumes can take a long time (hours) depending on the number of volumes. Each jurisdiction may have 100-200+ volumes.

## ⚙️ Configuration

Edit `config/settings.py` to adjust:

```python
# Judge matching thresholds
FUZZY_MATCH_THRESHOLD: float = 0.75      # Minimum name similarity
HIGH_CONFIDENCE_THRESHOLD: float = 0.95   # High confidence match
MEDIUM_CONFIDENCE_THRESHOLD: float = 0.80 # Medium confidence match
REQUIRE_COURT_MATCH: bool = False        # Set to False to ignore court matching
                                         # (Recommended when matching state courts with federal judges)

# Processing
BATCH_SIZE: int = 100
MAX_WORKERS: int = 4
REQUEST_TIMEOUT: int = 30
```

### Court Matching Setting

**`REQUIRE_COURT_MATCH = False` (Default)** - Recommended for state court cases:
- Matches based on **name + date** only
- Court mismatch doesn't reduce confidence
- Better for matching state court cases with federal judge database
- Confidence calculation: Name 80% + Date 20%
- **Average confidence: ~71%** (vs ~62% with court matching)

**`REQUIRE_COURT_MATCH = True`** - Use for federal court cases:
- Requires court match for full confidence
- Better for matching federal cases with federal judges
- Confidence calculation: Name 70% + Court 15% + Date 15%

## 📝 Important Notes

### About judges.csv

- Contains **federal judges** from FJC (Federal Judicial Center)
- **State court judges** are NOT in this database
- If processing state court cases (like Washington Supreme Court), matches will be:
  - **Name-based only** (fuzzy matching on last names)
  - **Low confidence** (court and date won't match)
  - May include false positives (same last name, different person)
- To get high-confidence matches, you need:
  - Federal court cases, OR
  - State court judge data (not included in judges.csv)

### About JSON Files

- JSON files should be in: `data/raw/caselaw/<jurisdiction>/<volume>/cases/*.json`
- Example: `data/raw/caselaw/wash/1/cases/0001-01.json`
- If files already exist, you can skip the download step
- The pipeline processes **all volumes** found in the directory structure

### About Matching Results

- **Court matching is disabled by default** (`REQUIRE_COURT_MATCH = False`)
- Matches are based on **name similarity (80%) + date overlap (20%)**
- Average confidence improved from ~62% to ~71% when court matching is disabled
- `court_match=False` indicates court didn't match (expected for state vs federal)
- `date_overlap=False` indicates judge wasn't in office during case date
- Review matches manually - same last name doesn't guarantee same person

## 🚨 Troubleshooting

### No matches found

**Possible reasons:**
1. Cases are from state courts but judges.csv has federal judges only
2. Judge names don't match (try lowering `FUZZY_MATCH_THRESHOLD`)
3. Court names don't align
4. Date ranges don't overlap

**Solutions:**
- Check court type: state vs federal
- Lower matching threshold in `config/settings.py`
- Verify judges.csv has judges for your jurisdiction

### JSON files not found

```bash
# Check if files exist
ls data/raw/caselaw/wash/1/cases/

# If empty, download first
python main.py --download --jurisdiction wash --limit 1
```

### Import errors

```bash
# Make sure virtual environment is activated
source venv/bin/activate

# Install missing packages
pip install -r requirements.txt
```

## 📦 Dependencies

See `requirements.txt` for full list. Key packages:
- `pandas` - Data processing
- `loguru` - Logging
- `tqdm` - Progress bars
- `requests` - HTTP requests
- `beautifulsoup4` - HTML parsing
- `fuzzywuzzy` - Name matching
- `pydantic-settings` - Configuration

## 📈 Example Output

After processing, you'll see:

```
CSV OUTPUT STATISTICS
============================================================
Total records: 1,247
Unique cases: 856
Unique judges: 234
Output file: final_results.csv
```

## 🔗 Data Sources

1. **Case.law** - Harvard Law School's Caselaw Access Project
   - URL: https://case.law/
   - Free and open access
   - JSON format with full case text

2. **FJC** - Federal Judicial Center Biographical Directory
   - File: `data_sources/judges.csv`
   - Contains federal judge information
   - Education, appointments, career history

---

**Built with:** Python, Pandas, FuzzyWuzzy, BeautifulSoup, Loguru


Download one volume:
python main.py --download --jurisdiction wash --limit 1
Download all volumes:
python main.py --download --jurisdiction wash --limit 0
Process existing JSON files and get CSV:
python main.py --process-cases --jurisdiction wash --output-csv final_results.csv