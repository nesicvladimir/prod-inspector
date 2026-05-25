# prod-inspector

A safe, read-only CLI tool for inspecting the live state of Spring Boot applications in production — without restarts, redeploys, or code changes.

Inspired by the problem that [AppGlass](https://appglass.org) tackles: giving engineers a safe window into production systems when things go wrong.

## What it shows

```
╔══════════════════════════════════════════════════════════╗
║           PRODUCTION INSPECTOR — SNAPSHOT                ║
╚══════════════════════════════════════════════════════════╝

  Target:      http://localhost:8080
  App:         my-service
  Java:        17.0.9
  Uptime:      2d 4h 17m 3s
  Endpoints:   health, metrics, threaddump, info, env

  ⚠  WARNINGS
     ! 2 BLOCKED thread(s) detected — possible deadlock risk

── HEALTH ───────────────────────────────────────────────
  Status:  UP
    · db                   UP
    · redis                UP
    · diskSpace            UP

── MEMORY ───────────────────────────────────────────────
  Heap:      ████████████░░░░░░░░  61.3%  (501 MB / 819 MB)
  Non-heap:  87 MB

── THREADS ──────────────────────────────────────────────
  Total:     42
  Runnable:  18
  Waiting:   22
  Blocked:   2

  Blocked threads:
    ⚑ http-nio-8080-exec-3
    ⚑ http-nio-8080-exec-7

── HTTP ENDPOINTS  (slow / notable) ─────────────────────
  METHOD   URI                                  COUNT     AVG ms    MAX ms
  ────────────────────────────────────────────────────────────────────────
  GET      /api/v1/reports                        243      847      3241
  POST     /api/v1/transactions                  1829      312       988
```

## Requirements

- Python 3.10+
- Target app must have Spring Boot Actuator on the classpath
- Recommended exposed endpoints: `health`, `metrics`, `threaddump`, `info`, `env`

### Actuator config (add to `application.yml`):

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,threaddump,env
  endpoint:
    health:
      show-details: always
```

## Installation

```bash
git clone https://github.com/nesicvladimir/prod-inspector
cd prod-inspector
pip install -r requirements.txt
```

## Usage

```bash
# Basic
python main.py http://localhost:8080

# With Basic Auth
python main.py http://myapp:8080 --user admin --password secret

# Custom slow endpoint threshold (default: 200ms avg)
python main.py http://localhost:8080 --slow-threshold 500

# Custom timeout
python main.py http://localhost:8080 --timeout 10
```

## Safety

`prod-inspector` is **strictly read-only**. It only calls HTTP GET endpoints exposed by Spring Boot Actuator. It does not modify application state, trigger GC, or restart anything.

## How it works

1. Fetches `/actuator` to discover available endpoints
2. Collects data in parallel from: `health`, `threaddump`, `metrics/*`, `info`, `env`
3. Renders a human-readable snapshot in the terminal

All data is pulled live — no agents, no sidecars, no instrumentation required on the target app.

## Roadmap

- [ ] `--watch` mode: refresh snapshot every N seconds
- [ ] JMX fallback for apps without Actuator
- [ ] JSON output mode (`--output json`)
- [ ] Kubernetes support: auto-detect pods via `kubectl` and inspect across replicas
