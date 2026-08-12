
# ── Imports w Dependencies ──
# hena bna3mel import lel libraries el asasya
# (here we import the essential libraries)
''''''
import os
import time
import csv
import traceback
from datetime import datetime

# bna3mel try/except 3ashan law el library msh mawgoda nwareh el user yenstalha
# (we use try/except so if the library is not found we tell the user to install it)
try:
    import gradio as gr
except ImportError as exc:
    raise ImportError("gradio is required — run: pip install gradio") from exc

try:
    import pandas as pd
except ImportError as exc:
    raise ImportError("pandas is required — run: pip install pandas") from exc

# bna3mel import lel functions el asasya mn sql_engine
# (we import the main functions from sql_engine)
try:
    from sql_engine import generate_sql_only, execute_query_only, SafetyError
except ImportError as exc:
    raise ImportError(
        "[app] Could not import from sql_engine.py.\n"
        "Ensure sql_engine.py, db_setup.py, and prompt_templates.py are in the same directory."
    ) from exc


# ── Constants w Configuration ──
# hena bn3aref el constants el hat7kom el app
# (here we define the constants that will control the app)

APP_TITLE       = "🎵 Chinook Music Store — Text-to-SQL"
APP_DESCRIPTION = (
    "Ask any question about the **Chinook Music Store** database in plain English. "
    "The AI will generate a safe SQL query for your review. Once approved, you can execute it."
)

# lista bel as2ela el examples 3ashan el user yeshof amthelah
# (list of example questions so the user can see examples)
EXAMPLE_QUESTIONS = [
    ["List the top 5 best-selling artists by total tracks sold."],
    ["Which customers have spent more than $40 in total? Show their full name and total spent."],
    ["Show the top 3 genres by number of tracks."],
    ["Which employee has the most customers assigned to them?"],
    ["Show total revenue per country, ordered by revenue descending, limited to 5."],
    ["List all albums by AC/DC."],
    ["How many tracks are in the Jazz genre?"],
    ["What are the 10 longest tracks in the database? Show name, album, and duration in minutes."],
]

# placeholders lel UI elements
# (placeholders for UI elements)
SQL_PLACEHOLDER    = "-- Your generated SQL will appear here"
EXPL_PLACEHOLDER   = "The explanation will appear here."
STATUS_PLACEHOLDER = "Ready — enter a question and click Generate SQL."
EMPTY_DF = pd.DataFrame({"results": ["No query run yet."]})

# makan el log file elly hat7fez feeh kol el queries
# (location of the log file that will save all queries)
LOG_FILE = os.path.join("logs", "query_log.csv")

# ── Logging Function ──
# el function de btsagel kol el queries fel CSV file 3ashan el auditing
# (this function logs all queries in a CSV file for auditing)
def log_interaction(question: str, sql: str, status: str, execution_time: float = 0.0):
    """Log the query attempt to logs/query_log.csv for auditing."""
    # bn3mel folder logs law msh mawgod
    # (we create logs folder if it doesn't exist)
    os.makedirs("logs", exist_ok=True)
    file_exists = os.path.exists(LOG_FILE)
    
    # bnfta7 el file w bn3mel append lel data el gededa
    # (we open the file and append the new data)
    with open(LOG_FILE, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        # law el file msh mawgod, bnkteb el headers
        # (if the file doesn't exist, we write the headers)
        if not file_exists:
            writer.writerow(["Timestamp", "Question", "Generated_SQL", "Status", "Execution_Time_sec"])
        
        # bnkteb el row el gedeed bel timestamp w kol el details
        # (we write the new row with timestamp and all details)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        writer.writerow([timestamp, question, sql, status, f"{execution_time:.3f}"])


# ── Step 1: Generate SQL Handler ──
# el function de bta3mel generate lel SQL mn el question bta3 el user
# (this function generates SQL from the user's question)
def handle_generate(question: str):
    """Step 1: Validate input, reject ambiguity, and generate SQL (Dry Run)."""
    # bn3mel check law el question fadya
    # (we check if the question is empty)
    if not question or not question.strip():
        return SQL_PLACEHOLDER, EXPL_PLACEHOLDER, EMPTY_DF, "⚠️ Please enter a question before submitting.", gr.update(interactive=False)
        
    # bn3mel detection lel as2ela el ghameeda aw el 2asera gdan
    # (we detect vague or very short questions)
    words = question.strip().split()
    if len(words) < 3:
        status = "⚠️ Your question is too broad or ambiguous. Try specifying what data you want (e.g. 'Show total sales by country')."
        log_interaction(question, "", "BLOCKED_AMBIGUOUS")
        return SQL_PLACEHOLDER, EXPL_PLACEHOLDER, EMPTY_DF, status, gr.update(interactive=False)

    # bn3mel try 3ashan law fe error namseko
    # (we use try to catch any errors)
    try:
        # bn2ees el wa2t 2abl w ba3d el generation
        # (we measure time before and after generation)
        t0 = time.time()
        sql, explanation = generate_sql_only(question.strip())
        t1 = time.time()
        
        # law na7 el generation, bnwareh el user w bn3mel log
        # (if generation succeeds, we show the user and log it)
        status = f"✅ SQL generated successfully in {t1-t0:.2f}s. Review the query and click 'Execute Query' to fetch results."
        log_interaction(question, sql, "GENERATED_DRY_RUN", t1-t0)
        
        return sql, explanation, EMPTY_DF, status, gr.update(interactive=True)

    # law fe safety error (ya3ni el SQL msh safe)
    # (if there's a safety error, meaning the SQL is not safe)
    except SafetyError as exc:
        msg = str(exc)
        if msg.startswith("OUT_OF_SCOPE:"):
            # law el so2al msh 3an el database aslan
            # (if the question is not about the database at all)
            friendly_reason = msg[len("OUT_OF_SCOPE:"):].strip()
            status = f"🤷 Out of scope — {friendly_reason}"
        else:
            status = "🚫 Safety block — the generated SQL was rejected because it contains a forbidden operation."
        log_interaction(question, "", f"BLOCKED: {msg}")
        return SQL_PLACEHOLDER, EXPL_PLACEHOLDER, EMPTY_DF, status, gr.update(interactive=False)
        
    # law fe ay error tani
    # (if there's any other error)
    except Exception as exc:
        print(f"[DEVELOPER LOG] Error during generation:\n{traceback.format_exc()}")
        log_interaction(question, "", f"ERROR: {exc}")
        return SQL_PLACEHOLDER, EXPL_PLACEHOLDER, EMPTY_DF, "❌ Sorry, I could not generate a valid SQL query for this question. Please try rephrasing your request.", gr.update(interactive=False)


# ── Step 2: Execute SQL Handler ──
# el function de btn2ez el SQL elly el user wafe2 3aleeh
# (this function executes the SQL that the user approved)
def handle_execute(question: str, sql: str):
    """Step 2: Execute the approved SQL against the database."""
    # bn3mel check law mafesh SQL 3ashan nenfzo
    # (we check if there's no SQL to execute)
    if not sql or sql == SQL_PLACEHOLDER:
        return EXPL_PLACEHOLDER, EMPTY_DF, "⚠️ No valid SQL to execute."
        
    try:
        # bn2ees el wa2t w bnenfez el query
        # (we measure time and execute the query)
        t0 = time.time()
        grounded_explanation, df = execute_query_only(question, sql)
        t1 = time.time()
        
        # bn3mel format 7elw lel status message
        # (we format a nice status message)
        row_word = "row" if len(df) == 1 else "rows"
        col_word = "column" if len(df.columns) == 1 else "columns"
        status = f"✅ Success — query executed in {t1-t0:.2f}s. Returned {len(df)} {row_word} across {len(df.columns)} {col_word}."
        
        # bn3mel log lel success
        # (we log the success)
        log_interaction(question, sql, "EXECUTED_SUCCESS", t1-t0)
        return grounded_explanation, df, status

    # law fe error fel execution
    # (if there's an error in execution)
    except Exception as exc:
        print(f"[DEVELOPER LOG] Error during execution:\n{traceback.format_exc()}")
        log_interaction(question, sql, f"EXECUTE_ERROR: {exc}")
        return EXPL_PLACEHOLDER, EMPTY_DF, "❌ Execution failed. The database encountered an error while processing the request."


# ── UI Builder Function ──
# el function de btetbni el interface el graphical bta3 el app
# (this function builds the graphical interface of the app)
def build_ui() -> gr.Blocks:
    # CSS 3ashan el styling w el colors
    # (CSS for styling and colors)
    css = """
    body, .gradio-container { font-family: 'Inter', sans-serif; }
    #app-header { text-align: center; padding: 1.5rem 1rem 0.5rem; background: linear-gradient(135deg, #1a1a2e 0%, #16213e 60%, #0f3460 100%); border-radius: 12px; margin-bottom: 1rem; color: #e0e0e0; }
    #app-header h1 { color: #e2c97e; font-size: 2rem; margin: 0; }
    #app-header p  { color: #a0b4c8; margin: 0.4rem 0 0; font-size: 0.95rem; }
    #generate-btn { background: linear-gradient(90deg, #e2c97e, #c9a84c); color: #1a1a2e; font-weight: 700; border: none; }
    #execute-btn { background: linear-gradient(90deg, #4caf50, #2e7d32); color: white; font-weight: 700; border: none; }
    """

    # bnebda neb with el Gradio Blocks
    # (we start building with Gradio Blocks)
    with gr.Blocks(title=APP_TITLE, css=css) as app:
        # el header bta3 el app
        # (the app header)
        gr.HTML(f'<div id="app-header"><h1>{APP_TITLE}</h1><p>{APP_DESCRIPTION}</p></div>')

        # el row el feeha el question box w el buttons
        # (the row containing the question box and buttons)
        with gr.Row():
            with gr.Column(scale=5):
                question_box = gr.Textbox(label="Your Question", placeholder="e.g. Which artist has the most albums?", lines=2)
            with gr.Column(scale=1, min_width=120):
                generate_btn = gr.Button("1. Generate SQL", elem_id="generate-btn", size="lg")
                execute_btn = gr.Button("2. Execute Query", elem_id="execute-btn", size="lg", interactive=False)

        # el status box elly bywareh el 7ala
        # (the status box that shows the state)
        status_box = gr.Textbox(label="Status", value=STATUS_PLACEHOLDER, interactive=False, lines=2)

        # el row el feeha el SQL w el explanation
        # (the row containing the SQL and explanation)
        with gr.Row():
            with gr.Column(scale=3):
                sql_box = gr.Code(label="Generated SQL", value=SQL_PLACEHOLDER, language="sql", interactive=False)
            with gr.Column(scale=2):
                explanation_box = gr.Textbox(label="Explanation", value=EXPL_PLACEHOLDER, interactive=False, lines=8)

        # el table elly hat3red el results
        # (the table that will display the results)
        result_table = gr.DataFrame(value=EMPTY_DF, label="Query Results", interactive=False, wrap=True)

        # el examples 3ashan el user yeshof amthelah
        # (the examples so the user can see examples)
        gr.Examples(examples=EXAMPLE_QUESTIONS, inputs=[question_box], label="💡 Example Questions")

        # bnrabet el buttons bel functions (event handlers)
        # (we connect the buttons to the functions - event handlers)
        generate_outputs = [sql_box, explanation_box, result_table, status_box, execute_btn]
        generate_btn.click(fn=handle_generate, inputs=[question_box], outputs=generate_outputs)
        
        execute_outputs = [explanation_box, result_table, status_box]
        execute_btn.click(fn=handle_execute, inputs=[question_box, sql_box], outputs=execute_outputs)

    return app


# ── Main Entry Point ──
# el part da byet3amal bas law shaghalena el file directly
# (this part runs only if we run the file directly)
if __name__ == "__main__":
    print("=== app.py — Chinook Text-to-SQL Gradio App (Two-Step Mode) ===")
    print()

    # bn3mel pre-flight checks 3ashan nshof kol 7aga tamam
    # (we do pre-flight checks to see if everything is okay)
    try:
        from db_setup import DB_FILE, DB_SCHEMA
        db_exists = os.path.exists(DB_FILE)
        api_set   = bool(os.environ.get("GROQ_API_KEY", ""))

        print(f"  Database  : {DB_FILE}  ({'found ✓' if db_exists else 'NOT FOUND ✗'})")
        print(f"  Schema    : {len(DB_SCHEMA)} chars, {len(DB_SCHEMA.splitlines())} tables")
        print(f"  API Key   : {'set ✓' if api_set else 'NOT SET ✗  — set GROQ_API_KEY before submitting queries'}")
        print()

        # law fe 7aga na2sa bnwareh warnings
        # (if something is missing we show warnings)
        if not db_exists:
            print("[WARNING] Database file missing — run db_setup.ipynb Cell 2 first.")
        if not api_set:
            print("[WARNING] GROQ_API_KEY not set — queries will fail at the LLM step.")
            
    except ImportError:
        print("[WARNING] Pre-flight checks bypassed. Ensure db_setup.py is available.")

    print("[INFO] Launching Gradio app...")
    print()

    # bneb3at el app w nshaghalha
    # (we build the app and launch it)
    try:
        demo = build_ui()
        demo.launch(
            server_name="127.0.0.1",
            server_port=7860,
            share=False,            
            show_error=False,       
        )
    except Exception as exc:
        print(f"[ERROR] Failed to launch app: {exc}")
        raise



'''
El file da howa `app.py`, 
ya3ny el face beta3 el project wel entry point elly el user byfta7o 3ashan yestakhdem el Text-to-SQL system mn Gradio UI. 
awel haga bydefine constants lel app zay title, description, example questions, placeholders, empty dataframe, w path beta3 `query_log.csv`.
Ba3den fe `log_interaction`, kol question w generated SQL w status w execution time bytetsagelo fe CSV file for auditing. 
Ba3den `handle_generate` betشتغل lama user yedos 
“Generate SQL”: betcheck en question mesh fadya
ba3den tenady `generate_sql_only` 3ashan el engine ygenerate SQL 
, ba3den teraga3 SQL, explanation, status message, w te enable execute button;
law fe safety error aw out-of-scope question, betblock w teraga3 friendly status. 
Ba3den `handle_execute` betشتغل lama user yedos “Execute Query”: betakhod el SQL el generated w tenady `execute_query_only`, 
fa el query تتنفذ 3ala SQLite, result yerga3 DataFrame, 
w explanation grounded based on actual results.
Ba3den `build_ui` bybni Gradio Blocks interface: question textbox, Generate SQL button, Execute Query button initially disabled, 
status box, SQL code box, explanation box, results table, w example questions,w byربط buttons bel handlers. 
Fel akher, law shaghalna el file directly, el `main` part byعمل pre-flight checks 3ala database, schema, w API key, w ba3den bylaunch el app. 

'''
