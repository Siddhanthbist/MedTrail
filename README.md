# MedTrail – Your Health Measurements as a Trail Through the Years

MedTrail is a Python-based health report analytics application that extracts measurements from historical laboratory reports in PDF format, standardizes test names and units, stores the results in a SQLite database, and visualizes changes in health measurements over time.

Different laboratories may use different names, formats, and units for the same medical test. MedTrail addresses this challenge through test-name matching and unit normalization while preserving the original extracted values and their source information.

**Team:** Siddhanth Harish Bist, Aryan Sadanand Sawant
**Repository:** https://github.com/Siddhanthbist/MedTrail

---

## Project Overview

MedTrail transforms historical laboratory reports into structured, searchable, and analyzable health measurement records.

The application provides a centralized way to review laboratory measurements, identify uncertain extractions, compare results across different reports, and understand changes in measurements over time.

## Workflow

PDF Upload → Measurement Extraction → Test Name Matching → Unit Normalization → SQLite Storage → Manual Review → Historical Trend Analysis → Data Export

## Key Features

### 1. PDF Extraction and Normalization

- Extracts measurements from laboratory PDF reports.
- Supports multiple laboratory report layouts.
- Identifies test names, values, units, reference ranges, and flags.
- Uses RapidFuzz for test-name matching.
- Converts supported units into standardized units.
- Assigns confidence scores to uncertain matches.
- Flags measurements that require manual verification.
- Preserves original extracted values and source information.

### 2. Streamlit Application

MedTrail provides six main application sections:

- **Dashboard:** Displays report statistics, measurement summaries, and recent records.
- **Upload Reports:** Allows users to upload and process laboratory PDF reports.
- **Measurements:** Displays extracted and standardized measurement records.
- **Health Trends:** Visualizes historical measurement changes using interactive charts.
- **Review:** Provides a queue for approving or correcting uncertain measurements.
- **Export Data:** Allows users to download measurement information in CSV and Excel formats.

### 3. Database Integration

MedTrail uses SQLite and SQLAlchemy for persistent data storage.

The database includes five core tables:

| Table              | Purpose                                        |
| ------------------ | ---------------------------------------------- |
| `patients`         | Stores patient information                     |
| `reports`          | Stores laboratory report metadata              |
| `measurements`     | Stores extracted and standardized measurements |
| `test_synonyms`    | Maps alternative test names                    |
| `unit_conversions` | Stores supported unit conversions              |

Additional database features:

- Patient, Report, and Measurement models.
- Database-backed report and measurement loading.
- Duplicate report detection.
- Foreign-key constraints.
- Parameterized database queries.
- Separate storage of original and standardized measurement values.

### 4. Manual Review

- Automatically identifies uncertain measurements.
- Displays pending records in a review queue.
- Allows users to approve or correct standardized measurements.
- Preserves original extracted values when corrections are made.
- Maintains review information for corrected records.

### 5. Data Export

MedTrail supports two export formats:

**CSV Export**

- Includes measurement records.
- Contains original and standardized measurement information.

**Excel Export**

The Excel workbook contains three worksheets:

1. Measurements
2. Summary
3. Needs review

The export functionality also includes basic spreadsheet formula-injection protection.

### 6. Reference Library and Extraction Integration

The application includes integrated reference library and PDF extraction components.

These support the management of reference information associated with health measurements and the extraction workflow.

---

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
├── docs/
│   └── screenshots/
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

_Note: The structure above highlights the main application modules. Refer to the repository for the complete current file structure._

The SQLite database is generated locally and should not be committed to GitHub. Private medical reports must also remain excluded from version control.

---

## Installation and Setup

**Requirements:** Python 3.10 or newer.

### 1. Clone the repository

```bash
git clone https://github.com/Siddhanthbist/MedTrail.git
cd MedTrail
```

### 2. Create a virtual environment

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

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

---

## Running the Application

From the project root, with the virtual environment activated, execute:

```bash
python -m streamlit run app/app.py
```

The application will open in your browser:

```text
http://localhost:8501
```

To stop the application, press `Ctrl+C` in the terminal.

---

## Using MedTrail

1. Open the Upload Reports page.
2. Upload one or more laboratory PDF reports.
3. Click Process Reports.
4. View extracted and standardized measurements.
5. Explore historical charts in Health Trends.
6. Open Review to verify uncertain measurements.
7. Export records using the Export Data page.

The Excel export provides separate worksheets for measurements, summaries, and records requiring review.

---

## Testing and Validation

MedTrail includes automated tests covering the main application components.

### Running the complete test suite

```bash
python -m pytest -v
```

### Running individual test modules

```bash
python -m pytest tests/test_database.py -v
python -m pytest tests/test_extraction.py -v
python -m pytest tests/test_normalization.py -v
python -m pytest tests/test_review.py -v
python -m pytest tests/test_export.py -v
```

### Latest Test Results

**207 automated tests passed.**

The test suite covers:

- PDF extraction
- Test-name matching
- Unit normalization
- Database operations
- Data loading
- Model validation
- Historical analytics
- Manual review functionality
- CSV and Excel exports

The PDF upload workflow was also manually verified in the Streamlit application, including temporary-file handling on Windows.

---

## Database

The default SQLite database location is:

```text
database/health_reports.db
```

The database is initialized automatically when required.

Important database characteristics:

- Original and standardized values are stored separately.
- Foreign-key relationships maintain data consistency.
- Duplicate reports are detected.
- Parameterized queries are used for database operations.
- Measurements can be retrieved by patient and standardized test name.

The database is generated locally and is not included in the public repository.

---

## Synthetic Data and Validation

The initial synthetic dataset contains three fictional laboratory reports:

| Report | Date              |
| ------ | ----------------- |
| Lab A  | March 15, 2021    |
| Lab B  | June 2, 2023      |
| Lab C  | February 20, 2025 |

These reports contain 28 measurement records and represent different laboratory layouts, test names, and measurement units.

A ground-truth CSV is used to validate extracted and normalized measurement records.

Synthetic reports use fictional patient information and fictional laboratory data.

Additional synthetic reports can be introduced to expand testing coverage for historical trends, unknown test detection, and manual review.

---

## Data Privacy

MedTrail is designed to keep sensitive laboratory information separate from public demonstration data.

- Real laboratory reports used during development are private.
- Private reports are stored locally and excluded from Git.
- Synthetic reports are used for demonstrations and testing.
- The SQLite database is generated locally and excluded from version control.
- No real patient information should be included in the public repository.

---

## Technologies Used

| Category             | Technologies        |
| -------------------- | ------------------- |
| Programming Language | Python              |
| Web Application      | Streamlit           |
| PDF Processing       | PyMuPDF, pdfplumber |
| Data Processing      | pandas, NumPy       |
| Name Matching        | RapidFuzz           |
| Database             | SQLite, SQLAlchemy  |
| Visualization        | Plotly              |
| Excel Export         | OpenPyXL            |
| PDF Utilities        | ReportLab           |
| Testing              | pytest              |

---

## Limitations

- Extraction accuracy depends on the structure and quality of the input PDF.
- Current extraction support focuses on supported laboratory report layouts.
- Unit conversion is limited to configured conversions.
- Uncertain test-name matches may require manual verification.
- Scanned PDFs requiring OCR are not yet fully supported.
- The initial synthetic dataset is relatively small and does not represent the full variety of laboratory reports.

MedTrail is an academic software project and is not intended to diagnose medical conditions or replace professional medical advice.

---

## Future Improvements

- Expand support for additional laboratory PDF formats.
- Improve extraction accuracy for complex tables.
- Introduce OCR for scanned laboratory reports.
- Expand the synthetic dataset.
- Improve validation using larger ground-truth datasets.
- Enhance report-date extraction and metadata handling.
- Introduce additional historical analytics and reporting capabilities.

---

## Team

**Siddhanth Harish Bist**
**Aryan Sadanand Sawant**

Repository: https://github.com/Siddhanthbist/MedTrail

MedTrail – Your Health Measurements as a Trail Through the Years.
