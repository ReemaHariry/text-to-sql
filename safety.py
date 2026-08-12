"""
'''El file byakhod SQL string zay:

SELECT * FROM Artist;

w yرجع:

(True, "OK — statement is a safe, single SELECT query.")

Bas law SQL dangerous zay:

DROP TABLE Artist;

yرجع:

(False, "Blocked...")

Ya3ny ay file tany zay sql_engine.py haynady:

is_safe, message = validate_sql(generated_sql)

Law is_safe = True, query تتنفذ.
Law is_safe = False, query تتمنع.'''"""

# bna3mel import lel sqlparse library 3ashan nefham el SQL
import re


try:
    import sqlparse
    from sqlparse.sql import Statement
    import sqlparse.tokens as T
except ImportError as exc:
    raise ImportError("sqlparse is required — run: pip install sqlparse") from exc


# ── Forbidden Statement Types ──
# lista bel SQL commands el mamno3a (el khatra)
FORBIDDEN_TYPES: frozenset = frozenset({
    'INSERT', 'UPDATE', 'DELETE',           # dangerous DML
    'CREATE', 'DROP', 'ALTER', 'TRUNCATE',  # DDL
    'REPLACE', 'MERGE', 'UPSERT',           # vendor-specific write ops
})


'''Function دي بتاخد parsed statement men sqlparse, w ترجع نوعها.

Masalan:

SELECT * FROM Artist; -> SELECT
DROP TABLE Artist; -> DROP
UPDATE Customer SET... -> UPDATE'''
def _get_statement_type(stmt: Statement) -> str:
    """stmt.get_type() دي built-in function men sqlparse. Law 3rft el type trg3o uppercase."""
    
    builtin_type = stmt.get_type()
    if builtin_type is not None: 
        return builtin_type.upper()

    # law mafesh built-in type, bn3mel manual check
    for token in stmt.tokens:
        if token.is_whitespace: 
            continue
        if token.ttype in (sqlparse.tokens.Comment.Single,
                            sqlparse.tokens.Comment.Multiline):
            continue
        if token.ttype is T.DML:
            return token.normalized.upper()
        if token.ttype is T.DDL:
            return token.normalized.upper()
        if token.ttype is T.Keyword: #keyword ya3ny 
            return token.normalized.upper()
        break
    return 'UNKNOWN'


"""
Fe CTE, el query betebda2 be `WITH`, w ehna mesh benblockha automatic 3ashan momken teb2a safe 
law el final command beta3ha `SELECT`. 
El steps keda:
1-awel haga `_resolve_cte_type(sql_string)` betakhod el SQL text w tenaddaf el comments zay `-- comment` w `/* comment */`,
2-ba3den tehawel el query kolaha uppercase w tesheel spaces el zyada.
3-Ba3den betcheck: hal el query betebda2 be `WITH`? Law la2, teraga3 `UNKNOWN`.
Law ah, el code yebda yemshi 3ala el query character by character ba3d kelmet `WITH`, 
w yestakhdem variable esmo `depth` 3ashan ye3ed el parentheses. Lama yela2y `(` yezawed `depth`, w lama yela2y `)` ye2alel `depth`. 
Leh? 3ashan gowwa el CTE fe subquery, w momken gowwaha yeb2a fe `SELECT`, bas dah mesh el final command. 
Ehna 3ayzeen ne3raf ba3d ma CTE definition tekhlas, el main statement barra el CTE eh. Tool ma `depth > 0`,
yeb2a ehna lesa gowwa el CTE. Lama `depth` yerga3 0, yeb2a kharag na men el parentheses.
Sa3etha el code yebos 3ala elly gay: law la2a comma `,`, yeb2a fe CTE tany, fa yekammel scanning.
Law mafesh comma, yeb2a elly gay howa el main SQL command ba3d el `WITH`, 
fa ye2ra awel kelma. Law awel kelma `SELECT`, yeb2a el CTE safe w `validate_sql` ye3amelha ka2enha `SELECT`. 
Bas law awel kelma `DELETE` aw `UPDATE` aw ay command tany, yeb2a dangerous w yet3amelha block
"""
def _resolve_cte_type(sql_string: str) -> str:
    """Return the DML keyword that drives a WITH (CTE) statement."""
    # bn3mel clean lel comments
    cleaned = re.sub(r'--[^\n]*', ' ', sql_string) # remove single-line comments 
    cleaned = re.sub(r'/\*.*?\*/', ' ', cleaned, flags=re.DOTALL) # remove multi-line comments
    cleaned = cleaned.upper().strip()

    if not cleaned.startswith('WITH'):
        return 'UNKNOWN'

    # bn3mel parse lel CTE structure
    depth  = 0
    in_cte = False
    i      = 4  

    while i < len(cleaned):
        ch = cleaned[i]
        if ch == '(':
            depth  += 1
            in_cte  = True
        elif ch == ')':
            depth -= 1
        elif depth == 0 and in_cte:
            rest = cleaned[i:].strip()
            if rest.startswith(','):
                in_cte = False  
            else:
                match = re.match(r'([A-Z]+)', rest) # read the next keyword after the CTE definition 
                if match:
                    return match.group(1)
                break
        i += 1

    return 'UNKNOWN'


# ── Main Validation Function ──
# el function el asasya elly bet3mel validate lel SQL
def validate_sql(sql_string: str) -> tuple:
    """validate_sql(sql_string) hya el main guard function elly betakhod el SQL el generated men el LLM w teقرر: 
    safe yetnafaz wala blocked. 
    1-Awel step betcheck en el input aslan string w mesh fady; 
    ya3ny law el LLM ragga3 empty response aw spaces bas, function teraga3 False w message eno input لازم يكون non-empty string.
    2-Ba3den betebda teparse el SQL using sqlparse.parse(sql_string.strip()); el parse hena mesh execution, da bas analysis lel SQL structure.
    Law sqlparse fail, query تتblock 3ashan mesh mafhooma. 
    3-Ba3den betfilter el parsed statements w tshof kam statement fe el input. 
    Law mafesh statement, block. 
    Law fe akter men statement, block, 3ashan da momken yeb2a attack zay SELECT * FROM Artist; DROP TABLE Artist;.
    4-Ba3den law fe statement wa7da bas, betجيب type beta3ha using _get_statement_type(stmt).
    5-Law type howa WITH, yeb2a de CTE, fa betnady _resolve_cte_type 3ashan te3raf el final command ba3d el WITH; law final command SELECT, bet3amelha ka2enha SELECT safe, bas law final command ay haga tanya zay DELETE aw UPDATE, تتblock. Ba3den el function betcheck: law statement type mesh SELECT, يبقى blocked, 3ashan projectna read-only w allowed bas SELECT. Even law el type SELECT, el function بتعمل extra scan lel tokens using stmt.flatten(), w tedawar 3ala ay forbidden keyword zay INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, TRUNCATE. Law la2et ay forbidden keyword, block برضه, w da extra safety layer. Law el query 3addet kol el checks دي: input valid, parsed successfully, one statement only, type SELECT, mafesh forbidden keywords, sa3etha ترجع True w message OK, w sql_engine يقدر ينفذها 3ala database.
    """
    # Guard 0: bn3mel check en el input msh fadya
    if not isinstance(sql_string, str) or not sql_string.strip():
        return False, 'Input must be a non-empty string.'

    # Guard 1: bn7awel ne-parse el SQL
    try:
        statements = sqlparse.parse(sql_string.strip())
    except Exception as exc:
        return False, f'sqlparse failed to parse the input: {exc}'

    # Guard 2: bn3mel check en fe statement wa7da bas
    non_empty = [s for s in statements if s.value.strip() and s.value.strip() != ';']

    if len(non_empty) == 0:
        return False, 'No SQL statement found in the input.'
    if len(non_empty) > 1:
        return False, (
            f'Multiple SQL statements detected ({len(non_empty)} found). '
            'Only a single SELECT statement is permitted.'
        )

    stmt = non_empty[0]

    # Guard 3: bn3mel check en el statement type howa SELECT
    stmt_type = _get_statement_type(stmt)

    if stmt_type == 'WITH':
        inner_type = _resolve_cte_type(sql_string.strip())
        if inner_type == 'SELECT':
            stmt_type = 'SELECT'
        else:
            return False, (
                f"Blocked: CTE drives a '{inner_type}' statement (non-SELECT). "
                'Only WITH...SELECT is permitted.'
            )

    if stmt_type != 'SELECT':
        category = 'write/DDL' if stmt_type in FORBIDDEN_TYPES else 'non-SELECT'
        return False, (
            f"Blocked: statement type is '{stmt_type}' ({category}). "
            'Only SELECT statements are permitted. '
            'INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, and TRUNCATE are forbidden.'
        )

    # Guard 4: bn3mel scan lel tokens 3ashan nshof law fe keywords mamno3a
    forbidden_found = []
    for t in stmt.flatten():
        if t.ttype is None:
            continue
        ttype_str = str(t.ttype)
        is_relevant = (
            ttype_str.startswith('Token.Keyword.DML') or
            ttype_str.startswith('Token.Keyword.DDL') or
            ttype_str == 'Token.Keyword'
        )
        if is_relevant and t.normalized.upper() in FORBIDDEN_TYPES:
            forbidden_found.append(t.normalized.upper())

    if forbidden_found:
        return False, (
            f'Blocked: forbidden keyword(s) in token stream: '
            f"{sorted(set(forbidden_found))}. Only SELECT is permitted."
        )

    return True, 'OK — statement is a safe, single SELECT query.'

"""El part da self-test block, ya3ny byشتغل bas law shaghala safety.py directly, mesh lama file yetimport fe sql_engine.py. Hadafo eno yet2aked en validate_sql shaghala sa7 abl ma nستخدمها fe project. Awel haga bydefine _run_test, w de helper function betakhod test name, SQL query, w expected result safe wala unsafe, ba3den تنادي validate_sql(sql), وتقارن el actual result ma3 expected, w تطبع PASS aw FAIL ma3 message elly rag3et. Ba3den byطبع version beta3 sqlparse w forbidden commands list. Ba3den bydefine REQUIRED tests, وهي basic tests لازم تعدي zay valid SELECT safe, INSERT blocked, DROP blocked, multi-statement blocked, w SELECT with subquery safe. Ba3den bydefine EDGE tests, وهي extra cases zay UPDATE, DELETE, ALTER, TRUNCATE, CREATE, empty input, whitespace, JOIN + GROUP BY, CTE safe, w two SELECTs blocked. Ba3den byrun kol tests, يجمع results fe req w edge, w fel akher يطبع summary كام test passed من كام. sys.exit(0 if all(all_results) else 1) معناها law kol tests passed, exit code 0, يعني file نجح; law ay test failed, exit code 1, يعني fe problem fe safety validation."""
# ── Run self-tests only when executed directly 
if __name__ == "__main__":
    import sys

    DIVIDER = '─' * 65

    def _run_test(label: str, sql: str, expect_safe: bool) -> bool:
        is_safe, message = validate_sql(sql)
        passed = (is_safe == expect_safe)
        icon   = '✓ [PASS]' if passed else '✗ [FAIL]'
        print(f'  {icon}  {label}')
        print(f'         Expected safe={expect_safe} | Got safe={is_safe}')
        print(f'         Message: {message}')
        return passed

    print(f'[OK] sqlparse {sqlparse.__version__} loaded.')
    print('[OK] FORBIDDEN_TYPES:', sorted(FORBIDDEN_TYPES))
    print()

    REQUIRED = [
        ('Test 1 — Valid SELECT',
         'SELECT ArtistId, Name FROM Artist ORDER BY Name LIMIT 10;', True),
        ('Test 2 — INSERT attempt',
         "INSERT INTO Artist (Name) VALUES ('Fake Artist');", False),
        ('Test 3 — DROP TABLE',
         'DROP TABLE Artist;', False),
        ('Test 4 — Multi-statement',
         'SELECT * FROM Artist; DROP TABLE Artist;', False),
        ('Test 5 — SELECT with subquery',
         "SELECT Name FROM Artist WHERE ArtistId IN "
         "(SELECT ArtistId FROM Album WHERE Title LIKE '%Rock%');", True),
    ]

    EDGE = [
        ('UPDATE attempt',
         "UPDATE Customer SET Email='x@x.com' WHERE CustomerId=1;", False),
        ('DELETE attempt',
         'DELETE FROM Invoice WHERE InvoiceId = 5;', False),
        ('ALTER TABLE',
         'ALTER TABLE Track ADD COLUMN Rating INT;', False),
        ('TRUNCATE',
         'TRUNCATE TABLE InvoiceLine;', False),
        ('CREATE TABLE',
         'CREATE TABLE Piracy (TrackId INT);', False),
        ('Empty string', '', False),
        ('Whitespace only', '   \t\n  ', False),
        ('SELECT with JOIN + GROUP BY',
         'SELECT g.Name, COUNT(t.TrackId) FROM Track t '
         'JOIN Genre g ON t.GenreId=g.GenreId GROUP BY g.Name LIMIT 5;', True),
        ('SELECT with CTE',
         'WITH TopArtists AS (SELECT ArtistId, COUNT(*) AS n FROM Album GROUP BY ArtistId) '
         'SELECT ar.Name, ta.n FROM Artist ar '
         'JOIN TopArtists ta ON ar.ArtistId=ta.ArtistId LIMIT 3;', True),
        ('Two SELECTs — must BLOCK',
         'SELECT * FROM Artist; SELECT * FROM Album;', False),
    ]

    print(DIVIDER)
    print('Required tests:')
    req = [_run_test(*t) for t in REQUIRED]
    print()
    print('Edge-case tests:')
    edge = [_run_test(*t) for t in EDGE]

    all_results = req + edge
    print()
    print(DIVIDER)
    print(f'Required   : {sum(req)}/{len(req)} passed')
    print(f'Edge-cases : {sum(edge)}/{len(edge)} passed')
    print(f'TOTAL      : {sum(all_results)}/{len(all_results)} passed')
    sys.exit(0 if all(all_results) else 1)
