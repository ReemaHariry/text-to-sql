import csv, os, sys
'''Da file el hayet7at feh el evaluation code. El goal enna n3mel manual review lel model outputs w nحدد en el output da PASS, PARTIAL, aw FAIL based on semantic correctness, regardless of minor formatting differences. Ba3den hanضيف column fe el CSV esmo "semantic_verdict" w ne7ot feh el verdict (PASS/PARTIAL/FAIL) w kaman notes 3ashan nشرح leh verdict da et3amal.'''
INPUT  = "evaluation.csv"
OUTPUT = "evaluation.csv"   


# Key = question text (must match exactly).
# Value = (semantic_verdict, updated_notes)
REVIEW = {
    "How many artists are in the database?": (
        "PASS",
        "Exact match: identical SQL and result (1 row, TotalArtists=275).",
    ),
    "List all genre names.": (
        "PASS",
        "Results match (25 genre names). LLM omitted ORDER BY but comparison is "
        "order-insensitive — semantically correct.",
    ),
    "What is the most expensive track?": (
        "PASS",
        "Column aliases differ (LLM: TrackName/Price vs expected: Name/UnitPrice) "
        "but the single returned row contains identical values. "
        "Automated check failed on alias mismatch only.",
    ),
    "How many customers are there?": (
        "PASS",
        "Exact match: identical SQL and result (1 row, TotalCustomers=59).",
    ),
    "Show the 5 longest tracks by duration in milliseconds.": (
        "PASS",
        "Column aliases differ (LLM: TrackName/Duration vs expected: Name/Milliseconds) "
        "but the same 5 tracks are returned in the correct order. "
        "Automated check failed on alias mismatch only.",
    ),
    "Which albums were released by AC/DC?": (
        "PASS",
        "Column alias differs (LLM: AlbumTitle vs expected: Title) "
        "but the same 2 AC/DC albums are returned. "
        "Automated check failed on alias mismatch only.",
    ),
    "How many tracks does each genre have? Order by count descending.": (
        "PASS",
        "Exact match: same 25 genres with correct track counts in correct order.",
    ),
    "List all customers from Brazil.": (
        "PARTIAL",
        "LLM returned 8 columns (full customer record) vs the expected 3 "
        "(FirstName, LastName, Email). Correct 5 Brazilian customers are present "
        "but the query includes unrequested fields. SQL logic is valid; "
        "output spec was broader than needed.",
    ),
    "What are the top 5 best-selling tracks by total quantity sold?": (
        "PASS",
        "Column aliases differ (LLM: TrackName/TotalQuantitySold vs expected: "
        "Name/TotalSold) but the same top 5 tracks with correct quantities are "
        "returned. Automated check failed on alias mismatch only.",
    ),
    "Which employee supports the most customers?": (
        "PASS",
        "Column aliases differ (LLM: EmployeeName/CustomersSupported vs expected: "
        "Employee/CustomerCount) but the same single result is returned: "
        "Jane Peacock with 21 customers. Automated check failed on alias mismatch only.",
    ),
    "How much total revenue was generated per country?": (
        "FAIL",
        "Semantic difference: LLM joined the Customer table and grouped by "
        "customer home country (c.Country) instead of using the invoice "
        "BillingCountry column. A customer's home country and billing country "
        "can differ (e.g. when travelling), so the revenue figures per country "
        "diverge. The expected approach (BillingCountry) is the standard "
        "interpretation for 'revenue per country'.",
    ),
    "What are the top 10 artists by number of albums?": (
        "PASS",
        "Column aliases differ (LLM: Artist/NumberOfAlbums vs expected: "
        "Name/AlbumCount) but the same 10 artists with correct album counts "
        "are returned. Automated check failed on alias mismatch only.",
    ),
    "Which 10 artists have generated the most total revenue?": (
        "PASS",
        "Column alias differs (LLM: Artist vs expected: Name) but both "
        "queries use identical joins and aggregation. Same 10 artists with "
        "the same revenue figures. Automated check failed on alias mismatch only.",
    ),
    "What is the average invoice total per customer?": (
        "FAIL",
        "Genuine LLM failure: the model misunderstood the question and returned "
        "a single global average invoice total (SELECT AVG(Total) FROM Invoice) "
        "instead of computing the average per individual customer (59 rows expected). "
        "The question 'per customer' was ambiguous and the LLM chose the simpler "
        "but wrong interpretation.",
    ),
    "Which customers have spent more than the average customer?": (
        "PASS",
        "Column alias differs (LLM: CustomerName vs expected: Customer) and LLM "
        "omitted ROUND(), but both queries return the same 22 customers who have "
        "spent above the average. The subquery logic for computing the average "
        "is equivalent. Automated check failed on alias mismatch only.",
    ),
    "What are the top 5 playlists by number of tracks?": (
        "PASS",
        "Column alias differs (LLM: NumberOfTracks vs expected: TrackCount) "
        "but the same 5 playlists with correct track counts are returned. "
        "Automated check failed on alias mismatch only.",
    ),
    "How many invoices were placed each year? Order by year.": (
        "PASS",
        "Column aliases differ (LLM: InvoiceYear/InvoicesPerYear vs expected: "
        "Year/InvoiceCount) but the same 5 years with correct invoice counts "
        "in the correct order are returned. Automated check failed on alias mismatch only.",
    ),
    "Which genres generate the most total revenue?": (
        "PASS",
        "Exact match: same 24 genres with correct revenue figures in descending order.",
    ),
    "Show all Rock tracks that cost more than $1.00.": (
        "PARTIAL",
        "LLM returned 3 columns (TrackName, Genre, Price) vs expected 2 (Name, UnitPrice). "
        "The extra Genre column is redundant (all results are 'Rock') but the returned "
        "tracks are correct. Note: all Rock tracks in Chinook are priced at exactly $0.99 "
        "or $1.99 — the >$1.00 filter returns 0 rows for both queries, so the data is "
        "effectively identical. Minor over-specification in output columns.",
    ),
    "Which customers have never placed an order?": (
        "PASS",
        "LLM returned 1 column (CustomerName) vs expected 2 (Customer + Email). "
        "However, all 59 customers in Chinook have at least one invoice, so both "
        "queries correctly return 0 rows. The column difference is moot — "
        "result set is empty and identical in data.",
    ),
}

def main():
    if not os.path.exists(INPUT):
        sys.exit(f"[ERROR] {INPUT} not found. Run build_evaluation.py first.")

    rows = []
    with open(INPUT, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        original_fields = reader.fieldnames or []
        for row in reader:
            rows.append(row)

    #verdict column
    new_fields = original_fields + ["semantic_verdict"]

    updated = 0
    for row in rows:
        q = row.get("question", "").strip()
        if q in REVIEW:
            verdict, notes = REVIEW[q]
            row["semantic_verdict"] = verdict
            row["notes"]            = notes
            updated += 1
        else:
            if "semantic_verdict" not in row:
                row["semantic_verdict"] = ""

    with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=new_fields)
        writer.writeheader()
        writer.writerows(rows)

    # Summary
    verdicts = [r["semantic_verdict"] for r in rows]
    n_pass    = verdicts.count("PASS")
    n_partial = verdicts.count("PARTIAL")
    n_fail    = verdicts.count("FAIL")
    total     = len(rows)

    print(f"[OK] Updated {updated}/{total} rows.")
    print(f"     semantic_verdict summary:")
    print(f"       PASS    : {n_pass}/{total} ({100*n_pass//total}%)")
    print(f"       PARTIAL : {n_partial}/{total}")
    print(f"       FAIL    : {n_fail}/{total}")
    print(f"[OK] Saved to: {os.path.abspath(OUTPUT)}")

if __name__ == "__main__":
    main()
