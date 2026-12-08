
import re
from datetime import datetime


DATE_PATTERNS = [
    # Collection Date — preferred
    r"Collection\s*Date\s*[:\-]?\s*(\d{1,2}\s+[A-Za-z]+\s+\d{4})",
    r"Collection\s*Date\s*[:\-]?\s*(\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4})",

    #Collected is the label used in the synthetic reports
    r"Collected(?:\s*Date)?\s*[:\-]?\s*(\d{1,2}\s+[A-Za-z]+\s+\d{4})",
    r"Collected(?:\s*Date)?\s*[:\-]?\s*(\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4})",

    # Reporting Date — fallback
    r"(?:Reporting|Report)\s*Date\s*[:\-]?\s*(\d{1,2}\s+[A-Za-z]+\s+\d{4})",
    r"(?:Reporting|Report)\s*Date\s*[:\-]?\s*(\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4})",
]


def extract_report_date(text):
    """Extract report date, preferring Collection Date.

    Returns a date in YYYY-MM-DD format, or None.
    """

    for pattern in DATE_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)

        if not match:
            continue

        date_value = match.group(1)

        for date_format in (
            "%Y-%m-%d",
            "%d/%m/%Y",
            "%d-%m-%Y",
            "%d %b %Y",
            "%d %B %Y",
        ):
            try:
                return datetime.strptime(
                    date_value, date_format
                ).strftime("%Y-%m-%d")
            except ValueError:
                continue

    return None
