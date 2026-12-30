"""Build the public calendar from the catalogue, without importing titles or prices."""
import csv
from datetime import date

TYPES = {"Roczny", "RR", "SRR", "Kwartalny", "Q", "QSr", "Półroczny", "PSr"}


def export_publications(target, companies):
    issuers = {company["isin"] for company in companies}
    with (target / "raporty.csv").open(encoding="utf-8-sig", newline="") as source, (
        target / "publikacje.csv"
    ).open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output, delimiter=";")
        writer.writerow(["isin", "filing_id", "publication_date", "period_end",
                         "report_type", "publication_year", "days"])
        for row in csv.DictReader(source, delimiter=";"):
            if row["isin"] not in issuers or row["report_type"] not in TYPES or not row["publication_date"]:
                continue
            published = date.fromisoformat(row["publication_date"])
            end = date.fromisoformat(row["period_end"]) if row["period_end"] else None
            days = (published - end).days if end and published >= end else None
            writer.writerow([row["isin"], row["id"], published, end,
                             row["report_type"], published.year, days])
