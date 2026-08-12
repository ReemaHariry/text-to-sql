import os
import re
import csv
import sys
import sqlite3
import traceback
import pandas as pd
'''Da file el hayet7at feh el evaluation code. El goal enna n'''

if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')


try:
    from sql_engine import generate_sql_only, SafetyError
    from db_setup import DB_FILENAME
except ImportError as e:
    raise SystemExit(f"[ERROR] Could not import pipeline modules: {e}")

OUTPUT_FILE = "evaluation.csv"
DIVIDER     = "-" * 70

# 20 Test Cases 
# Format: (level, question, expected_sql)
TEST_CASES = [
    # ── Simple 
    (
        "Simple",
        "How many artists are in the database?",
        "SELECT COUNT(*) AS TotalArtists FROM Artist;",
    ),
    (
        "Simple",
        "List all genre names.",
        "SELECT Name FROM Genre ORDER BY Name;",
    ),
    (
        "Simple",
        "What is the most expensive track?",
        "SELECT Name, UnitPrice FROM Track ORDER BY UnitPrice DESC LIMIT 1;",
    ),
    (
        "Simple",
        "How many customers are there?",
        "SELECT COUNT(*) AS TotalCustomers FROM Customer;",
    ),
    (
        "Simple",
        "Show the 5 longest tracks by duration in milliseconds.",
        "SELECT Name, Milliseconds FROM Track ORDER BY Milliseconds DESC LIMIT 5;",
    ),

    # ── Intermediate
    (
        "Intermediate",
        "Which albums were released by AC/DC?",
        "SELECT al.Title FROM Album al JOIN Artist ar ON al.ArtistId = ar.ArtistId WHERE ar.Name = 'AC/DC';",
    ),
    (
        "Intermediate",
        "How many tracks does each genre have? Order by count descending.",
        "SELECT g.Name AS Genre, COUNT(t.TrackId) AS TrackCount "
        "FROM Track t JOIN Genre g ON t.GenreId = g.GenreId "
        "GROUP BY g.GenreId ORDER BY TrackCount DESC;",
    ),
    (
        "Intermediate",
        "List all customers from Brazil.",
        "SELECT FirstName, LastName, Email FROM Customer WHERE Country = 'Brazil';",
    ),
    (
        "Intermediate",
        "What are the top 5 best-selling tracks by total quantity sold?",
        "SELECT t.Name, SUM(il.Quantity) AS TotalSold "
        "FROM InvoiceLine il JOIN Track t ON il.TrackId = t.TrackId "
        "GROUP BY il.TrackId ORDER BY TotalSold DESC LIMIT 5;",
    ),
    (
        "Intermediate",
        "Which employee supports the most customers?",
        "SELECT e.FirstName || ' ' || e.LastName AS Employee, COUNT(c.CustomerId) AS CustomerCount "
        "FROM Employee e JOIN Customer c ON e.EmployeeId = c.SupportRepId "
        "GROUP BY e.EmployeeId ORDER BY CustomerCount DESC LIMIT 1;",
    ),
    (
        "Intermediate",
        "How much total revenue was generated per country?",
        "SELECT BillingCountry, ROUND(SUM(Total), 2) AS TotalRevenue "
        "FROM Invoice GROUP BY BillingCountry ORDER BY TotalRevenue DESC;",
    ),
    (
        "Intermediate",
        "What are the top 10 artists by number of albums?",
        "SELECT ar.Name, COUNT(al.AlbumId) AS AlbumCount "
        "FROM Artist ar JOIN Album al ON ar.ArtistId = al.ArtistId "
        "GROUP BY ar.ArtistId ORDER BY AlbumCount DESC LIMIT 10;",
    ),

    # ── Advanced 
    (
        "Advanced",
        "Which 10 artists have generated the most total revenue?",
        "SELECT ar.Name, ROUND(SUM(il.UnitPrice * il.Quantity), 2) AS TotalRevenue "
        "FROM InvoiceLine il "
        "JOIN Track t  ON il.TrackId  = t.TrackId "
        "JOIN Album al ON t.AlbumId   = al.AlbumId "
        "JOIN Artist ar ON al.ArtistId = ar.ArtistId "
        "GROUP BY ar.ArtistId ORDER BY TotalRevenue DESC LIMIT 10;",
    ),
    (
        "Advanced",
        "What is the average invoice total per customer?",
        "SELECT c.FirstName || ' ' || c.LastName AS Customer, "
        "ROUND(AVG(i.Total), 2) AS AvgInvoiceTotal "
        "FROM Customer c JOIN Invoice i ON c.CustomerId = i.CustomerId "
        "GROUP BY c.CustomerId ORDER BY AvgInvoiceTotal DESC;",
    ),
    (
        "Advanced",
        "Which customers have spent more than the average customer?",
        "SELECT c.FirstName || ' ' || c.LastName AS Customer, "
        "ROUND(SUM(i.Total), 2) AS TotalSpent "
        "FROM Customer c JOIN Invoice i ON c.CustomerId = i.CustomerId "
        "GROUP BY c.CustomerId "
        "HAVING TotalSpent > (SELECT AVG(s) FROM (SELECT SUM(Total) AS s FROM Invoice GROUP BY CustomerId)) "
        "ORDER BY TotalSpent DESC;",
    ),
    (
        "Advanced",
        "What are the top 5 playlists by number of tracks?",
        "SELECT p.Name AS Playlist, COUNT(pt.TrackId) AS TrackCount "
        "FROM Playlist p JOIN PlaylistTrack pt ON p.PlaylistId = pt.PlaylistId "
        "GROUP BY p.PlaylistId ORDER BY TrackCount DESC LIMIT 5;",
    ),
    (
        "Advanced",
        "How many invoices were placed each year? Order by year.",
        "SELECT strftime('%Y', InvoiceDate) AS Year, COUNT(*) AS InvoiceCount "
        "FROM Invoice GROUP BY Year ORDER BY Year;",
    ),
    (
        "Advanced",
        "Which genres generate the most total revenue?",
        "SELECT g.Name AS Genre, ROUND(SUM(il.UnitPrice * il.Quantity), 2) AS TotalRevenue "
        "FROM InvoiceLine il "
        "JOIN Track t ON il.TrackId = t.TrackId "
        "JOIN Genre g ON t.GenreId  = g.GenreId "
        "GROUP BY g.GenreId ORDER BY TotalRevenue DESC;",
    ),

    # ── Edge Cases
    (
        "Edge Case",
        "Show all Rock tracks that cost more than $1.00.",
        "SELECT t.Name, t.UnitPrice FROM Track t "
        "JOIN Genre g ON t.GenreId = g.GenreId "
        "WHERE g.Name = 'Rock' AND t.UnitPrice > 1.00 "
        "ORDER BY t.UnitPrice DESC;",
    ),
    (
        "Edge Case",
        "Which customers have never placed an order?",
        "SELECT c.FirstName || ' ' || c.LastName AS Customer, c.Email "
        "FROM Customer c "
        "LEFT JOIN Invoice i ON c.CustomerId = i.CustomerId "
        "WHERE i.InvoiceId IS NULL;",
    ),
]


# ── Helpers 

def _run_sql(sql: str, db: str = DB_FILENAME) -> pd.DataFrame:
    """Execute SQL and return a DataFrame. Raises on error."""
    conn = sqlite3.connect(db)
    try:
        df = pd.read_sql_query(sql, conn)
    finally:
        conn.close()
    return df


def _results_match(df_expected: pd.DataFrame, df_generated: pd.DataFrame) -> bool:
    """
    Return True if both DataFrames contain the same data (order-insensitive,
    column-name-insensitive — we compare sorted values only).
    """
    if df_expected.shape != df_generated.shape:
        return False
    # Sort both by all columns to make comparison order-insensitive
    try:
        e = df_expected.sort_values(by=list(df_expected.columns)).reset_index(drop=True)
        g = df_generated.sort_values(by=list(df_generated.columns)).reset_index(drop=True)
        # Compare values as strings to avoid float precision issues
        return e.astype(str).equals(g.astype(str))
    except Exception:
        return False


def _normalize_sql(sql: str) -> str:
    """Collapse whitespace for display/storage."""
    return re.sub(r'\s+', ' ', sql.strip())


# evaluation loop 

def run_evaluation():
    rows = []
    total   = len(TEST_CASES)
    passed  = 0
    failed  = 0
    errors  = 0

    print(DIVIDER)
    print(f"  Chinook Text-to-SQL — Evaluation Run ({total} questions)")
    print(DIVIDER)

    for i, (level, question, expected_sql) in enumerate(TEST_CASES, start=1):
        print(f"\n[{i:02d}/{total}] [{level}] {question}")

        generated_sql = ""
        pass_fail     = "FAIL"
        notes         = ""

        # Step 1: Run expected SQL to get ground-truth results
        try:
            df_expected = _run_sql(expected_sql)
        except Exception as e:
            # Should not happen — these are hand-written and verified
            notes = f"Expected SQL error: {e}"
            print(f"  ⚠ Expected SQL failed: {e}")
            rows.append([level, question, expected_sql, "", "ERROR", notes])
            errors += 1
            continue

        # Step 2: Generate SQL via the pipeline
        try:
            generated_sql, _ = generate_sql_only(question)
            generated_sql_clean = _normalize_sql(generated_sql)
            print(f"  Generated : {generated_sql_clean[:90]}{'...' if len(generated_sql_clean) > 90 else ''}")
        except SafetyError as e:
            notes = f"Pipeline blocked/refused: {e}"
            print(f"  🚫 Blocked: {e}")
            rows.append([level, question, expected_sql, "BLOCKED", "FAIL", notes])
            failed += 1
            continue
        except Exception as e:
            notes = f"Pipeline error: {e}"
            print(f"  ❌ Error: {e}")
            rows.append([level, question, expected_sql, "ERROR", "FAIL", notes])
            failed += 1
            continue

        # Step 3: Execute generated SQL and compare results
        try:
            df_generated = _run_sql(generated_sql)

            if _results_match(df_expected, df_generated):
                pass_fail = "PASS"
                notes     = f"Results match exactly ({len(df_expected)} rows)."
                print(f"  ✅ PASS — {len(df_expected)} rows match.")
                passed += 1
            else:
                pass_fail = "FAIL"
                notes = (
                    f"Result mismatch: expected {df_expected.shape}, "
                    f"got {df_generated.shape}."
                )
                print(f"  ❌ FAIL — shape expected={df_expected.shape}, got={df_generated.shape}")
                failed += 1

        except Exception as e:
            pass_fail = "FAIL"
            notes     = f"Generated SQL execution error: {e}"
            print(f"  ❌ Execution error: {e}")
            failed += 1

        rows.append([
            level,
            question,
            _normalize_sql(expected_sql),
            _normalize_sql(generated_sql),
            pass_fail,
            notes,
        ])

    # ── Write CSV 
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["level", "question", "expected_sql", "generated_sql", "pass_fail", "notes"])
        writer.writerows(rows)

    # ── Summary 
    print()
    print(DIVIDER)
    print(f"  RESULTS:  ✅ {passed} PASS  |  ❌ {failed} FAIL  |  ⚠ {errors} ERROR")
    print(f"  Pass rate: {passed}/{total} = {100*passed/total:.0f}%")
    print(f"  Saved to : {os.path.abspath(OUTPUT_FILE)}")
    print(DIVIDER)


if __name__ == "__main__":
    run_evaluation()


'''
El file da howa **evaluation script** elly byetest el Text-to-SQL pipeline 3ala 20 question men levels mokhtalefa: 
Simple, Intermediate, Advanced, w Edge Cases. 
Awel haga byimport libraries zay `sqlite3`, `pandas`, `csv`, w `re`, 
ba3den byimport `generate_sql_only` men `sql_engine.py` 3ashan ykhalle el LLM ygenerate SQL,
w byimport `DB_FILENAME` men `db_setup.py` 3ashan yexecute 3ala Chinook database.
Ba3den bydefine `TEST_CASES`, w de list feha kol test case: level, natural language question,
w expected SQL elly e7na katbeno manually as ground truth.
Ba3den fe helper function `_run_sql`, el code byexecute ay SQL 3ala SQLite w يرجع result as DataFrame. 
Fe `_results_match`, bycompare result beta3 expected SQL ma3 result beta3 generated SQL, mesh bycompare SQL text nafsaha, 3ashan momken el LLM yekteb query mokhtalefa bas teطلع نفس النتيجة;
comparison hena order-insensitive w column-name-insensitive تقريبan, 3ashan bysort values w compare data as strings. 
Fe `_normalize_sql`, bycleanup spaces 3ashan el SQL يتخزن fe CSV بشكل nedeef.
El main function `run_evaluation` bتمشي 3ala kol question: 
awel حاجة تشغل expected SQL عشان تجيب el correct result,
ba3den تنادي `generate_sql_only(question)` عشان تجيب generated SQL mn pipeline,
ba3den تشغل generated SQL 3ala database, 
ba3den تقارن النتيجتين.
Law results match, test يبقى PASS; 
law shape aw data different, يبقى FAIL; 
law pipeline blocked aw حصل error, برضه يتسجل FAIL aw ERROR.
Fel akher el script byكتب file esmo `evaluation.csv` feh columns: level, question, expected_sql, generated_sql, pass_fail, notes, w يطبع summary فيها kam PASS, kam FAIL, pass rate, w path beta3 CSV. Ya3ny baختصار: el file da مش جزء من user app نفسه, da file testing/evaluation byثبت lel doctor en el system اتجرب 3ala benchmark questions w بنقيس هل el generated SQL بيرجع نفس results el expected SQL wala la2. 

'''
