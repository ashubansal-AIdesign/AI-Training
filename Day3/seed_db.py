"""Creates company.db with sample data. Run once: python seed_db.py"""
import random, sqlite3
from pathlib import Path

DB = Path(__file__).parent / "company.db"
DB.unlink(missing_ok=True)
con = sqlite3.connect(DB)
con.executescript("""
CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT, company TEXT, plan TEXT, country TEXT);
CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers(id),
                     amount REAL, status TEXT, created_at TEXT);
""")
random.seed(7)
people = [("Asha Verma", "Northwind", "Enterprise", "India"), ("Ravi Nair", "Contoso", "Starter", "India"),
          ("Maria Lopez", "Fabrikam", "Pro", "Spain"), ("John Smith", "Adatum", "Pro", "USA"),
          ("Mei Chen", "Litware", "Enterprise", "Singapore"), ("Omar Haddad", "Tailspin", "Starter", "UAE")]
con.executemany("INSERT INTO customers(name, company, plan, country) VALUES (?,?,?,?)", people)
for i in range(40):
    con.execute("INSERT INTO orders(customer_id, amount, status, created_at) VALUES (?,?,?,?)",
                (random.randint(1, 6), round(random.uniform(50, 5000), 2),
                 random.choice(["paid", "paid", "paid", "pending", "refunded"]),
                 f"2026-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}"))
con.commit()
print("Created", DB)
