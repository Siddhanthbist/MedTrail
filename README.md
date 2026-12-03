# MedTrail – Your Health Measurements as a Trail Through the Years

MedTrail is a Python application that extracts health measurements from historical laboratory reports in PDF format, standardizes test names and units, stores the results in a SQLite database, and visualizes changes in measurements over time.

Different laboratories may use different names and units for the same medical test. MedTrail uses test-name matching and unit normalization to bring these measurements together while preserving the original values and source information.

**Team:** Siddhanth Harish Bist, Aryan Sadanand Sawant
**Repository:** https://github.com/Siddhanthbist/MedTrail

## Workflow

Upload PDF → Extract measurements → Normalize test names and units → Store in SQLite → Review uncertain measurements → Analyze historical trends → Export data

## Current Project Status

### Completed Features

**1. PDF Extraction and Normalization**

- Extracts measurements from laboratory PDF reports.
- Supports three different synthetic laboratory report layouts.
- Identifies test names, values, units, reference ranges, and flags.
- Uses RapidFuzz for test-name matching.
- Converts supported units into standardized units.
- Assigns confidence scores and review flags to uncertain matches.

**2. Streamlit Application**

- Dashboard with report and measurement statistics.
- Upload Reports page for uploading and processing PDF files.
- Measurements page for viewing extracted and standardized records.
- Health Trends page for visualizing historical measurements.
- Review page for manually approving or correcting uncertain measurements.
- Export Data page for downloading CSV and Excel files.

**3. Database Integration**

- SQLite database with five tables:
  - `patients`
  - `reports`
  - `measurements`
  - `test_synonyms`
  - `unit_conversions`
- Patient, Report, and Measurement models.
- Database-backed report and measurement loading.
- Duplicate report detection.
- Foreign-key constraints and parameterized queries.
- Original PDF values are stored separately from standardized values.

**4. Manual Review**

- Automatically identifies measurements that require verification.
- Displays pending measurements in a review queue.
- Allows users to approve or correct standardized measurements.
- Preserves original extracted values when corrections are made.

**5. Data Export**

- CSV export containing all measurement records.
- Excel export containing three worksheets:
  - Measurements
  - Summary
  - Needs review
- Includes both raw and standardized measurement information.
- Includes basic spreadsheet formula-injection protection.

**6. Testing**

- 100 automated tests passed using `python -m pytest -v`.
- Tests cover extraction, normalization, database operations, data loading, analytics, review functionality, and exports.

### Currently Planned Improvements

- Expand the synthetic laboratory dataset with additional reports and measurement records.
- Improve validation of extraction results against ground-truth data.
- Improve report-date extraction and metadata handling.
- Add OCR support for scanned laboratory reports (future enhancement).
- Complete final end-to-end testing and documentation.

## Project Structure

```text
MedTrail/
│
├── app/
│   └── app.py
│
├── src/
│   ├── extraction/
│   │   ├── pdf_extractor.py
│   │   └── table_extractor.py
│   │
│   ├── normalization/
│   │   ├── name_matcher.py
│   │   └── unit_normalizer.py
│   │
│   ├── database/
│   │   ├── database.py
│   │   ├── load_data.py
│   │   ├── patient.py
│   │   ├── report.py
│   │   └── measurement.py
│   │
│   ├── analytics/
│   │   └── trends.py
│   │
│   ├── review/
│   │   └── review.py
│   │
│   └── export/
│       └── export.py
│
├── data/
│   ├── raw_pdfs/
│   │   ├── private/
│   │   └── synthetic/
│   ├── raw_text/
│   ├── interim/
│   └── processed/
│
├── database/
│   └── health_reports.db
│
├── tests/
│   ├── test_analytics.py
│   ├── test_database.py
│   ├── test_export.py
│   ├── test_extraction.py
│   ├── test_load_data.py
│   ├── test_models.py
│   ├── test_normalization.py
│   └── test_review.py
│
├── requirements.txt
└── README.md
```

The database file is generated automatically and should not be committed to GitHub. Private medical reports must also remain excluded from version control.

## Setup

**Requirements:** Python 3.10 or newer.

Clone the repository:

```bash
git clone https://github.com/Siddhanthbist/MedTrail.git
cd MedTrail
```

Create a virtual environment:

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

## Running the Application

Run the following command from the project root with the virtual environment activated:

```bash
python -m streamlit run app/app.py
```

The application will open in your browser at:

```text
http://localhost:8501
```

To stop the application, press `Ctrl+C` in the terminal.

## Using MedTrail

1. Open the **Upload Reports** page.
2. Upload one or more laboratory PDF reports.
3. Click **Process Reports**.
4. View extracted measurements in the **Measurements** page.
5. Explore historical measurement charts in **Health Trends**.
6. Open **Review** to verify uncertain measurements.
7. Use **Export Data** to download CSV or Excel files.

The Excel export includes separate worksheets for measurements, summaries, and records requiring review.

## Running Tests

Run the complete test suite:

```bash
python -m pytest -v
```

Run an individual test module:

```bash
python -m pytest tests/test_database.py -v
python -m pytest tests/test_extraction.py -v
python -m pytest tests/test_normalization.py -v
python -m pytest tests/test_review.py -v
python -m pytest tests/test_export.py -v
```

The current project test suite contains 100 tests, all of which passed in the latest recorded test run.

## Database

MedTrail uses SQLite to store patient information, reports, measurements, synonyms, and unit conversions.

The default database location is:

```text
database/health_reports.db
```

The database is initialized automatically when required.

Important database features:

- Original extracted values and standardized values are stored separately.
- Foreign-key relationships maintain data consistency.
- Duplicate reports are prevented for the same patient.
- Queries use parameterized statements.
- Measurements can be retrieved by patient and standardized test name.

## Synthetic Data and Validation

The initial synthetic dataset contains three fictional laboratory reports:

- Lab A – March 15, 2021
- Lab B – June 2, 2023
- Lab C – February 20, 2025

These reports contain 28 measurement records and use different laboratory layouts, test names, and units.

A ground-truth CSV is used to validate the extraction and normalization results.

Additional synthetic reports are planned to expand the dataset and improve testing of historical trends, unknown test detection, and manual review.

All synthetic reports use fictional patient information and fictional laboratory data.

## Data Privacy

- Real laboratory reports used during development are private.
- Private reports are stored locally and excluded from Git.
- Synthetic reports are used for demonstrations and testing.
- The SQLite database is generated locally and is not committed to the repository.
- No real patient information should be included in the public project repository.

## Technologies Used

- Python
- Streamlit
- PyMuPDF
- pdfplumber
- pandas
- NumPy
- RapidFuzz
- SQLite
- SQLAlchemy
- Plotly
- OpenPyXL
- ReportLab
- pytest

## Future Improvements

- Support additional laboratory PDF formats.
- Improve extraction accuracy for complex tables.
- Add OCR for scanned reports.
- Expand historical datasets for better trend visualization.
- Improve validation using larger synthetic datasets.
- Add further analytics and reporting features.
