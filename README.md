# Text-to-SQL

A production-ready application that converts natural language questions into SQL queries using Large Language Models (LLMs). Built with **LangChain**, **Groq API**, and **Gradio**, this project provides a safe, interactive interface for querying the Chinook music store database.

## 🎯 Overview

This project implements a **two-step Text-to-SQL pipeline** with built-in safety validation. Users can ask questions in plain English about the Chinook music database, and the system generates SQL queries that are reviewed before execution. The application enforces read-only operations and includes comprehensive error handling and logging.

## ✨ Features

- **Natural Language to SQL Translation** - Convert plain English questions into syntactically correct SQL
- **Two-Step Execution Flow** - Review generated SQL before execution for transparency and safety
- **Safety Validation** - Enforces read-only operations (blocks INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, TRUNCATE)
- **Interactive Web Interface** - Built with Gradio for easy browser-based interaction
- **Few-Shot Prompt Engineering** - Uses carefully crafted examples to guide the LLM
- **Schema-Aware Generation** - Leverages the Chinook database schema for accurate query generation
- **Automatic Logging** - All queries are logged with timestamps and execution status
- **Result Explanation** - Provides plain-English explanations of query results
- **Query Repair Loop** - Automatically retries and fixes SQL syntax errors
- **Evaluation Framework** - Includes 20 test cases across simple, intermediate, and advanced queries

## 🛠️ Technologies Used

### Core Technologies
- **Python 3.10+**
- **LangChain** - LLM orchestration and prompt management
- **LangChain-Groq** - Integration with Groq's inference API
- **Groq API** - Fast LLM inference using `llama-3.3-70b-versatile`
- **Gradio** - Web-based user interface
- **SQLite** - Chinook database backend

### Key Libraries
- **pandas** - Data manipulation and result presentation
- **sqlparse** - SQL validation and parsing
- **sqlite3** - Database connectivity

### Database
- **Chinook Database** - Sample music store database with 11 tables
  - 275 artists, 347 albums, 3,503 tracks
  - 59 customers, 412 invoices across 2009-2013
  - Complete music store schema with sales data

## 🔄 How It Works

```
User's Natural Language Question
    "Which artist has the most albums?"
              ↓
    Schema Context Loading
    (Chinook database structure)
              ↓
    Few-Shot Prompt Construction
    (System prompt + examples + user question)
              ↓
    LLM Generation (Groq API)
    (llama-3.3-70b-versatile)
              ↓
    Output Parsing
    (Extract SQL + explanation)
              ↓
    Safety Validation
    (Read-only check, forbidden keyword scan)
              ↓
    Dry Run Validation
    (EXPLAIN QUERY PLAN check)
              ↓
    User Review & Approval
    (Display SQL in UI)
              ↓
    Query Execution
    (Run against Chinook database)
              ↓
    Grounded Explanation
    (LLM explains results based on actual data)
              ↓
    Result Display
    (Table format in Gradio UI)
```

## 📁 Project Structure

```
text-to-sql/
├── app.py                      # Gradio web application (main entry point)
├── sql_engine.py               # LLM pipeline: generation + execution logic
├── prompt_templates.py         # Few-shot prompt templates with examples
├── db_setup.py                 # Database download and schema extraction
├── safety.py                   # SQL validation and safety checks
├── build_evaluation.py         # Evaluation suite (20 test cases)
├── fix_evaluation.py           # Manual evaluation review tool
├── evaluation.csv              # Evaluation results with semantic verdicts
├── Schema Description.txt      # Human-readable database schema
├── Chinook_Sqlite.sqlite       # SQLite database (auto-downloaded)
├── logs/
│   └── query_log.csv          # Audit log of all queries
├── Chinook_Text_to_SQL_Report.pdf  # Project report
├── Project_Brief_Text_to_SQL.pdf   # Project brief
└── README.md                   # This file
```

### Key Files Explained

- **`app.py`** - Launches the Gradio interface with two-step workflow
- **`sql_engine.py`** - Core pipeline: LLM invocation, query repair, execution
- **`prompt_templates.py`** - System prompt with schema injection and few-shot examples
- **`db_setup.py`** - Downloads Chinook database and generates compact schema representation
- **`safety.py`** - Multi-layer validation using sqlparse to enforce read-only queries
- **`build_evaluation.py`** - Runs 20 test questions and compares results
- **`evaluation.csv`** - Test results: 18/20 semantic PASS (90% accuracy)

## 🚀 Installation

### Prerequisites
- Python 3.9 or higher
- A Groq API key (free at [console.groq.com](https://console.groq.com))

### Setup Steps

1. **Clone the repository**
   ```bash
   git clone https://github.com/ReemaHariry/text-to-sql.git
   cd text-to-sql
   ```

2. **Install dependencies**
   ```bash
   pip install gradio langchain langchain-core langchain-groq langchain-community pandas sqlparse
   ```

3. **Get your Groq API key**
   - Sign up at [console.groq.com](https://console.groq.com)
   - Create an API key (starts with `gsk_...`)

4. **Set the API key**

   **Windows (Command Prompt):**
   ```cmd
   set GROQ_API_KEY=gsk_your_key_here
   ```

   **Windows (PowerShell):**
   ```powershell
   $env:GROQ_API_KEY = "gsk_your_key_here"
   ```

   **Mac/Linux:**
   ```bash
   export GROQ_API_KEY=gsk_your_key_here
   ```

   > ⚠️ **Important:** Set the API key in the same terminal where you'll run the app

5. **Run the application**
   ```bash
   python app.py
   ```

6. **Open in browser**
   - The app will start on `http://127.0.0.1:7860`
   - Open this URL in your browser

## 💻 Usage

### Basic Workflow

1. **Enter your question** in plain English
   ```
   Example: "Which artist has the most albums?"
   ```

2. **Click "1. Generate SQL"**
   - The LLM generates SQL and an explanation
   - The query is validated but **not yet executed**

3. **Review the generated SQL**
   - Check the query for correctness
   - Read the explanation

4. **Click "2. Execute Query"**
   - The query runs against the database
   - Results appear in a table
   - A grounded explanation (based on actual data) is displayed

### Example Queries

| Difficulty | Question | Generated SQL (Example) |
|-----------|----------|------------------------|
| **Simple** | How many artists are in the database? | `SELECT COUNT(*) AS TotalArtists FROM Artist;` |
| **Intermediate** | Which albums were released by AC/DC? | `SELECT al.Title FROM Album al JOIN Artist ar ON al.ArtistId = ar.ArtistId WHERE ar.Name = 'AC/DC';` |
| **Advanced** | Which 10 artists have generated the most total revenue? | `SELECT ar.Name, ROUND(SUM(il.UnitPrice * il.Quantity), 2) AS TotalRevenue FROM InvoiceLine il JOIN Track t ON il.TrackId = t.TrackId JOIN Album al ON t.AlbumId = al.AlbumId JOIN Artist ar ON al.ArtistId = ar.ArtistId GROUP BY ar.ArtistId ORDER BY TotalRevenue DESC LIMIT 10;` |

### Safety Features

✅ **Allowed:** `SELECT` queries only  
🚫 **Blocked:** `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `TRUNCATE`  
🚫 **Blocked:** Multi-statement queries (SQL injection prevention)  
🚫 **Blocked:** Out-of-scope questions (non-database queries)

## 🧠 Model & AI Approach

### LLM Architecture
- **Model:** `llama-3.3-70b-versatile` via Groq API
- **Temperature:** 0.0 (deterministic output)
- **Provider:** Groq (optimized for fast inference)

### Prompt Engineering Strategy

1. **System Prompt with Schema Injection**
   - Complete database schema (11 tables) injected into context
   - Semantic descriptions for each table
   - Abbreviated column types for token efficiency

2. **Few-Shot Learning**
   - 3 carefully chosen examples (easy, medium, advanced)
   - Each example shows:
     - Natural language question
     - Correct SQL query
     - Plain-English explanation

3. **Safety Instructions**
   - Explicit rules: only SELECT allowed
   - Forbidden operations clearly listed
   - Out-of-scope detection with `CANNOT_ANSWER` response

4. **Response Format Enforcement**
   - SQL wrapped in markdown code block
   - Explanation in plain text
   - Structured output parsing

### Query Repair Loop

If the LLM generates syntactically incorrect SQL:
1. The error is caught via `EXPLAIN QUERY PLAN`
2. The error message is fed back to the LLM
3. The LLM attempts to fix the query
4. Maximum 3 retry attempts

### Validation Layers

| Layer | Mechanism | Purpose |
|-------|-----------|---------|
| **1. Schema Check** | Table name verification | Detect hallucinated table names |
| **2. Statement Type** | sqlparse type detection | Ensure SELECT-only |
| **3. Keyword Scan** | Token-level forbidden word scan | Defense in depth |
| **4. Dry Run** | EXPLAIN QUERY PLAN | Syntax validation |
| **5. Timeout** | Progress handler (2M opcodes) | Prevent long-running queries |

## 📊 Evaluation Results

**Test Suite:** 20 questions (5 simple, 7 intermediate, 6 advanced, 2 edge cases)

| Metric | Result |
|--------|--------|
| **Automated Pass Rate** | 40% (8/20) |
| **Semantic Pass Rate** | **90% (18/20)** |
| **Partial Success** | 10% (2/20) |
| **True Failures** | 10% (2/20) |

### Key Findings

- **Most "failures" were false positives** due to column alias differences
- **Semantic accuracy is high** - queries return correct data even if column names differ
- **2 genuine failures:**
  1. Revenue by country (wrong join logic)
  2. Average invoice per customer (misunderstood aggregation)

*Detailed results available in `evaluation.csv`*

## 🔒 Security & Safety

- **Environment Variables** - API keys never hardcoded
- **Read-Only Enforcement** - Multi-layer validation prevents data modification
- **SQL Injection Prevention** - Single-statement enforcement
- **Query Logging** - Complete audit trail in `logs/query_log.csv`
- **Timeout Protection** - Queries limited to ~1 second execution time

## 📝 Logging

All queries are automatically logged to `logs/query_log.csv` with:
- Timestamp
- User question
- Generated SQL
- Status (generated/executed/blocked)
- Execution time

Example log entry:
```csv
Timestamp,Question,Generated_SQL,Status,Execution_Time_sec
2026-08-12 14:30:15,"How many artists?","SELECT COUNT(*) FROM Artist;",EXECUTED_SUCCESS,0.023
```

## 🔮 Future Improvements

- [ ] Support for additional databases (PostgreSQL, MySQL, etc.)
- [ ] User authentication and multi-user support
- [ ] Query history with saved results
- [ ] Natural language explanations for complex JOINs
- [ ] Support for INSERT/UPDATE with admin approval workflow
- [ ] Interactive schema explorer
- [ ] Export results to CSV/Excel
- [ ] Voice input support
- [ ] Multi-language question support
- [ ] Fine-tuned model on domain-specific SQL patterns
- [ ] Caching for frequently asked questions

## 📄 License

This project is part of an academic assignment. Please refer to your institution's guidelines for usage and distribution.

## 👥 Contributors

- Student IDs: 20226139, 20227034, 20226141, 20226135

## 🙏 Acknowledgments

- **Chinook Database** - Sample database provided by [chinook-database](https://github.com/lerocha/chinook-database)
- **LangChain** - Framework for LLM application development
- **Groq** - Fast LLM inference API
- **Gradio** - Rapid prototyping of ML interfaces

---

**Project Status:** ✅ Production-ready with 90% semantic accuracy

For questions or issues, please open an issue on GitHub.
