# GST bot

This Django service answers GST questions and calculates invoice totals.
Try “What is GSTIN?” for a local answer. “What is reverse charge?” goes to
the local test server, where you can simulate a dropped reply or a slow call.

[Debugging notes](NOTES.md) explain the fixes. The [test checklist](CHECKLIST.md)
records the original assessment results. The [HTTP contract](docs/TAXMODEL_API.md)
describes how the test server handles retries.

## Run the tests

Use Python 3.12, uv and PostgreSQL 16. The concurrency tests need separate
database connections. The example below uses Docker Compose and PowerShell.
Run it from the repository root.

```powershell
uv sync --frozen
$env:DJANGO_SECRET_KEY = uv run --frozen python -c "import secrets; print(secrets.token_urlsafe(48))"
$env:POSTGRES_PASSWORD = uv run --frozen python -c "import secrets; print(secrets.token_hex(24))"
$env:TAXMODEL_API_KEY = uv run --frozen python -c "import secrets; print(secrets.token_hex(24))"
$env:POSTGRES_HOST = "127.0.0.1"
docker compose up -d --wait db
uv run --frozen python manage.py migrate
uv run --frozen pytest -q
```

These values live in the current shell. Keep the database password for as
long as you keep the database. Generating a different password won't update
an existing PostgreSQL volume. For an existing database, set POSTGRES_DB,
POSTGRES_USER, POSTGRES_HOST and POSTGRES_PORT to match your configuration.
The test user needs permission to create a test database.

## Send a message

The tests run the fake service in memory. For a manual check, run the
following in the same PowerShell session. The background job inherits the
local test key. Leave the Django server running while you try the API.

```powershell
$env:TAXMODEL_BASE_URL = "http://127.0.0.1:8081"
$fake = Start-Job -WorkingDirectory $PWD.Path -ScriptBlock { uv run --frozen python -m fake_taxmodel.server }
uv run --frozen python manage.py runserver 127.0.0.1:8000
```

In another PowerShell window, create a chat and send a question.

```powershell
$api = "http://127.0.0.1:8000/api"
$chat = Invoke-RestMethod -Method Post -Uri "$api/conversations"
$body = @{ client_message_id = "m1"; text = "What is GSTIN?" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$api/conversations/$($chat.id)/messages" -ContentType "application/json" -Body $body
```

Send the same body twice and compare the reply IDs. While a send is still
pending, a duplicate gets HTTP 409. Once the reply exists, the same send
returns it with HTTP 200. Use a new ID for a different question.

## Check an invoice

POST this JSON to `/api/gst/calculate`. The example uses a test GSTIN.
With no buyer or explicit destination, the local split gives 2.50 CGST
and 2.50 SGST. The two halves round independently.

```json
{
  "supplier_gstin": "29AABCG1234K1ZO",
  "invoice_date": "2025-10-01",
  "lines": [{"quantity": 1, "unit_price": "100.10", "rate": "5"}]
}
```

Use integers or decimal strings for amounts. This calculator implements
the assignment's examples. It doesn't check live registration records.

## Stop the local services

Press Ctrl+C in the server window, then run `Stop-Job $fake` and
`docker compose stop db`. Keep both servers on loopback. The example
chat endpoint has no account or conversation ownership checks.
