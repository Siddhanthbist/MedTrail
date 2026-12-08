"""Register initial authoritative clinical sources."""

from src.database.database import connect
from src.database.reference_repository import add_reference_source


SOURCES = [
    {
        "organization": "World Health Organization",
        "document_title": (
            "Guideline on haemoglobin cutoffs to define "
            "anaemia in individuals and populations"
        ),
        "source_type": "guideline",
        "source_url": (
            "https://www.who.int/publications-detail-redirect/9789240088542"
        ),
        "publication_date": "2024-03-05",
        "version": "2024",
        "notes": (
            "Population-specific hemoglobin decision cutoffs. "
            "Do not treat as a universal CBC reference interval."
        ),
    },
    {
        "organization": "KDIGO",
        "document_title": "KDIGO 2024 Clinical Practice Guideline for CKD",
        "source_type": "clinical_guideline",
        "source_url": (
            "https://kdigo.org/wp-content/uploads/2024/03/"
            "KDIGO-2024-CKD-Guideline.pdf"
        ),
        "publication_date": "2024",
        "version": "2024",
        "notes": (
            "GFR and albuminuria classification categories. "
            "These are clinical classification thresholds."
        ),
    },
    {
        "organization": (
            "National Institute of Diabetes and Digestive "
            "and Kidney Diseases"
        ),
        "document_title": "eGFR Equations for Adults",
        "source_type": "clinical_guidance",
        "source_url": (
            "https://www.niddk.nih.gov/research-funding/"
            "research-programs/kidney-clinical-research-epidemiology/"
            "laboratory/glomerular-filtration-rate-equations/adults"
        ),
        "publication_date": None,
        "version": "Current online guidance",
        "notes": (
            "Race-free CKD-EPI equations, demographic inputs, "
            "standardized creatinine and eGFR units."
        ),
    },
    {
            "organization": "Mayo Clinic Laboratories",
            "document_title": (
                "Creatinine with Estimated Glomerular Filtration Rate (eGFR), Serum"
            ),
            "source_type": "laboratory_reference_catalog",
            "source_url": (
                "https://www.mayocliniclabs.com/test-catalog/Overview/48216"
            ),
            "publication_date": None,
            "version": "Current online catalog",
            "notes": (
                "Age- and sex-specific serum creatinine reference intervals. "
                "Mayo-derived intervals; not universal population ranges."
            ),
     },
]


def main():
    with connect() as conn:
        for source in SOURCES:
            existing = conn.execute(
                "SELECT source_id FROM reference_sources WHERE source_url = ?",
                (source["source_url"],),
            ).fetchone()

            if existing:
                print(
                    f"Already registered: {source['organization']} "
                    f"(ID {existing['source_id']})"
                )
                continue

            source_id = add_reference_source(conn, **source)

            print(
                f"Added: {source['organization']} "
                f"(ID {source_id})"
            )


if __name__ == "__main__":
    main()