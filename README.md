# service-health-checker

A Python CLI for checking one or more HTTP endpoints on demand. It evaluates
status and response content, checks every URL in order, and returns an exit
code that scripts and CI jobs can use.

## Setup

Use Python 3.11 and run the commands from the repository root. Create a virtual
environment with `python -m venv .venv`, then activate it for your shell.

| Shell | Activate |
| --- | --- |
| PowerShell (standard Windows Python) | `.\.venv\Scripts\Activate.ps1` |
| PowerShell (MSYS2 Python) | `.\.venv\bin\Activate.ps1` |
| Bash or Zsh | `source .venv/bin/activate` |

```sh
python -m pip install -r requirements.txt
python -m health_checker.cli --help
```

You can also call the environment's Python executable directly. On this
project's MSYS2 setup, that path is `.\.venv\bin\python.exe`.

## Usage

Replace the example URLs with your service endpoints.

```sh
python -m health_checker.cli https://service.example/health --expected-text healthy
python -m health_checker.cli https://api.example/ready https://worker.example/ready --check-mode json --format json --verbose
```

Both modes require HTTP 200. Redirects are treated as non-200 responses. Text
mode compares the entire body with the expected text, trimming surrounding
whitespace from both. The match is case-sensitive. JSON mode requires an object
with `"status": "ok"` and `"ready": true` (a JSON boolean). Extra fields are allowed.

| Argument | Behavior | Default |
| --- | --- | --- |
| `urls` | One or more HTTP or HTTPS URLs | Required |
| `--check-mode` | Inspect the response as `text` or `json` | `text` |
| `--expected-text` | Nonblank text that must match the entire trimmed body | `healthy` |
| `--timeout` | Request timeout in seconds, greater than 0 and at most 300 | `2.0` |
| `--format` | Render the report as `text` or `json` | `text` |
| `--verbose` | Log progress and successful checks | Off |

Response validation and report format are independent. Each check runs
sequentially, including repeated URLs. A failed check leaves later checks
eligible to run. The checker makes a single attempt per URL.

## Reports and exit codes

The report goes to stdout. Failure warnings and verbose logs go to stderr, so
you can redirect JSON output to a file as-is.

```text
OK | https://api.example/ready | HTTP 200 | JSON health fields matched
FAIL | https://worker.example/ready | HTTP 200 | Expected ready to be true
Summary: 2 total, 1 healthy, 1 failed
```

The JSON report contains `total`, `healthy`, `failed`, `all_ok`, and `results`.
Each result has `url`, `ok`, `status_code`, and `reason`. A request error or
timeout has `null` for `status_code`. Body validation failures retain the HTTP
status.

Reports and logs omit credentials and fragments from URLs and replace query
strings with `[REDACTED]`. HTTP requests still use the original URLs. Request
failures show the exception type because exception messages can contain URLs.

| Exit code | Meaning |
| --- | --- |
| `0` | Every endpoint passed, or help was displayed |
| `1` | At least one endpoint failed |
| `2` | Invalid arguments |

Read the exit code immediately after running the checker with `$LASTEXITCODE`
in PowerShell or `$?` in Bash or Zsh.

## Local smoke check

In PowerShell, serve one healthy JSON response from a temporary directory. This
uses Python's standard library.

```powershell
$demo = Join-Path ([System.IO.Path]::GetTempPath()) ("health-check-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $demo | Out-Null
Set-Content -LiteralPath (Join-Path $demo 'health.json') -Encoding ascii -Value '{"status":"ok","ready":true}'
python -m http.server 8001 --bind 127.0.0.1 --directory $demo
```

In another terminal with the project environment active, run this command from
the repository root. Expect one healthy result and exit code 0. Stop the
server with Ctrl+C.

```sh
python -m health_checker.cli http://127.0.0.1:8001/health.json --check-mode json
```

## Development

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The tests cover payload validation, mocked HTTP responses, batch behavior,
and CLI arguments and output. They run without a server. The
[GitHub Actions workflow](.github/workflows/tests.yml) runs the same suite on
pushes and pull requests.

The [incident analysis](docs/incident-analysis.md) records the Day 20 drill,
including a batch that encountered readiness, response-body, HTTP, and timeout
failures.
