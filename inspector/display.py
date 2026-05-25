import sys
from .snapshot import AppSnapshot

# ANSI color codes
RESET  = "\033[0m"
BOLD   = "\033[1m"
DIM    = "\033[2m"
RED    = "\033[91m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
CYAN   = "\033[96m"
WHITE  = "\033[97m"
BG_RED = "\033[41m"


def _supports_color() -> bool:
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


USE_COLOR = _supports_color()


def c(text: str, *codes: str) -> str:
    if not USE_COLOR:
        return text
    return "".join(codes) + text + RESET


def _bar(percent: float, width: int = 20) -> str:
    filled = int(width * percent / 100)
    bar = "█" * filled + "░" * (width - filled)
    if percent >= 85:
        color = RED
    elif percent >= 65:
        color = YELLOW
    else:
        color = GREEN
    return c(bar, color)


def _status_color(status: str) -> str:
    status = status.upper()
    if status == "UP":
        return c(status, GREEN, BOLD)
    elif status in ("DOWN", "OUT_OF_SERVICE"):
        return c(status, RED, BOLD)
    else:
        return c(status, YELLOW, BOLD)


def _uptime_str(seconds: int) -> str:
    d = seconds // 86400
    h = (seconds % 86400) // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    parts = []
    if d:
        parts.append(f"{d}d")
    if h:
        parts.append(f"{h}h")
    if m:
        parts.append(f"{m}m")
    parts.append(f"{s}s")
    return " ".join(parts)


def _divider(title: str = "", width: int = 60) -> str:
    if title:
        pad = width - len(title) - 4
        return c(f"── {title} " + "─" * pad, CYAN)
    return c("─" * width, DIM)


def print_snapshot(snapshot: AppSnapshot):
    print()
    print(c("╔══════════════════════════════════════════════════════════╗", CYAN))
    print(c("║           PRODUCTION INSPECTOR — SNAPSHOT                ║", CYAN, BOLD))
    print(c("╚══════════════════════════════════════════════════════════╝", CYAN))
    print()

    # Header
    app_name = snapshot.app_name or "unknown"
    print(f"  {c('Target:', DIM)}      {c(snapshot.base_url, WHITE, BOLD)}")
    print(f"  {c('App:', DIM)}         {c(app_name, WHITE)}")
    if snapshot.java_version:
        print(f"  {c('Java:', DIM)}        {snapshot.java_version}")
    if snapshot.uptime_seconds is not None:
        print(f"  {c('Uptime:', DIM)}      {_uptime_str(snapshot.uptime_seconds)}")
    print(f"  {c('Endpoints:', DIM)}   {', '.join(snapshot.available_endpoints) or 'none detected'}")
    print()

    # Warnings box
    if snapshot.warnings:
        print(c("  ⚠  WARNINGS", YELLOW, BOLD))
        for w in snapshot.warnings:
            print(f"     {c('!', YELLOW)} {w}")
        print()

    # Health
    print(_divider("HEALTH"))
    if snapshot.health:
        print(f"  Status:  {_status_color(snapshot.health.status)}")
        if snapshot.health.components:
            for name, status in snapshot.health.components.items():
                print(f"    {c('·', DIM)} {name:<20} {_status_color(status)}")
    else:
        print(f"  {c('n/a', DIM)}")
    print()

    # Memory
    print(_divider("MEMORY"))
    if snapshot.memory:
        m = snapshot.memory
        bar = _bar(m.heap_percent)
        heap_color = RED if m.heap_percent >= 85 else (YELLOW if m.heap_percent >= 65 else GREEN)
        print(f"  Heap:      {bar}  {c(f'{m.heap_percent:.1f}%', heap_color, BOLD)}  "
              f"({m.heap_used_mb:.0f} MB / {m.heap_max_mb:.0f} MB)")
        print(f"  Non-heap:  {m.non_heap_used_mb:.0f} MB")
    else:
        print(f"  {c('n/a', DIM)}")
    print()

    # Threads
    print(_divider("THREADS"))
    if snapshot.threads:
        t = snapshot.threads
        print(f"  Total:     {c(str(t.total), WHITE, BOLD)}")
        print(f"  Runnable:  {c(str(t.runnable), GREEN)}")
        print(f"  Waiting:   {c(str(t.waiting), YELLOW)}")
        blocked_str = str(len(t.blocked))
        print(f"  Blocked:   {c(blocked_str, RED, BOLD) if t.blocked else c('0', GREEN)}")
        if t.blocked:
            print(f"\n  {c('Blocked threads:', RED, BOLD)}")
            for name in t.blocked[:10]:
                print(f"    {c('⚑', RED)} {name}")
            if len(t.blocked) > 10:
                print(f"    {c(f'... and {len(t.blocked) - 10} more', DIM)}")
    else:
        print(f"  {c('n/a', DIM)}")
    print()

    # Slow endpoints
    print(_divider("HTTP ENDPOINTS  (slow / notable)"))
    if snapshot.slow_endpoints:
        print(f"  {'METHOD':<8} {'URI':<35} {'COUNT':>6}  {'AVG ms':>8}  {'MAX ms':>8}")
        print(f"  {c('─' * 72, DIM)}")
        for e in snapshot.slow_endpoints[:15]:
            avg_color = RED if e.avg_ms >= 1000 else (YELLOW if e.avg_ms >= 500 else RESET)
            max_color = RED if e.max_ms >= 2000 else (YELLOW if e.max_ms >= 1000 else RESET)
            method_color = CYAN if e.method == "GET" else YELLOW
            uri_display = e.uri if len(e.uri) <= 35 else e.uri[:32] + "..."
            print(f"  {c(e.method, method_color):<8} {uri_display:<35} {e.count:>6}  "
                  f"{c(f'{e.avg_ms:.0f}', avg_color):>8}  {c(f'{e.max_ms:.0f}', max_color):>8}")
        if not snapshot.slow_endpoints:
            print(f"  {c('No slow endpoints detected', GREEN)}")
    else:
        print(f"  {c('No slow endpoints detected ✓', GREEN)}")
    print()

    print(_divider())
    print()
