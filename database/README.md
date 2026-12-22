# PostgreSQL schema

The schema stores the validated CSV tables as four related PostgreSQL tables. Apply
migrations in filename order, once per database:

1. `migrations/001_initial_schema.sql` creates matches, innings, deliveries, and
   chase-state tables with primary keys, foreign keys, and data checks.
2. `migrations/002_scheduled_overs_numeric.sql` changes `innings.scheduled_overs` to
   `NUMERIC(4, 1)` so shortened-over values such as `9.2` are retained.

## Tables and keys

| Table | Primary key | Relationship and purpose |
| --- | --- | --- |
| `matches` | `match_id` | One source match, its teams, date, winner, eligibility, exclusion reason, and chase outcome. |
| `innings` | `(match_id, innings_number)` | Innings metadata and target, linked to its match. |
| `deliveries` | `(match_id, innings_number, delivery_index)` | Ordered delivery data, linked to its innings. |
| `chase_states` | `(match_id, innings_number, delivery_index)` | Chase state after a delivery, linked to the matching delivery. |

Foreign keys cascade deletes down the relationship chain:

```text
matches -> innings -> deliveries -> chase_states
```

The SQL constraints preserve important dataset rules: match teams differ, eligible
matches have a winner and a binary chase label, excluded matches have a reason and no
label, innings and delivery indexes are positive, and chase-state wickets lost plus
wickets in hand equal ten. Chase states are restricted to innings 2 and the supported
terminal statuses.

## Indexes for initial queries

PostgreSQL creates B-tree indexes for primary keys and the unique delivery-over key.
The primary-key prefixes support match lookup and delivery listing without duplicate
indexes:

- `matches(match_id)` supports match lookup.
- `innings(match_id, innings_number)` supports listing a match's innings.
- `deliveries(match_id, innings_number, delivery_index)` supports filtering by match
  and innings and returning deliveries in delivery order.
- `chase_states(match_id, innings_number, delivery_index)` supports lookup of state by
  delivery.

For example, the deliveries primary-key index supports:

```sql
SELECT *
FROM deliveries
WHERE match_id = $1 AND innings_number = $2
ORDER BY delivery_index;
```

An additional index on `matches(match_date)` supports chronological match queries.

Column names and types correspond to the processed CSVs and
`backend/scripts/import_dataset_postgres.py`. The importer checks key uniqueness and
CSV relationships before inserting data.

## Importing the validated snapshot

Apply the migrations above to a PostgreSQL database, then configure
`CRICINTEL_DATABASE_URL` in the local environment without adding connection details to
source control. In this workspace, the local development database is the
`cricintel-postgres-local` container, bound only to `127.0.0.1:5433` and using password
authentication. Its connection URL is stored in the Git-ignored `.env.local`; never
commit that file.

Load the URL into the current PowerShell session and run the importer:

```powershell
$connection = Get-Content .\.env.local | Where-Object { $_ -like 'CRICINTEL_DATABASE_URL=*' } | Select-Object -First 1
$env:CRICINTEL_DATABASE_URL = $connection.Substring('CRICINTEL_DATABASE_URL='.Length)
.\.venv\Scripts\python.exe .\backend\scripts\import_dataset_postgres.py
```

The importer reads the four CSVs from `data/processed/` by default. It upserts in
parent-to-child order using each table's primary key, then compares database row counts
with the CSV counts in the same transaction. Rerunning it for the same snapshot updates
the existing source IDs rather than inserting duplicates. The destination database must
contain only this dataset snapshot; extra rows cause a count mismatch and roll back the
import instead of silently mixing datasets.

For the current processed snapshot, expected counts are:

| Table | CSV rows and expected database rows |
| --- | ---: |
| `matches` | 1,243 |
| `innings` | 2,514 |
| `deliveries` | 295,732 |
| `chase_states` | 137,233 |

Use `--data-dir` to import from another directory containing the same four CSV files.
The command reports verified row counts only after the transaction commits.

The current snapshot was imported twice into the local PostgreSQL database. Both runs
reported the expected counts above; final distinct primary-key counts matched the row
counts for all four tables.
