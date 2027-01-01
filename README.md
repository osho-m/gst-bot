# GST bot

This Django service answers GST questions and calculates invoice totals.
Try “What is GSTIN?” for a local answer. “What is reverse charge?” goes to
the local test server, where you can simulate a dropped reply or a slow call.

[Debugging notes](NOTES.md) explain the fixes. The [test checklist](CHECKLIST.md)
records the original assessment results. The [HTTP contract](docs/TAXMODEL_API.md)
describes how the test server handles retries.

![Demo: Input (abbreviated), Maharashtra to Karnataka; Result: inter-state tax and total; A common question is answered locally. Sources: Abbreviated summary of the input; Real output.](demo-workflow.gif)

## Run the tests

Use Python 3.12, uv, PowerShell 7 and PostgreSQL 16. Run the commands from
the repository root. The tests use a real database for concurrent writes.

### 1. Set up the shell

```powershell
uv sync --frozen
$env:DJANGO_SECRET_KEY = uv run --frozen python -c "import secrets; print(secrets.token_urlsafe(48))"
$env:TAXMODEL_API_KEY = uv run --frozen python -c "import secrets; print(secrets.token_hex(24))"
$env:POSTGRES_HOST = "127.0.0.1"
$env:POSTGRES_DB = "gstbot"
$env:POSTGRES_USER = "gstbot"
$env:POSTGRES_PORT = "5432"
```

### 2. Choose one database

**New Docker Compose database.** Start Docker and run the following with
Compose v2. If you already have a database volume, use its original password.
Generating a new value won't change the password stored in that volume.

```powershell
$env:POSTGRES_PASSWORD = uv run --frozen python -c "import secrets; print(secrets.token_hex(24))"
docker compose up -d --wait db
```

**Existing PostgreSQL 16 server.** Skip the Docker commands. Use a dedicated
empty database and a role that owns it and can create the temporary test
database. Adjust the host, database, user and port above to match your server.
Enter the role password at the prompt. PowerShell keeps the input off screen.

```powershell
$env:POSTGRES_PASSWORD = Read-Host "PostgreSQL password" -MaskInput
```

### 3. Apply migrations and run the suite

```powershell
uv run --frozen python manage.py migrate
uv run --frozen pytest -q
```

Expect 97 passing tests. Keep this shell open for the demo.

## Send a message

The tests run the fake service in memory. For a manual check, run the
following in the same PowerShell session. The background job inherits the
local test key. The demo profile disables random failures. Leave the Django server running while you try the API.

```powershell
$env:TAXMODEL_BASE_URL = "http://127.0.0.1:8081"
$fake = Start-Job -WorkingDirectory $PWD.Path -ScriptBlock { uv run --frozen python -m fake_taxmodel.server --profile demo }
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
returns it with HTTP 200. Use a new ID for a different question. To check the local provider, change
`m1` to `m2` and ask “What is reverse charge?” in the body above. Send it to
the same chat and check that `reply.source` is `upstream`.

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

Press Ctrl+C in the server window, then run `Stop-Job $fake`. If you started
PostgreSQL with Compose, run `docker compose stop db`. Keep both servers on loopback. The example
chat endpoint has no account or conversation ownership checks.

## License

All Rights Reserved, see [LICENSE](LICENSE).
