# export_to_sql.py
import sqlite3

db_file = "expenses.db"
output_sql = "schema.sql"
table_name = "exp_bob_fruitlet__expenses_fruitlet"

conn = sqlite3.connect(db_file)
cursor = conn.cursor()

# Get table schema
cursor.execute(
    f"SELECT sql FROM sqlite_master WHERE type='table' AND name='{table_name}';"
)
create_table_sql = cursor.fetchone()[0]

# Get all rows
cursor.execute(f'SELECT * FROM "{table_name}";')
rows = cursor.fetchall()
cursor.execute(f'PRAGMA table_info("{table_name}");')
columns = [col[1] for col in cursor.fetchall()]

with open(output_sql, "w", encoding="utf-8") as f:
    f.write(f"DROP TABLE IF EXISTS {table_name};\n")
    f.write(f"{create_table_sql};\n\n")

    col_names = ", ".join([f'"{c}"' for c in columns])
    for row in rows:
        values = []
        for val in row:
            if val is None:
                values.append("NULL")
            elif isinstance(val, (int, float)):
                values.append(str(val))
            else:
                escaped = str(val).replace("'", "''")
                values.append(f"'{escaped}'")
        f.write(
            f'INSERT INTO "{table_name}" ({col_names}) VALUES'
            f" ({', '.join(values)});\n"
        )

conn.close()
print(f"[+] Exported {len(rows)} rows to '{output_sql}'!")