# Health endpoint incident drill

The Day 20 exercise ran against a local practice service with five fixed routes.
The checker reported **5 total, 1 healthy, and 4 failed**. The batch set
`all_ok` to `false` and exited with code **1**.

## Observations

| Route | Response | Finding | Next diagnostic step |
| --- | --- | --- | --- |
| `/health` | HTTP 200 | The body contained `"status": "ok"` and `"ready": true`. | Use this route as the baseline. |
| `/not-ready` | HTTP 200 | The service reported `"ready": false`. | Check readiness dependencies and the corresponding service logs. |
| `/invalid-json` | HTTP 200 | The body could not be parsed as JSON. | Inspect the raw response and trace the serialization path. |
| `/http-error` | HTTP 503 | The route returned Service Unavailable. | Inspect service and upstream logs for the 503. |
| `/slow` | No response within 0.2 seconds | The request timed out. The service may still respond given more time. | Measure route latency with a longer timeout and correlate it with server logs. |

## Reproduce the batch

Start the original lab's `day13/practice_server.py` in another terminal. It
serves these routes on `127.0.0.1:8001`. With the standalone checker set up,
run this from its repository root in PowerShell.

```powershell
$base = 'http://127.0.0.1:8001'
$targets = @("$base/health", "$base/not-ready", "$base/invalid-json", "$base/http-error", "$base/slow")
python -m health_checker.cli --check-mode json --timeout 0.2 --format json --verbose $targets
$LASTEXITCODE
```

The report retains the order of the five routes so each diagnostic can be
matched to the corresponding input. The timeout has a JSON `null` status
code. The invalid body and readiness failure both retain HTTP 200.

## Healthy batch follow-up

```powershell
python -m health_checker.cli --check-mode json --timeout 0.2 --format json "$base/health" "$base/health"
$LASTEXITCODE
```

Both requests passed and appeared in the report. The follow-up returned
**2 total, 2 healthy, and 0 failed**, with `all_ok` set to `true` and exit
code **0**. This exercised the healthy path by submitting the known healthy
route twice. The four failure routes were fixed test fixtures and received no
remediation during the drill.
