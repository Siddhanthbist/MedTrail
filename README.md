# MedTrail – Your Health Measurements as a Trail Through the Years

MedTrail is a Python application that reads historical health reports in PDF
format, extracts the medical measurements, standardizes test names and units,
stores the results in a SQLite database, and shows how each measurement
changes over time in a Streamlit web app.

Different laboratories name the same test differently ("Hemoglobin", "Hb") and
use different units. MedTrail recognizes these as the same test and shows them
together in one historical trend chart, while keeping the original values and
source information.

**Team:** Siddhanth Harish Bist, Aryan Sadanand Sawant
**Repository:** https://github.com/Siddhanthbist/MedTrail

## Workflow

Upload PDF → Extract data → Normalize test names and units → Store in SQLite
→ Analyze historical trends → Display in Streamlit

## Current status (as of November 18, 2026)

### Completed

**PDF extraction and normalization (Siddhanth)**
- PDF text and table extraction for three synthetic lab report formats
  (28 measurements, validated against a ground-truth CSV)
- Test-name matching (RapidFuzz), canonical test names, and unit conversion,
  with confidence scores and review flags

**Streamlit app (Siddhanth)**
- Dashboard, Upload Reports, Measurements, and Health Trends pages
- PDF upload, extraction, and normalization workflow
- Date-based historical trend charts using normalized values and standardized
  units (synthetic data from 2021, 2023 and 2025)

**Database layer (Aryan)**
- `Patient`, `Report` and `Measurement` models that keep raw extracted values
  separate from standardized values
- SQLite database with five tables (`patients`, `reports`, `measurements`,
  `test_synonyms`, `unit_conversions`), enforced foreign keys, and parameterized queries
- Functions to insert and retrieve patients, reports and measurements, with
  duplicate report detection

**Testing**
- 6 extraction tests, 12 normalization tests, 8 model tests and 18 database
  tests, run with `python -m pytest -v`

**Planning and data**
- Project proposal, abstract, team charter, data and module exploration reports
- Synthetic dataset with a 28-row ground-truth CSV; real reports kept private
  and excluded from Git

### In progress / not yet complete
- Loading extracted records into the database from the app (`load_data.py`)
- Database-backed historical analytics (`trends.py`) and analytics tests
- Review/correction page and CSV export
- OCR for scanned PDFs (stretch goal)

## Project structure

```
src/
  extraction/       PDF text and table extraction
  normalization/    test-name matching and unit conversion
  database/         models, SQLite schema and queries, data loading
  analytics/        historical trend calculations
  visualization/    charts
app/                Streamlit application
tests/              automated tests
data/               input PDFs and generated data (private files are not committed)
database/           SQLite database file (created automatically, not committed)
docs/               documentation
```

## Setup

Requires Python 3.10 or newer.

```
git clone https://github.com/Siddhanthbist/MedTrail.git
cd MedTrail
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate.bat
pip install -r requirements.txt
```

## How to run

Run all commands from the project root (the `MedTrail` folder) with the
virtual environment active. The prompt should start with `(.venv)`.

### Run the Streamlit app

```
streamlit run app/app.py
```

The app opens in your browser at http://localhost:8501. Press `Ctrl+C` in the
terminal to stop it. If you get `No module named 'src'`, run
`python -m streamlit run app/app.py` from the project root.

To try it, open the Upload Reports page and upload one of the synthetic reports
from `data/raw_pdfs/synthetic/`. Then open the Measurements or Health Trends page.

### Run the tests

```
python -m pytest -v                          # all tests
python -m pytest tests/test_database.py -v   # one test file
```

### Try the database directly

```
python -c "
from src.database.database import connect, insert_patient, get_reports
from src.database.patient import Patient
with connect('/tmp/try.db') as conn:
    print(insert_patient(conn, Patient(display_name='Test Person')))
    print(get_reports(conn))
"
```

This should print `1` and `[]`. To look inside the real database after the app
has saved data:

```
sqlite3 database/health_reports.db ".tables"
sqlite3 database/health_reports.db "SELECT * FROM patients;"
```

## Data and privacy

- `data/raw_pdfs/synthetic/` has three fictional reports for a fictional
  patient, "Jordan Sample", plus a ground-truth CSV of 28 expected measurements.
- Real reports used during development are private, are kept in
  `data/raw_pdfs/private/`, and are excluded from Git. They are not included
  in the repository or the submission.
- The database file is created automatically on first run and is not committed.

## Database

The database is stored in `database/health_reports.db`. It is created
automatically on first run and is not committed to Git.

Tables: `patients`, `reports`, `measurements`, `test_synonyms`,
`unit_conversions`.

- Raw values from the PDF are kept separate from standardized values.
- Foreign keys are enforced, and all queries are parameterized.
- The same report file cannot be added twice for one patient.
- Code: `src/database/` (`patient.py`, `report.py`, `measurement.py`,
  `database.py`). Tests: `tests/test_models.py`, `tests/test_database.py`.

## Technologies

Python, PyMuPDF, pdfplumber, pandas, RapidFuzz, SQLite, Streamlit, Plotly,
pytest.