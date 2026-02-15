# 🛡️ JoinGuard

> Catch dangerous fan-out JOINs before your data silently multiplies.

JoinGuard statically analyzes SQL queries for risky JOINs (CROSS, missing ON, M:N fan-out) and optionally verifies cardinality at runtime via DuckDB.

## Install

```bash
pip install -r requirements.txt
```

## Usage

### Static analysis (no database needed)

```bash
python cli.py scan "SELECT * FROM orders JOIN customers ON orders.cid = customers.id"
```

### Runtime cardinality check with DuckDB

```bash
python cli.py scan \
  "SELECT * FROM users JOIN profiles ON users.id = profiles.uid" \
  --runtime \
  --setup "CREATE TABLE users(id INT); INSERT INTO users VALUES (1),(2),(3); \
           CREATE TABLE profiles(uid INT); INSERT INTO profiles VALUES (1),(2),(3)"
```

### CI/CD gating (strict mode)

```bash
python cli.py scan "SELECT * FROM a CROSS JOIN b" --strict
# exit code 1 on warning or danger
```

### Analyze a .sql file

```bash
python cli.py scan query.sql
```

## Output example

```
Status Type         Tables                         Reason
────────────────────────────────────────────────────────────────────────
🔴     CROSS        a ⟷ b                          CROSS JOIN → cartesian product
✅     INNER        users ⟷ profiles                1:1 join — both keys unique
⚠️     INNER        orders ⟷ dupes                  M:N fan-out 6.3x
```

## Risk levels

| Icon | Risk    | Meaning |
|------|---------|--------------------------------------------|
| ✅   | safe    | 1:1 or 1:N — no row multiplication         |
| ⚠️   | warning | Potential fan-out or can't verify statically|
| 🔴   | danger  | CROSS JOIN, missing ON, or high fan-out     |

## Run tests

```bash
pytest test_joinguard.py -v
```

## License

MIT
