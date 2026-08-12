
'''El file da mas2ool 3an 

1-Yet2aked en database file mawgood

Law Chinook_Sqlite.sqlite mesh mawgood fe project folder, el function ensure_database() tdownload el database men GitHub.

2-Yefta7 SQLite database w yextract el schema

Ya3ny yshof kol tables, kol columns, column types, primary keys, foreign keys.

3-Yehawel el schema le text compact yedkhol lel LLM
Artist(ArtistId:INT PK, Name:TEXT)

Album(AlbumId:INT PK, Title:TEXT, ArtistId:INT FK->Artist)'''


'''Lama project yebda2, db_setup.py byetimport. Awel 7aga byet2aked en Chinook_Sqlite.sqlite mawgood.
Law mesh mawgood, ydownload it. Ba3den yefta7 SQLite database, ygeb kol tables men sqlite_master, 
w le kol table ygeb columns bel PRAGMA table_info, w ygeb foreign keys bel PRAGMA foreign_key_list.
Ba3den yformat kol column as name:type, w yضيف PK law primary key, w FK->OtherTable law foreign key.
Ba3den yضيف descriptions lel tables 3ashan el LLM yefham el meaning.
Fel akher yطلع string esmo DB_SCHEMA, w da el hayet7at fe prompt 3ashan el LLM يقدر ygenerate SQL sa7.'''

# ── Constants w Configuration ──
# db setup  w URL da link el database el code haydownload meno law database mesh mawgooda.
DB_FILENAME = "Chinook_Sqlite.sqlite"
DB_URL = (
    "https://github.com/leroc   ha/chinook-database/releases/latest/download/"
    "Chinook_Sqlite.sqlite"
)


# ── Download Helper Function ──
# el function de betnazzel el database law msh mawgoda
def ensure_database(db_filename: str = DB_FILENAME) -> None:
    """Download the Chinook database if it does not already exist locally."""
    # bn3mel check law el file msh mawgod
    if not os.path.exists(db_filename):
        print(f"[db_setup] Downloading Chinook database from GitHub...")
        # betnazzel el file mn GitHub
        urllib.request.urlretrieve(DB_URL, db_filename)
        size_mb = os.path.getsize(db_filename) / (1024 * 1024)
        print(f"[db_setup] Saved '{db_filename}' ({size_mb:.2f} MB).")


"""Function di betakhod database type zay NVARCHAR(120) aw INTEGER aw DATETIME, w tehawelo le short type.

Leh? 3ashan schema context el rayeh lel LLM yeb2a compact w mesh taweel el 
LLM mhtash yefham el types el verbose di, bas yefham el short tokens zay TEXT, INT, NUM, DT, BLOB."""
def abbreviate_type(raw_type: str) -> str:
    # bn7awel el type le uppercase w nb3d nshof howa eh
    # (we convert the type to uppercase and then check what it is)
    t = raw_type.upper()
    if 'INT'     in t: return 'INT'
    if 'CHAR'    in t: return 'TEXT'
    if 'TEXT'    in t: return 'TEXT'
    if 'NUMERIC' in t: return 'NUM'
    if 'REAL'    in t: return 'NUM'
    if 'DATE'    in t: return 'DT'
    if 'TIME'    in t: return 'DT'
    if 'BLOB'    in t: return 'BLOB'
    return 'TEXT'


# ── Semantic Table Descriptions ──
# hena bn3aref descriptions lel tables 3ashan el LLM yefhamha a7san
TABLE_DESCRIPTIONS = {
    
"""
Track    
    
stores songs/tracks
Milliseconds ya3ny duration
UnitPrice ya3ny track price
GenreId links to genre

Customer:

stores customer information
SupportRepId links to employee

InvoiceLine:

stores individual line items
TrackId links to purchased track
    """
    
    
    'Track': [
        '- stores songs/tracks',
        '- Milliseconds = track duration',
        '- UnitPrice = track price',
        '- GenreId links to music genre',
    ],
    'Album': [
        '- stores music albums',
        '- ArtistId links to the artist who created the album',
    ],
    'Artist': [
        '- stores artist names',
    ],
    'Customer': [
        '- stores customer information',
        '- SupportRepId links to the employee representing the customer',
    ],
    'Employee': [
        '- stores employee/staff information',
        "- ReportsTo links to the manager's employee record",
    ],
    'Genre': [
        '- stores music genres (e.g., Rock, Jazz)',
    ],
    'Invoice': [
        '- stores invoice headers for purchases',
        '- CustomerId links to the buyer',
    ],
    'InvoiceLine': [
        '- stores individual line items for each invoice',
        '- TrackId links to the purchased track',
    ],
    'MediaType': [
        '- stores media formats (e.g., MPEG audio file)',
    ],
    'Playlist': [
        '- stores playlist names',
    ],
    'PlaylistTrack': [
        '- junction table linking playlists to tracks',
    ],
}


# ── Schema Context Builder Function ──
# el function de btetla3 el schema bta3 el database fe shakl compact
# (this function extracts the database schema in a compact format)
def get_schema_context(db_filename: str = DB_FILENAME) -> str:
    """Connect to the Chinook SQLite database and return a compact semantic schema string.

    Each table section looks like:
        TableName(col:TYPE PK, col:TYPE FK->OtherTable, col:TYPE)
        TableName:
          - description line

    Parameters
    ----------
    db_filename : str  path to the .sqlite file

    Returns
    -------
    str  compact semantic schema string ready for injection into an LLM prompt
    """
    # bnet3amal ma3 el database w nefta7 connection
    con = sqlite3.connect(db_filename)
    cur = con.cursor()

    # bngeb kol el tables el mawgoda fel database
    #cursor howa el object el bnstakhdemo 3ashan execute SQL commands.
    cur.execute("""
        SELECT name FROM sqlite_master
        WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
        ORDER BY name;
    """)
    all_tables = [r[0] for r in cur.fetchall()]

    lines = []
    # bn3mel loop 3ala kol table w “For each table, we use PRAGMA table_info to get column names, data types, and primary key flags.”
    for table in all_tables:
        
        # bngeb el columns bta3 el table
        cur.execute(f"PRAGMA table_info({table});")
        col_rows = cur.fetchall()

       
        # bngeb el foreign keys
        cur.execute(f"PRAGMA foreign_key_list({table});")
        fk_map = {row[3]: row[2] for row in cur.fetchall()} 

        """(0, "AlbumId", "INTEGER", 1, None, 1)


        index 0: column number
        index 1: column name = AlbumId
        index 2: data type = INTEGER
        index 5: is primary key? = 1
        """
        col_parts = []
        for col in col_rows:
            name  = col[1]
            dtype = abbreviate_type(col[2])
            is_pk = col[5]

            token = f"{name}:{dtype}"
            if is_pk:           token += " PK"
            if name in fk_map:  token += f" FK->{fk_map[name]}"
            col_parts.append(token)

        # bndeef el table ma3 el columns lel output
        lines.append(f"{table}({', '.join(col_parts)})")
        if table in TABLE_DESCRIPTIONS:
            lines.append(f"{table}:")
            for desc in TABLE_DESCRIPTIONS[table]:
                lines.append(f"  {desc}")
        lines.append("")   # blank line between tables

    con.close()
    return "\n".join(lines).strip()



# ── Initialize Database w Schema ──
# wel ma file db_setup.py يتعمل import fe file tany, el two lines dol hayrun automatically
ensure_database()
DB_SCHEMA = get_schema_context()


# ── Diagnostics w Testing ──
# el part da byet3amal bas law shaghalena el file directly dy 3ashan n3mel smoke test lel schema extraction w nshoof el output w kaman n3mel check 3ala len el schema 3ashan net2aked en mafeesh moshkela fe el length w en el schema compact kwayes.
# (this part runs only if we run the file directly)
if __name__ == "__main__":
    import sys

    print(f"✓ Database : '{DB_FILENAME}'  ({os.path.getsize(DB_FILENAME) / 1024:.1f} KB)")
    print(f"✓ Schema   : {len(DB_SCHEMA)} chars, {len(DB_SCHEMA.splitlines())} lines")
    print()
    print(DB_SCHEMA)
    print()

    # abbreviate_type smoke tests
    tests = ['INTEGER', 'NVARCHAR(120)', 'NUMERIC(10,2)', 'DATETIME', 'REAL', 'BLOB']
    print(f"{'Raw Type':<20} -> Abbreviated")
    print("-" * 35)
    for raw in tests:
        print(f"  {raw:<20} -> {abbreviate_type(raw)}")
    print()

    # Connectivity smoke test
    conn = sqlite3.connect(DB_FILENAME)
    conn.row_factory = sqlite3.Row
    cur2 = conn.cursor()
    cur2.execute("SELECT * FROM Artist LIMIT 5;")
    rows = cur2.fetchall()
    conn.close()

    print(f"{'ArtistId':<12} {'Name'}")
    print("-" * 35)
    for row in rows:
        print(f"{row['ArtistId']:<12} {row['Name']}")

    # Schema length check
    limit = 1500
    print()
    print(f"Schema length : {len(DB_SCHEMA)} chars  (limit: {limit})")
    if len(DB_SCHEMA) <= limit:
        print("✓ PASS — schema fits within the 1500-character limit.")
    else:
        print("✗ FAIL — schema exceeds the limit.")
        sys.exit(1)
