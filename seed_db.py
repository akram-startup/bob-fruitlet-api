# seed_db.py (Zero-Pandas / Pure Python & openpyxl)
import os
import re
import sqlite3
import openpyxl


def sanitize(name):
    clean = re.sub(r"[^\w\s]", "", str(name).strip().lower())
    clean = re.sub(r"\s+", "_", clean).strip("_")
    return clean


excel_file = "EXP. BOB+FRUITLET.xlsx"
db_file = "expenses.db"
table_name = "exp_bob_fruitlet__expenses_fruitlet"

if not os.path.exists(excel_file):
    raise FileNotFoundError(
        f"Could not find '{excel_file}' in the current folder!"
    )

print(f"[*] Opening '{excel_file}' without Pandas/NumPy...")
wb = openpyxl.load_workbook(excel_file, data_only=True)
ws = wb.active

rows = list(ws.iter_rows(values_only=True))
if not rows:
    raise ValueError("Excel sheet is empty!")

# Header is on row 1
raw_headers = rows[0]
headers = [
    sanitize(h) if h is not None else f"col_{i}"
    for i, h in enumerate(raw_headers)
]

data_rows = rows[1:]

conn = sqlite3.connect(db_file)
cursor = conn.cursor()

# Create table
col_defs = ", ".join([f'"{h}" TEXT' for h in headers])
cursor.execute(f'DROP TABLE IF EXISTS "{table_name}";')
cursor.execute(f'CREATE TABLE "{table_name}" ({col_defs});')

# Insert data
placeholders = ", ".join(["?"] * len(headers))
insert_sql = f'INSERT INTO "{table_name}" VALUES ({placeholders});'

valid_rows = []
for row in data_rows:
    # Skip completely empty rows
    if any(cell is not None for cell in row):
        # Match length of row to headers and convert None to empty string
        padded_row = [
            str(cell).strip() if cell is not None else ""
            for cell in list(row)[: len(headers)]
        ]
        if len(padded_row) < len(headers):
            padded_row.extend([""] * (len(headers) - len(padded_row)))
        valid_rows.append(padded_row)

cursor.executemany(insert_sql, valid_rows)
conn.commit()
conn.close()
wb.close()

print(
    f"[+] Success! Populated '{table_name}' in '{db_file}' with {len(valid_rows)} rows."
)