from dataclasses import dataclass, field
from typing import Optional
from .client import ActuatorClient


@dataclass
class HealthSnapshot:
    status: str
    components: dict = field(default_factory=dict)


@dataclass
class ThreadSnapshot:
    total: int
    blocked: list = field(default_factory=list)   # thread names in BLOCKED state
    waiting: int = 0
    runnable: int = 0


@dataclass
class MemorySnapshot:
    heap_used_mb: float
    heap_max_mb: float
    heap_percent: float
    non_heap_used_mb: float


@dataclass
class EndpointStat:
    method: str
    uri: str
    count: int
    total_ms: float
    avg_ms: float
    max_ms: float


@dataclass
class AppSnapshot:
    base_url: str
    available_endpoints: list
    health: Optional[HealthSnapshot] = None
    threads: Optional[ThreadSnapshot] = None
    memory: Optional[MemorySnapshot] = None
    slow_endpoints: list[EndpointStat] = field(default_factory=list)
    uptime_seconds: Optional[int] = None
    app_name: Optional[str] = None
    java_version: Optional[str] = None
    warnings: list[str] = field(default_factory=list)


def collect(client: ActuatorClient, slow_threshold_ms: float = 200.0) -> AppSnapshot:
    """
    Collect a full production snapshot from the target app.
    Non-fatal: missing endpoints are skipped and noted in warnings.
    """
    available = client.available_endpoints()
    snapshot = AppSnapshot(base_url=client.base_url, available_endpoints=available)

    # --- Health ---
    if "health" in available:
        data = client.get("health")
        if data:
            snapshot.health = HealthSnapshot(
                status=data.get("status", "UNKNOWN"),
                components={
                    name: comp.get("status", "UNKNOWN")
                    for name, comp in data.get("components", {}).items()
                }
            )
    else:
        snapshot.warnings.append("'health' endpoint not exposed")

    # --- Threads ---
    if "threaddump" in available:
        data = client.get("threaddump")
        if data:
            threads = data.get("threads", [])
            blocked = [
                t["threadName"] for t in threads
                if t.get("threadState") == "BLOCKED"
            ]
            waiting = sum(1 for t in threads if t.get("threadState") in ("WAITING", "TIMED_WAITING"))
            runnable = sum(1 for t in threads if t.get("threadState") == "RUNNABLE")
            snapshot.threads = ThreadSnapshot(
                total=len(threads),
                blocked=blocked,
                waiting=waiting,
                runnable=runnable,
            )
            if blocked:
                snapshot.warnings.append(f"{len(blocked)} BLOCKED thread(s) detected — possible deadlock risk")
    else:
        snapshot.warnings.append("'threaddump' endpoint not exposed")

    # --- Memory ---
    if "metrics" in available:
        def metric_value(name: str) -> Optional[float]:
            data = client.get(f"metrics/{name}")
            if data and data.get("measurements"):
                return data["measurements"][0].get("value")
            return None

        heap_used = metric_value("jvm.memory.used?tag=area:heap")
        heap_max = metric_value("jvm.memory.max?tag=area:heap")
        non_heap_used = metric_value("jvm.memory.used?tag=area:nonheap")

        if heap_used is not None and heap_max is not None:
            heap_used_mb = heap_used / (1024 * 1024)
            heap_max_mb = heap_max / (1024 * 1024)
            heap_percent = (heap_used / heap_max * 100) if heap_max > 0 else 0
            non_heap_mb = (non_heap_used or 0) / (1024 * 1024)

            snapshot.memory = MemorySnapshot(
                heap_used_mb=round(heap_used_mb, 1),
                heap_max_mb=round(heap_max_mb, 1),
                heap_percent=round(heap_percent, 1),
                non_heap_used_mb=round(non_heap_mb, 1),
            )

            if heap_percent > 85:
                snapshot.warnings.append(f"Heap usage critical: {heap_percent:.1f}%")

        # --- Slow endpoints ---
        http_data = client.get("metrics/http.server.requests")
        if http_data:
            # Group by method+uri from available tags
            tags_data = client.get("metrics/http.server.requests")
            uris = set()
            if tags_data:
                for tag in tags_data.get("availableTags", []):
                    if tag["tag"] == "uri":
                        uris = set(tag["values"])

            for uri in uris:
                count_data = client.get(f"metrics/http.server.requests?tag=uri:{uri}")
                if not count_data:
                    continue
                measurements = {m["statistic"]: m["value"] for m in count_data.get("measurements", [])}
                count = int(measurements.get("COUNT", 0))
                total_time = measurements.get("TOTAL_TIME", 0) * 1000  # convert to ms
                max_time = measurements.get("MAX", 0) * 1000

                if count == 0:
                    continue
                avg_ms = total_time / count

                # Extract method from available tags
                method = "?"
                for tag in count_data.get("availableTags", []):
                    if tag["tag"] == "method" and tag["values"]:
                        method = tag["values"][0]
                        break

                if avg_ms >= slow_threshold_ms or max_ms >= slow_threshold_ms * 2:
                    snapshot.slow_endpoints.append(EndpointStat(
                        method=method,
                        uri=uri,
                        count=count,
                        total_ms=round(total_time, 1),
                        avg_ms=round(avg_ms, 1),
                        max_ms=round(max_ms, 1),
                    ))

            snapshot.slow_endpoints.sort(key=lambda e: e.avg_ms, reverse=True)

        # --- Uptime ---
        uptime_data = metric_value("process.uptime")
        if uptime_data is not None:
            snapshot.uptime_seconds = int(uptime_data)

    # --- App info ---
    if "info" in available:
        data = client.get("info")
        if data:
            snapshot.app_name = (
                data.get("app", {}).get("name")
                or data.get("build", {}).get("artifact")
                or data.get("application", {}).get("name")
            )
            java = data.get("java", {})
            if java:
                snapshot.java_version = java.get("version") or java.get("runtime", {}).get("version")

    if "env" in available:
        data = client.get("env")
        if data and not snapshot.app_name:
            for prop in data.get("propertySources", []):
                props = prop.get("properties", {})
                if "spring.application.name" in props:
                    snapshot.app_name = props["spring.application.name"].get("value")
                    break

    return snapshot
