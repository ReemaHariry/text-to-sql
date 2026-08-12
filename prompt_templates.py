
print("=== Cell 1: Imports & Environment Check ===")

"""
1-Byimport LangChain prompt tools
2-Byload DB_SCHEMA men db_setup.py
3-Bydefine few-shot examples
4-Bybuild final ChatPromptTemplate
5-Bytest prompt rendering abl ma nstakhdmo fe sql_engine.py

Ya3ny file da mesh byexecute SQL w mesh bycall el LLM.
Da bas byجهز el message el hayetb3at lel LLM."""


'''
Hena byhawel yimport classes men LangChain.
1-ChatPromptTemplate
Da bybni prompt lel chat model. Ya3ny prompt composed mn system message + human message + examples.

2-FewShotChatMessagePromptTemplate
Da byضيف examples lel model. Few-shot ya3ny “ana hawarilak examples, w enta emshi 3ala nafs style”.

3-System = instructions lel AI
4-Human = user question
5-AI = example answer men el AI
'''

try:
    from langchain_core.prompts import (
        ChatPromptTemplate,
        FewShotChatMessagePromptTemplate,
        HumanMessagePromptTemplate,
        SystemMessagePromptTemplate,
    )
    from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
    print("[OK] langchain_core imports successful.")
except ImportError as e:
    print(f"[ERROR] Import failed — did you run Cell 1 of db_setup.ipynb and restart the kernel? Details: {e}")

try:
    import sqlite3, os
    print("[OK] Standard library imports successful.")
except ImportError as e:
    print(f"[ERROR] Standard library import failed: {e}")

print("[INFO] All imports loaded. Ready to build prompt templates.")





# Load Database Schema from db_setup
print("=== Cell 2: Load Database Schema ===")

try:
    from db_setup import get_schema_context, DB_SCHEMA, DB_FILENAME as DB_FILE
    print(f"[OK] Schema loaded from db_setup ({len(DB_SCHEMA)} chars).")
    print("\nSchema preview (first 3 lines):")
    for line in DB_SCHEMA.splitlines()[:3]:
        print(" ", line)
    print("  ...")
except Exception as e:
    DB_SCHEMA = ""
    DB_FILE = "Chinook_Sqlite.sqlite"
    print(f"[ERROR] Could not load schema from db_setup: {e}")


# Define Few-Shot Examples
print("=== Cell 3: Define Few-Shot Examples ===")



FEW_SHOT_EXAMPLES = [
    # ── Easy ──
    {
        "question": "How many artists are there in the database?",
        "answer": (
            "```sql\n"
            "SELECT COUNT(*) AS TotalArtists\n"
            "FROM Artist;\n"
            "```\n"
            "\n"
            "**Explanation:** This query performs a simple count of all rows in the Artist table to find the total number of artists."
        ),
    },
    # ── Medium ──
    {
        "question": "Which customers have spent more than $40 in total? Show their full name and total spent.",
        "answer": (
            "```sql\n"
            "SELECT\n"
            "    c.FirstName || ' ' || c.LastName AS CustomerName,\n"
            "    ROUND(SUM(i.Total), 2)           AS TotalSpent\n"
            "FROM Customer c\n"
            "JOIN Invoice  i ON c.CustomerId = i.CustomerId\n"
            "GROUP BY c.CustomerId, c.FirstName, c.LastName\n"
            "HAVING TotalSpent > 40\n"
            "ORDER BY TotalSpent DESC;\n"
            "```\n"
            "\n"
            "**Explanation:** This query joins the Customer and Invoice tables to sum every invoice total "
            "per customer. The HAVING clause filters out anyone whose cumulative spending does not exceed "
            "$40, and the results are ordered from the highest spender downward."
        ),
    },
    # ── Advanced ──
    {
        "question": "List the top 5 best-selling artists by total tracks sold.",
        "answer": (
            "```sql\n"
            "SELECT\n"
            "    ar.Name        AS Artist,\n"
            "    COUNT(il.InvoiceLineId) AS TracksSold\n"
            "FROM InvoiceLine il\n"
            "JOIN Track      t  ON il.TrackId   = t.TrackId\n"
            "JOIN Album      al ON t.AlbumId    = al.AlbumId\n"
            "JOIN Artist     ar ON al.ArtistId  = ar.ArtistId\n"
            "GROUP BY ar.ArtistId, ar.Name\n"
            "ORDER BY TracksSold DESC\n"
            "LIMIT 5;\n"
            "```\n"
            "\n"
            "**Explanation:** This query joins InvoiceLine → Track → Album → Artist to count how many "
            "individual track purchases each artist has accumulated. The results are sorted in descending "
            "order and limited to the top 5 artists."
        ),
    }
]


try:
    print(f"[OK] {len(FEW_SHOT_EXAMPLES)} few-shot example(s) defined.")
    for i, ex in enumerate(FEW_SHOT_EXAMPLES, start=1):
        print(f"\n  Example {i}:")
        print(f"    Q: {ex['question']}")
        first_line = ex['answer'].splitlines()[0]
        print(f"    A: {first_line} ...")
except Exception as e:
    print(f"[ERROR] Failed to define few-shot examples: {e}")


# Build FewShotChatMessagePromptTemplate
print("=== Cell 4: Build FewShotChatMessagePromptTemplate ===")

try:
    '''Ya3ny kol example hayet7awel le conversation small: mabin el human (question) w el AI (answer). 
    Ba3den el few-shot template hayetجمع examples dol w yضيفhom lel prompt.'''
    
    example_prompt = ChatPromptTemplate.from_messages(
        [
            ("human", "{question}"),
            ("ai",    "{answer}"),
        ]
    )

    # FewShotChatMessagePromptTemplate da byجمع el examples w byضيفhom lel prompt.
    # Ya3ny hayet7awel kol example le conversation small (human + ai), ba3den hayetجمع el conversations dol w yضيفhom lel prompt template.
    few_shot_prompt = FewShotChatMessagePromptTemplate(
        example_prompt=example_prompt,
        examples=FEW_SHOT_EXAMPLES,
    )

    print("[OK] FewShotChatMessagePromptTemplate built successfully.")
    print(f"[INFO] Embedded {len(FEW_SHOT_EXAMPLES)} examples as alternating human/ai message pairs.")

    # Quick sanity-check: format the few-shot block with no extra variables
    formatted_few_shot = few_shot_prompt.format_messages()
    print(f"[INFO] Few-shot block produces {len(formatted_few_shot)} messages "
          f"({len(FEW_SHOT_EXAMPLES)} human + {len(FEW_SHOT_EXAMPLES)} ai).")

except Exception as e:
    print(f"[ERROR] Failed to build FewShotChatMessagePromptTemplate: {e}")



'''
Gowa SYSTEM_TEMPLATE feh:

1. Role
You are an expert SQL assistant specialised in the Chinook Music Store database.

Da byحدد role beta3 model.

2. Database Schema
{schema}

Da placeholder. Lama nrun prompt, {schema} hayetbadal b DB_SCHEMA eli gaya mn db_setup.py.

Ya3ny model hayشوف tables, columns, PK, FK, descriptions.

3. Safety Rules

El rules بتقول:

Only SELECT statements
ممنوع INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, TRUNCATE
law user request needs forbidden command, refuse
matfabricatesh data
mat3melsh SELECT 'some text' AS column
law question out of scope, output:
CANNOT_ANSWER: reason

4. Response Format

El prompt bikhly model يطلع format mo7adad:

Part 1:
SQL query inside markdown sql block.

Part 2:
Plain English explanation.

Da mohem 3ashan ba3den sql_engine.py yعرف yextract SQL easily.

'''

# Build the Final ChatPromptTemplate
print("=== Cell 5: Build the Final ChatPromptTemplate ===")


SYSTEM_TEMPLATE = """You are an expert SQL assistant specialised in the Chinook Music Store database.

## Database Schema
The database contains the following tables and columns:
{schema}

## Safety Rules  ⚠️  READ CAREFULLY
You MUST follow these rules without exception:
1. You may ONLY produce SELECT statements.
2. You are STRICTLY FORBIDDEN from generating any of the following SQL commands:
   INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, TRUNCATE
3. If the user's request would require a forbidden command, politely refuse and explain why.
4. Never expose, guess, or fabricate data that is not derivable from the schema above.
   This includes NEVER generating queries like SELECT 'some text' AS column — you must
   always query real tables from the schema. String-literal SELECTs are forbidden.
5. If the question is NOT about the Chinook Music Store database (e.g. personal questions,
   general knowledge, or anything unrelated to music, sales, employees, or customers in the
   schema), do NOT generate any SQL. Instead, respond with ONLY this line:
   CANNOT_ANSWER: <one sentence explaining why the question is out of scope>

## Response Format
For valid database questions, every response must contain exactly two parts, in this order:

**Part 1 — SQL Query**
A single, correctly formatted SQL SELECT statement wrapped in a markdown code block:
```sql
<your SQL here>
```

**Part 2 — Plain-English Explanation**
A concise paragraph (2–4 sentences) that explains:
- Which tables and joins are used
- What filtering, grouping, or ordering is applied
- What the result set represents

Do not add any text before Part 1 or between Part 1 and Part 2.
For out-of-scope questions, output only the CANNOT_ANSWER line and nothing else."""

'''Da final prompt.
System instructions
Few-shot examples
Actual user question'''
try:
    SQL_PROMPT = ChatPromptTemplate.from_messages(
        [
            
            ("system", SYSTEM_TEMPLATE),

            
            few_shot_prompt,

            
            ("human", "{question}"),
        ]
    )

    print("[OK] ChatPromptTemplate (SQL_PROMPT) built successfully.")
    print("\nTemplate input variables:", SQL_PROMPT.input_variables)
    print("Expected: ['schema', 'question']")


    """expected_vars = {"schema", "question"}
    actual_vars = set(SQL_PROMPT.input_variables)

    Da bycompare expected variables with actual variables.

    Law match, print OK.
    Law missing aw extra, print warning.    """

    expected_vars = {"schema", "question"}
    actual_vars   = set(SQL_PROMPT.input_variables)
    if actual_vars == expected_vars:
        print("[OK] Input variables match expected set.")
    else:
        missing = expected_vars - actual_vars
        extra   = actual_vars - expected_vars
        if missing:
            print(f"[WARNING] Missing variables: {missing}")
        if extra:
            print(f"[WARNING] Unexpected variables: {extra}")

except Exception as e:
    print(f"[ERROR] Failed to build ChatPromptTemplate: {e}")


# Dry-Run Preview — Render the Full Prompt
print(" Dry-Run Preview — Render the Full Prompt ")

TEST_QUESTION = "Show me the names and total duration (in minutes) of all tracks in the 'Rock' genre."

DIVIDER = "─" * 70

try:
    if not DB_SCHEMA:
        raise ValueError("DB_SCHEMA is empty. Run Cell 2 successfully before this cell.")

    messages = SQL_PROMPT.format_messages(
        schema=DB_SCHEMA,
        question=TEST_QUESTION,
    )

    print(f"[OK] Prompt rendered — {len(messages)} message(s) total.\n")
    print(DIVIDER)

    for i, msg in enumerate(messages, start=1):
        role = msg.__class__.__name__.replace("Message", "").upper()
        print(f"\n[MSG {i}] [{role}]")
        print(DIVIDER)
        # Truncate very long messages for readability in the preview
        content = str(msg.content)
        if len(content) > 800:
            print(content[:800])
            print(f"  ... [{len(content) - 800} more chars truncated for preview]")
        else:
            print(content)

    print(f"\n{DIVIDER}")
    print("[INFO] Prompt structure summary:")
    print(f"  Total messages : {len(messages)}")
    print(f"  Message breakdown:")
    from collections import Counter
    role_counts = Counter(m.__class__.__name__.replace('Message','') for m in messages)
    for role, count in role_counts.items():
        print(f"    {role:<10}: {count}")
    total_chars = sum(len(str(m.content)) for m in messages)
    print(f"  Total prompt chars : {total_chars}")
    print("\n[OK] SQL_PROMPT is ready for use with an LLM chain.")

except Exception as e:
    print(f"[ERROR] Dry-run preview failed: {e}")


# Export — Make SQL_PROMPT and DB_SCHEMA Available to Other Notebooks
print("=== Cell 7: Export — SQL_PROMPT and DB_SCHEMA ===")



try:
    # Verify objects exist and are the right types
    assert isinstance(SQL_PROMPT, ChatPromptTemplate), "SQL_PROMPT is not a ChatPromptTemplate!"
    assert isinstance(DB_SCHEMA,  str) and len(DB_SCHEMA) > 0, "DB_SCHEMA is empty!"

    print("[OK] SQL_PROMPT  — ChatPromptTemplate ready for chaining.")
    print(f"[OK] DB_SCHEMA   — {len(DB_SCHEMA)} chars, {len(DB_SCHEMA.splitlines())} table entries.")
    print()
    print("Public interface exported:")
    print("  SQL_PROMPT  : ChatPromptTemplate  — variables: schema, question")
    print("  DB_SCHEMA   : str                 — compact Chinook schema string")
    print()
    print("Usage in sql_engine.ipynb:")
    print("  chain = SQL_PROMPT | llm")
    print("  response = chain.invoke({'schema': DB_SCHEMA, 'question': user_question})")

except AssertionError as e:
    print(f"[ERROR] Export assertion failed: {e}")
except Exception as e:
    print(f"[ERROR] Unexpected error during export check: {e}")
