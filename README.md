# Excel to PostgreSQL ETL

Loads Excel data into PostgreSQL database.

## Setup

### Option 1: Docker (Recommended)

1. Start database: `docker compose up -d`
2. Install dependencies: `pip install -r requirements.txt`
3. Run ETL: `python etl.py`

### Option 2: Local PostgreSQL

1. Install PostgreSQL locally
2. Create database: `CREATE DATABASE marketplace;`
3. Install dependencies: `pip install -r requirements.txt`
4. Update `etl.py` line 8 with your connection details

## Run

```bash
python etl.py
```

## View Data

**With Docker:**
- **pgAdmin**: http://localhost:5050 (admin@local.test / adminpass)
- Connect to server: Host `db`, Port `5432`, User `postgres`, Password `mazen_7777`

**With Local PostgreSQL:**
- **pgAdmin 4**: Open from Start menu, connect to `localhost:5432`
- **SQL Shell**: Use psql to query data

## Configuration

Edit `etl.py` line 8 to change database connection (user/password/host/port).
