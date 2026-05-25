#!/usr/bin/env python3
"""
prod-inspector — Safe, read-only production snapshot for Spring Boot apps.

Usage:
  python main.py <actuator-base-url> [options]

Examples:
  python main.py http://localhost:8080
  python main.py http://myapp:8080 --user admin --password secret
  python main.py http://myapp:8080 --slow-threshold 500
"""

import argparse
import sys
from inspector.client import ActuatorClient
from inspector.snapshot import collect
from inspector.display import print_snapshot


def main():
    parser = argparse.ArgumentParser(
        prog="prod-inspector",
        description="Safe, read-only production snapshot for Spring Boot Actuator apps.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py http://localhost:8080
  python main.py http://myapp:8080 --user admin --password secret
  python main.py http://myapp:8080 --slow-threshold 500 --timeout 10
        """
    )
    parser.add_argument("url", help="Base URL of the Spring Boot app (e.g. http://localhost:8080)")
    parser.add_argument("--user", "-u", help="HTTP Basic Auth username", default=None)
    parser.add_argument("--password", "-p", help="HTTP Basic Auth password", default=None)
    parser.add_argument("--slow-threshold", "-s", type=float, default=200.0,
                        help="Avg response time (ms) above which endpoints are flagged as slow (default: 200)")
    parser.add_argument("--timeout", "-t", type=int, default=5,
                        help="HTTP timeout in seconds (default: 5)")

    args = parser.parse_args()

    client = ActuatorClient(
        base_url=args.url,
        username=args.user,
        password=args.password,
        timeout=args.timeout,
    )

    try:
        print(f"\n  Connecting to {args.url}...")
        snapshot = collect(client, slow_threshold_ms=args.slow_threshold)
        print_snapshot(snapshot)
    except ConnectionError as e:
        print(f"\n  ✗ {e}", file=sys.stderr)
        sys.exit(1)
    except TimeoutError as e:
        print(f"\n  ✗ {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n  Interrupted.")
        sys.exit(0)


if __name__ == "__main__":
    main()
