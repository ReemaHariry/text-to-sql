

"""sql_engine.py howa el brain / pipeline beta3 el Text-to-SQL app.

Ya3ny byakhod user question

w yemshi bel flow da:

question
-> SQL_PROMPT
-> Groq LLM
-> SQLResponseParser
-> validate_sql from safety.py
-> EXPLAIN dry-run
-> execute_sql on SQLite
-> pandas DataFrame
-> grounded explanation"""

try:
    import pandas as pd
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', 120)
    print('[OK] pandas imported.')
except ImportError as e:
    print(f'[ERROR] pandas not found: {e}')

try:
    from langchain_core.output_parsers import BaseOutputParser
    from langchain_core.runnables import Runnable
    print('[OK] langchain_core imported.')
except ImportError as e:
    print(f'[ERROR] langchain_core not found: {e}')

try:
    from langchain_groq import ChatGroq
    print('[OK] langchain_groq imported.')
except ImportError as e:
    print(f'[ERROR] langchain_groq not found — run: pip install langchain-groq')

# Check API key early
GROQ_API_KEY = os.environ.get('GROQ_API_KEY', '')
if GROQ_API_KEY:
    print(f'[OK] GROQ_API_KEY found (starts with {GROQ_API_KEY[:8]}...).')
else:
    print('[WARNING] GROQ_API_KEY not set. Set it as an environment variable before running.')
    

print('[INFO] Ready to load notebooks.')


#Load Schema & Prompt from Sibling Modules
print("=== Cell 2: Load Schema & Prompt from Sibling Modules ===")

try:
    print('[INFO] Importing db_setup ...')
    from db_setup import DB_FILENAME as DB_FILE, DB_SCHEMA
    print(f'[OK] DB_FILE   = {DB_FILE}')
    print(f'[OK] DB_SCHEMA = {len(DB_SCHEMA)} chars, {len(DB_SCHEMA.splitlines())} tables.')
except Exception as e:
    print(f'[ERROR] db_setup import failed: {e}')
    DB_FILE   = 'Chinook_Sqlite.sqlite'
    DB_SCHEMA = ''

try:
    print('[INFO] Importing prompt_templates ...')
    from prompt_templates import SQL_PROMPT
    print(f'[OK] SQL_PROMPT loaded — variables: {SQL_PROMPT.input_variables}')
except Exception as e:
    print(f'[ERROR] prompt_templates import failed: {e}')
    SQL_PROMPT = None


# Initialize Groq LLM
print("=== Cell 3: Initialize Groq LLM ===")

# TEMPERATURE = 0.0 ya3ny khaly el model deterministic as much as possible. 
# Fe SQL, da important 3ashan mesh 3ayzeen creativity; 3ayzeen stable correct query
MODEL_NAME  = 'llama-3.3-70b-versatile'   
TEMPERATURE = 0.0                          



'''
build_llm hya function mas2oola enha te create el LLM object elly hanestakhdemo fe generating SQL. 
Hya betakhod model name, temperature, w optional api key. Law enty ba3atty api key lel function, hya testakhdemha; law ma ba3attysh, hya tedawar 3ala GROQ_API_KEY fe environment variables.
Law mafesh key, hya te raise error 3ashan men gher API key el model mesh hayeshtaghal. 
Ba3d ma tela2y el key, hya teraga3 ChatGroq object using el selected model, api key, w temperature.
El temperature hena 0.0 3ashan el output yeb2a stable w predictable,
w da important fe SQL 3ashan mesh 3ayzeen creativity, 3ayzeen query sa7 w consistent.

'''

def build_llm(
    model: str       = MODEL_NAME,
    temperature: float = TEMPERATURE,
    api_key: Optional[str] = None,
) -> ChatGroq:
    """Instantiate a ChatGroq LLM; swap body to change provider."""
    resolved_key = api_key or os.environ.get('GROQ_API_KEY', '')
    if not resolved_key:
        raise EnvironmentError(
            'GROQ_API_KEY is not set.\n'
            'Set it with: os.environ["GROQ_API_KEY"] = "gsk_..."'
        )
    return ChatGroq(model=model, api_key=resolved_key, temperature=temperature)

try:
    llm = build_llm()
    print(f'[OK] LLM initialised — model: {MODEL_NAME}, temperature: {TEMPERATURE}')
except Exception as e:
    llm = None
    print(f'[ERROR] LLM init failed: {e}')


# Output Parser
print("=== Cell 4: Output Parser ===")

# Da bydefin el output parser elly hayet7at fe el LCEL chain ba3d el LLM. El goal enna ne5rog el SQL code
_SQL_BLOCK_RE = re.compile(r'```sql\s*(.*?)\s*```', re.DOTALL | re.IGNORECASE)


'''
SQLResponseParser hya custom parser class ma3moola 3ashan tefsel raw response elly rag3a mn el LLM le two clean parts: 
sql w explanation. El LLM momken yeraga3 text keteer feh markdown code block zay 
```sql, ba3den explanation. El parser byedawar 3ala SQL block using regex,
w law la2ah, yakhod el SQL elly gowwa el block bas.
Ba3den yakhod el text elly ba3d el block as explanation, 
w yenaddaf meno kelmet Explanation w ay markdown stars.
Law el LLM marega3sh SQL block, el parser ye warn w ye3amel el full response ka SQL fallback,
bas ba3d keda safety module hayvalidate it. 
El output beta3 el parser byeb2a dictionary feha sql w explanation, 
w da bysahal 3ala el pipeline enha te validate el SQL alone w te3red el explanation lel user.
'''

class SQLResponseParser(BaseOutputParser):
    """Extract sql and explanation fields from the LLM's raw response string."""

    def parse(self, text: str) -> dict:
        """Return {'sql': str, 'explanation': str} from a raw LLM response."""
        match = _SQL_BLOCK_RE.search(text)
        if match:
            sql         = match.group(1).strip()
            after_block = text[match.end():].strip()
        else:
            
            print('[WARNING] No ```sql``` block found — treating full response as SQL.')
            sql         = text.strip()
            after_block = ''

        
        explanation = re.sub(r'\*{1,2}Explanation:\*{1,2}\s*', '', after_block).strip()
        explanation = explanation.lstrip(':').strip()

        return {
            'sql':         sql,
            'explanation': explanation or '(no explanation provided)',
        }

    @property
    def _type(self) -> str:
        """Unique identifier for this output parser type."""
        return 'sql_response_parser'

try:
    output_parser = SQLResponseParser()
    # Quick unit test
    _sample = '```sql\nSELECT * FROM Artist LIMIT 5;\n```\n\n**Explanation:** Fetches 5 artists.'
    _result = output_parser.parse(_sample)
    print(f'[OK] Parser test — sql: {_result["sql"][:40]}...')
    print(f'[OK] Parser test — explanation: {_result["explanation"]}')
except Exception as e:
    print(f'[ERROR] Output parser failed: {e}')

# Safety Validator 
print("=== Cell 5: Safety Validator ===")


'''
SafetyError hya custom exception class bet inherit mn ValueError,
w hya ma3moola 3ashan n3aber 3an ay problem related bel safety aw scope. 
Masalan law el LLM generated SQL dangerous, aw question out of scope, aw SQL mesh byreference ay Chinook table,
el code ye raise SafetyError. 
El benefit enna nfarra2 ben errors el safety w errors tanya zay SQLite syntax errors aw file not found. 
Fel pipeline, lama SafetyError tetla3, el query betetblock immediately w mesh benhawelsh nenafezha 3ala database,
3ashan da security decision mesh normal bug.
'''

class SafetyError(ValueError):
    """Raised when generated SQL violates the read-only safety policy."""


CHINOOK_TABLES: frozenset = frozenset({
    'ALBUM', 'ARTIST', 'CUSTOMER', 'EMPLOYEE', 'GENRE',
    'INVOICE', 'INVOICELINE', 'MEDIATYPE',
    'PLAYLIST', 'PLAYLISTTRACK', 'TRACK',
})
'''_references_chinook_table hya helper function betet2aked en el generated SQL actually byestakhdem table mn Chinook database. Hya betakhod SQL string, tehawelo uppercase, w testakhdem regex 3ashan tetla3 kol words elly gowwa el query. Ba3den te compare el words دي ma3 set esmha CHINOOK_TABLES, feha table names el sa7 zay ARTIST, ALBUM, TRACK, INVOICE, w keda. Law la2et at least one real Chinook table, teraga3 True; law mala2etsh, teraga3 False'''
def _references_chinook_table(sql: str) -> bool:
    """Return True if the SQL token stream contains at least one real Chinook table name."""
    tokens = set(re.findall(r'\b[A-Za-z_]+\b', sql.upper()))
    return bool(tokens & CHINOOK_TABLES)

try:
    from safety import validate_sql
    # Quick smoke test
    _ok, _msg = validate_sql('SELECT * FROM Artist;')
    assert _ok is True
    _ok2, _ = validate_sql('DROP TABLE Artist;')
    assert _ok2 is False
    print('[OK] validate_sql imported from safety.py — smoke tests passed.')
except Exception as e:
    print(f'[ERROR] Could not import validate_sql from safety.py: {e}')
  
  #validate_sql hya el main safety validation function elly gaya mn safety.py, w sql_engine.py byestakhdemha abl ma yenafez ay SQL. 
    def validate_sql(sql: str) -> tuple:
        import re
        forbidden = {'INSERT','UPDATE','DELETE','DROP','ALTER','CREATE','TRUNCATE'}
        tokens = set(re.findall(r'\b[A-Za-z_]+\b', sql.upper()))
        bad = forbidden & tokens
        if bad:
            return False, f'Forbidden keyword(s): {sorted(bad)}'
        first = next((t for t in re.findall(r'\b[A-Za-z]+\b', sql.upper())), None)
        if first != 'SELECT':
            return False, f"SQL does not begin with SELECT (found '{first}')"
        return True, 'OK'

#Build LCEL Chain
print(" Build LCEL Chain ===")

# Hena byeb2a 3andena el components el asasya: SQL_PROMPT, llm, output_parser.
# El goal enna nربطهم مع ba3d 3ashan question tadh5ol lel prompt, el prompt yrod SQL raw response,
#   w el output_parser yextract el SQL
try:
    if SQL_PROMPT is None:
        raise ValueError('SQL_PROMPT is None — Cell 2 must succeed first.')
    if llm is None:
        raise ValueError('llm is None — Cell 3 must succeed first.')

    chain = SQL_PROMPT | llm | output_parser

    print('[OK] LCEL chain assembled:')
    print('     SQL_PROMPT | ChatGroq (llama-3.3-70b-versatile) | SQLResponseParser')
    print(f'[INFO] Chain type: {type(chain).__name__}')
    print('[INFO] Input variables: schema, question')
    print('[INFO] Output keys    : sql, explanation')
except Exception as e:
    chain = None
    print(f'[ERROR] Chain assembly failed: {e}')

# SQL Executor
print("SQL Executor ===")

'''execute_sql hya function mas2oola 3an actual execution lel SQL 3ala SQLite database w teraga3 el result ka pandas DataFrame.
1-Awel haga betcheck en database file mawgood, law mesh mawgood raise FileNotFoundError. 
2-Ba3den betb 3la query: law mafهاش LIMIT w mesh aggregation query zay GROUP BY, COUNT, aw SUM, 
hya automatic tezawed LIMIT 100 3ashan el query materaga3sh rows kteer aw teb2a heavy. 
3-Ba3den tefta7 SQLite connection, te set progress handler as rough timeout protection, 
4-w nstkhdm pd.read_sql_query 3ashan tenafez query w teraga3 result fe table format.
5-Fel akher, hya te close connection fe finally 3ashan database connection يتقفل hata law حصل error.'''

def execute_sql(sql: str, db_file: str = DB_FILE, max_rows: int = 100) -> pd.DataFrame:
    """Execute a validated SELECT statement with auto-LIMIT and timeout."""
    if not os.path.exists(db_file):
        raise FileNotFoundError(f"Database file not found: '{db_file}'.")
        
    
    sql_upper = sql.upper()
    is_aggregation = 'GROUP BY' in sql_upper or 'COUNT(' in sql_upper or 'SUM(' in sql_upper
    
    if 'LIMIT' not in sql_upper and not is_aggregation:
        sql = sql.rstrip(';') + f"\nLIMIT {max_rows};"
        print(f"[OPTIMIZER] Auto-appended LIMIT {max_rows} to query.")

    conn = sqlite3.connect(db_file)
    
    # ── Timeout / Opcode limit for long queries ──
    def progress_handler():
        # Returning non-zero aborts the query immediately with OperationalError
        return 1
        
    # Trigger handler every 2,000,000 SQLite opcodes (acts as a rough ~1 sec timeout)
    conn.set_progress_handler(progress_handler, 2000000)

    try:
        df = pd.read_sql_query(sql, conn)
    finally:
        conn.close()
    return df

try:
    _test_df = execute_sql('SELECT COUNT(*) AS total FROM Artist;')
    print(f'[OK] execute_sql — test query returned: {_test_df.iloc[0, 0]} artists.')
except Exception as e:
    print(f'[ERROR] execute_sql test failed: {e}')


#run_query() — Main Pipeline Function
print("run_query() — Main Pipeline Function ===")

DIVIDER = '─' * 65


'''
explain_results hya function bet generate final grounded explanation ba3d ma el query تتنفذ w el data terga3. Hya betakhod original question, approved SQL, w DataFrame el result. Awel haga betakhod first 5 rows mn result using df.head(5), aw law result empty betكتب No results found. Ba3den tebni prompt lel LLM feh el question, el SQL query, w sample mn actual retrieved results. El goal hena en el LLM mayشرحش بشكل generic bas, la2 يشرح بناء على el data elly رجعت فعلا mn database. Fel akher, hya تنادي llm.invoke(prompt).content w teraga3 concise plain-English explanation without SQL
'''

def explain_results(question: str, sql: str, df: pd.DataFrame) -> str:
    """Uses the LLM to generate a grounded explanation after the data is retrieved."""
    
    data_sample = df.head(5).to_string(index=False) if not df.empty else "No results found."
    
    prompt = (
        "You are a helpful data analyst. Explain how the following SQL query answers the user's question, "
        "and summarize the actual results retrieved from the database.\n\n"
        f"Question: {question}\n\n"
        f"SQL Query:\n```sql\n{sql}\n```\n\n"
        f"Results (First 5 rows):\n{data_sample}\n\n"
        "Provide a concise, plain-English explanation. Do not output any SQL."
    )
    
    print(f'[EXPLAINER] Generating grounded explanation based on actual results...')
    response = llm.invoke(prompt).content
    return response.strip()

'''
generate_sql_only hya awel nos mn main pipeline, w role beta3ha enha te generate SQL, te validate it, w teعمل dry-run, bas لسه mesh بتنفذ final query لل user. Hya betakhod question w tebda retry loop up to 3 attempts. Fe kol attempt, hya تنادي el LangChain chain: SQL_PROMPT | llm | output_parser, w ده يرجع SQL w initial explanation. Ba3den betcheck law el model قال CANNOT_ANSWER, w sa3etha تعتبر el question out of scope w ترمي SafetyError. Ba3den betcheck en SQL byreference real Chinook table using _references_chinook_table. Ba3den tenady validate_sql 3ashan تتأكد en query SELECT only w safe. Ba3den teعمل dry-run using EXPLAIN QUERY PLAN 3ashan SQLite يتأكد en syntax, tables, w columns صح mn gher ma نجيب actual results. Law dry-run fails بسبب SQLite error, hya تبعت el previous query w el error message lel LLM 3ashan يصلح query fe next attempt. Law kol checks pass, hya ترجع approved SQL w explanation.
'''


def generate_sql_only(question: str, db_file: str = DB_FILE, max_retries: int = 3) -> tuple:
    """Step 1: Generate and validate SQL using an EXPLAIN dry-run. Returns (sql, explanation)."""
    print(DIVIDER)
    print(f'[QUESTION]  {question}')
    
    current_prompt = question
    
    for attempt in range(1, max_retries + 1):
        try:
            if chain is None:
                raise RuntimeError('Chain is not initialised. Run Cell 6 first.')

            print(f'[LLM]       Calling {MODEL_NAME} (Attempt {attempt}/{max_retries}) ...')
            response    = chain.invoke({'schema': DB_SCHEMA, 'question': current_prompt})
            sql         = response['sql']
            explanation = response['explanation'] # Ungrounded initial explanation
            
            print(f'[SQL]       {sql[:80].strip()}...' if len(sql) > 80 else f'[SQL]       {sql.strip()}')

            raw_sql_upper = sql.strip().upper()
            if raw_sql_upper.startswith('CANNOT_ANSWER'):
                # Extract the human-readable reason after the colon
                reason_text = sql.strip()[len('CANNOT_ANSWER'):].lstrip(':').strip()
                friendly = reason_text if reason_text else "This question is not related to the Chinook Music Store database."
                print(f'[OUT-OF-SCOPE] LLM refused: {friendly}')
                raise SafetyError(f"OUT_OF_SCOPE: {friendly}")

            
            if not _references_chinook_table(sql):
                print('[HALLUCINATION] SQL references no Chinook table — rejecting.')
                raise SafetyError(
                    "OUT_OF_SCOPE: The question does not appear to be about the "
                    "Chinook Music Store database. Please ask about music, sales, "
                    "customers, or employees."
                )

            # ── Safety validation (via safety.py validate_sql)
            is_safe, reason = validate_sql(sql)
            if not is_safe:
                print(f'[BLOCKED]   {reason}')
                raise SafetyError(reason)
            print('[SAFETY]    OK — query passed read-only check.')

            # ── Dry Run Validation (Option B)
            print('[VALIDATION] Performing dry run (EXPLAIN) to check syntax...')
            execute_sql(f"EXPLAIN QUERY PLAN {sql}", db_file=db_file)
            print('[VALIDATION] OK — syntax and schema are valid.')
            
            print(DIVIDER)
            return sql, explanation

        except sqlite3.Error as e:
            print(f'[ERROR]     SQL validation failed: {e}')
            if attempt < max_retries:
                print(f'[REPAIR]    Sending error back to LLM to fix query...')
                current_prompt = (
                    f"Original question: {question}\n\n"
                    f"Your previous query:\n```sql\n{sql}\n```\n\n"
                    f"Failed with SQLite error: {e}\n\n"
                    f"Please review the schema carefully and provide a corrected SQL query."
                )
            else:
                print(f'[FAIL]      Max retries ({max_retries}) reached. Query repair failed.')
                print(f'[FAIL]      Offending SQL:\n{sql}')
                raise

        except SafetyError:
            raise
        except FileNotFoundError as e:
            print(f'[ERROR] Database not found: {e}')
            raise
        except Exception as e:
            print(f'[ERROR] Unexpected error: {e}')
            raise
        
'''execute_query_only hya tany nos mn main pipeline, w hya بتشتغل ba3d ma generate_sql_only تكون already طلعت SQL approved w safe. Hya بتاخد original question w approved SQL, ba3den تنادي execute_sql 3ashan تنفذ query 3ala SQLite w ترجع DataFrame. Ba3den تطبع عدد rows w columns elly رجعوا, w تنادي explain_results 3ashan te generate final grounded explanation based on actual data sample. Fel akher ترجع tuple feh grounded_explanation w df. Ya3ny function دي هي مرحلة execution w final response, بينما generate_sql_only هي مرحلة generation w validation.'''

def execute_query_only(question: str, sql: str, db_file: str = DB_FILE) -> tuple:
    """Step 2: Execute the approved SQL and generate grounded explanation. Returns (explanation, df)."""
    print(DIVIDER)
    print(f'[EXECUTE]   Running approved SQL...')
    
    df = execute_sql(sql, db_file=db_file)
    print(f'[SUCCESS]   {len(df)} row(s), {len(df.columns)} column(s) returned.')
    
    grounded_explanation = explain_results(question, sql, df)
    print(DIVIDER)
    return grounded_explanation, df

print('[OK] run_query() defined and ready with Table Retrieval & Repair Loop.')
print('[INFO] Usage:')
print('       sql, explanation, df = run_query("Your question here")')
print('       display(df)')


#  Live Demo — Test Questions
print(" Live Demo — Test Questions ===")

TEST_QUESTIONS = [
    'List the top 3 genres by number of tracks.',
    'Which employee has the most customers assigned to them? Show their full name and count.',
    'Show the total revenue per country, ordered by revenue descending, limited to 5.',
]

for i, question in enumerate(TEST_QUESTIONS, start=1):
    print(f'\n>>> Test {i}/{len(TEST_QUESTIONS)}')
    try:
        # Step 1: Generate and dry-run validate SQL
        sql, explanation = generate_sql_only(question)
        print(f'\nSQL:\n{sql}')
        print(f'\nInitial Explanation:\n{explanation}')

        # Step 2: Execute and get grounded explanation
        grounded_explanation, df = execute_query_only(question, sql)
        print(f'\nGrounded Explanation:\n{grounded_explanation}')
        print(f'\nResults ({len(df)} rows):')
        print(df.to_string(index=False))

    except SafetyError as e:
        print(f'[BLOCKED] Query rejected by safety module: {e}')
    except Exception as e:
        print(f'[SKIP] Test {i} failed: {e}')

print('\n=== All tests complete ===')
