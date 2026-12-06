# OurAirports ETL: airports per country

A small, containerized ETL pipeline (Python 3.12 + pandas) that reads the
OurAirports `airports.csv` and `countries.csv`, cleans the airports and writes
one row per country with the number of large, medium and small airports.

![Architecture diagram](assets/architecture.svg)

## Data source and credit

Data: [OurAirports](https://ourairports.com/data/) by David Megginson and
contributors, released into the **public domain**. The full files are updated
daily, so this repo also ships a **small fixed sample** (`data/*_sample.csv`).
Tests and the default run use only the sample, so results are repeatable no
matter when you run them.

| File | Rows | Purpose |
|---|---|---|
| `data/airports_sample.csv` | 20 | Fixed sample (real rows plus test cases) |
| `data/countries_sample.csv` | 6 | Fixed sample (includes Andorra, which has no sample airports) |
| `expected/airports_by_country.csv` | 5 | Hand-computed expected output for the sample |
| `airports.csv`, `countries.csv` (repo root) | 86,410 / 249 | Full live download (~12 MB), not baked into the image |

The airports sample deliberately includes one exact duplicate (Auckland, id
5023), a heliport, a seaplane base, a closed site, a synthetic row with a blank
`iso_country` and a synthetic row with the unknown code `ZZ`. It also has four
Namibian airports (`NA`), which pandas would turn into missing values if read
with default settings. `scripts/make_sample.py` documents how the real rows
were excerpted. It is a one-time helper, not part of the pipeline.

## Pipeline stages (`src/etl/`)

| Stage | Module | What it does |
|---|---|---|
| Extract | `extract.py` | `extract(airports_path, countries_path)` reads both CSVs with `dtype=str, keep_default_na=False`, so Namibia's `"NA"` is kept as text. |
| Transform | `transform.py` | `transform(airports, countries)` runs four small steps: (1) drop duplicate airports by `id`, (2) keep only `large_airport`, `medium_airport` and `small_airport`, (3) reject rows whose `iso_country` is blank or not in `countries.code`, (4) join country names (selecting only `code`/`name` first to avoid `name_x`/`name_y`) and count per country and type. Sorted by `airport_count` descending, then `country_code` ascending. |
| Load | `load.py` | `load(summary_df, out_path)` creates the parent folder and writes the CSV (`index=False`). |
| Load (optional) | `db.py` | Writes the summary to MySQL when you pass `--to-db`. See the database section below. |
| Orchestration | `pipeline.py` | `run_pipeline(...)` runs every stage and returns run metrics; `main()` adds the command-line interface. |

Output columns: `country_code, country_name, airport_count, large_airport, medium_airport, small_airport`.

## Quick start (Docker)

Run these from the repo root. No database is needed.

```bash
docker build -t airports-etl .
docker run --rm -v "$(pwd)/data:/app/data" -v "$(pwd)/output:/app/output" airports-etl
docker run --rm airports-etl python -m pytest -v
```

On Windows PowerShell, replace `$(pwd)` with `${PWD}`:

```powershell
docker run --rm -v "${PWD}/data:/app/data" -v "${PWD}/output:/app/output" airports-etl
```

The result is written to **`output/airports_by_country.csv`** on the host.
Because `data/` and `output/` are bind-mounted, the output stays on the host
after the `--rm` container is removed.

### Expected output for the sample

| country_code | country_name | airport_count | large_airport | medium_airport | small_airport |
|---|---|---|---|---|---|
| NA | Namibia | 4 | 1 | 1 | 2 |
| CH | Switzerland | 3 | 1 | 1 | 1 |
| NZ | New Zealand | 3 | 1 | 1 | 1 |
| IS | Iceland | 2 | 1 | 1 | 0 |
| LU | Luxembourg | 2 | 1 | 0 | 1 |

Andorra (`AD`) is in `countries_sample.csv` but has no sample airports, so it
does not appear.

### Expected metrics for the sample

```
records_read: 20
duplicates_removed: 1
filtered_by_type: 3
rejected_invalid_country: 2
airports_counted: 14
records_written: 5
output_path: output/airports_by_country.csv
elapsed_seconds: <varies, ~0.1>
```

## Running on the full files

The full CSVs are kept out of the image (see `.dockerignore`) and mounted
read-only at run time:

```bash
docker run --rm \
  -v "$(pwd)/airports.csv:/app/full/airports.csv:ro" \
  -v "$(pwd)/countries.csv:/app/full/countries.csv:ro" \
  -v "$(pwd)/output:/app/output" \
  airports-etl python -m etl.pipeline \
    --airports full/airports.csv --countries full/countries.csv \
    --out output/airports_by_country_full.csv
```

If you put the full files in `data/` instead, the default `data/` mount is
enough: `... airports-etl python -m etl.pipeline --airports data/airports.csv --countries data/countries.csv`.

Results from the 2026-12-01 download (these change as the live data updates):

```
records_read: 86410
duplicates_removed: 0
filtered_by_type: 38339
rejected_invalid_country: 0
airports_counted: 48071
records_written: 239
```

| country_code | country_name | airport_count | large | medium | small |
|---|---|---|---|---|---|
| US | United States | 16130 | 95 | 822 | 15213 |
| BR | Brazil | 5753 | 28 | 110 | 5615 |
| AU | Australia | 2279 | 16 | 177 | 2086 |
| MX | Mexico | 1577 | 29 | 42 | 1506 |
| CA | Canada | 1504 | 17 | 233 | 1254 |

Namibia appears with 294 airports (2 large, 12 medium, 280 small).

## Running without Docker

```bash
pip install -r requirements.txt
PYTHONPATH=src python -m etl.pipeline            # sample -> output/airports_by_country.csv
PYTHONPATH=src python -m etl.pipeline --airports airports.csv --countries countries.csv
python -m pytest -v                              # pytest.ini sets pythonpath = src
```

Options: `--airports`, `--countries`, `--out` (defaults: the two sample files
and `output/airports_by_country.csv`) and `--to-db`.

## Tests

`tests/` has 9 pytest tests. They use only the sample files or hard-coded
data, never the full CSVs, the network or a database:

- extraction: row count, columns, and `"NA"` survives
- transformation: exact per-country/per-type counts plus duplicate and type-filter stats
- invalid data: blank, whitespace and unknown (`ZZ`) country codes are rejected and counted
- Namibia `"NA"` is not treated as missing
- loading: writes to `tmp_path`, creates nested folders, reads back exact values
- full pipeline: output equals `expected/airports_by_country.csv` and the metrics match
- database: row preparation, upsert SQL against a mocked connection, and env-var config

pytest exits non-zero when any test fails.

## Configuration

The CSV pipeline needs no configuration. Environment variables are used only
by the optional database load: `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`,
`DB_NAME` (plus `DB_ROOT_PASSWORD` for the compose MySQL container). Copy
`.env.example` to `.env` and fill it in. `.env` is git-ignored; never commit it.

## Extra credit: run metrics

Every run prints, and `run_pipeline()` returns:

| Metric | Meaning |
|---|---|
| `records_read` | airport rows read from the input |
| `duplicates_removed` | rows dropped because their `id` was already seen |
| `filtered_by_type` | rows that were not large/medium/small airports (heliport, closed, seaplane_base, balloonport) |
| `rejected_invalid_country` | rows with a blank `iso_country` or a code not in the countries file |
| `airports_counted` | airports that made it into the summary |
| `records_written` | rows (countries) written to the output CSV |
| `db_rows_written` | rows upserted into MySQL (only with `--to-db`) |
| `elapsed_seconds` | wall-clock time for the run |

## Extra credit: database

`src/etl/db.py` writes the summary to the MySQL table `airports_by_country`
using PyMySQL. The step is opt-in: it runs only with `--to-db`, so the
one-command CSV run never needs a database. The write is idempotent:
`country_code` is the primary key, rows are upserted with
`INSERT ... ON DUPLICATE KEY UPDATE`, and countries not in the current summary
are deleted, so reruns never duplicate rows. `prepare_rows()` converts the
DataFrame to plain tuples and is unit-tested without a database.

Demo with Docker Compose (MySQL 8 plus the ETL container):

```bash
cp .env.example .env        # then edit the placeholder passwords
docker compose up --build --abort-on-container-exit --exit-code-from etl
```

Query the table (with MySQL still running, e.g. after `docker compose up -d mysql`):

```bash
docker compose exec mysql sh -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" "$MYSQL_DATABASE" -e "SELECT * FROM airports_by_country"'
```

Clean up (removes the MySQL volume too):

```bash
docker compose down -v
```

MySQL is also published on host port `3307` (override with `DB_HOST_PORT`).
To load from a local Python run, set `DB_HOST=127.0.0.1` and `DB_PORT=3307`,
then run `PYTHONPATH=src python -m etl.pipeline --to-db`.

## Extra credit: GitHub Container Registry

`.github/workflows/publish.yml` runs when a tag like `v1.0.0` is pushed. It
builds the image, runs the tests inside it, logs in to GHCR with the built-in
`GITHUB_TOKEN` (`packages: write`), and pushes
`ghcr.io/xsj9tt/ds22_ourairports:v1.0.0` and `:latest`.

To publish:

1. Commit and push the code to `main`.
2. `git tag v1.0.0 && git push origin v1.0.0`
3. Wait for the "Publish image to GHCR" action to finish (Actions tab).
4. On GitHub, open your profile, then **Packages > ds22_ourairports > Package settings > Change visibility > Public**, so graders can pull without logging in.
5. Test from a clean shell: `docker logout ghcr.io; docker pull ghcr.io/xsj9tt/ds22_ourairports:v1.0.0`

Run without building. The image includes the sample data, so only the output
mount is needed:

```bash
docker run --rm -v "$(pwd)/output:/app/output" ghcr.io/xsj9tt/ds22_ourairports:v1.0.0
```

## Extra credit: EC2

See [docs/EC2_RUN.md](docs/EC2_RUN.md) for step-by-step instructions to run
the pipeline on an Amazon Linux EC2 instance and the evidence to capture.

## Repo layout

```
src/etl/        extract.py, transform.py, load.py, db.py, pipeline.py
tests/          pytest tests (sample/hard-coded data only)
data/           fixed samples (mounted at /app/data)
expected/       hand-computed expected output for the sample
output/         pipeline output (git-ignored except .gitkeep)
assets/         architecture.svg
docs/           EC2_RUN.md
scripts/        make_sample.py (one-time sample builder)
```

## License

MIT (see `LICENSE`). The OurAirports data is public domain.
