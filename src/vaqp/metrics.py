from __future__ import annotations

from collections import Counter
from threading import Lock


class Metrics:
    def __init__(self) -> None:
        self._lock = Lock()
        self.queries = 0
        self.verified = 0
        self.repairs = 0
        self.routes: Counter[str] = Counter()
        self.total_latency_ms = 0.0

    def observe(self, response) -> None:
        with self._lock:
            self.queries += 1
            self.verified += int(response.verification.passed)
            self.repairs += sum(result.repaired for result in response.results)
            self.total_latency_ms += response.total_latency_ms
            self.routes.update(result.step.strategy.value for result in response.results)

    def prometheus(self) -> str:
        with self._lock:
            lines = [
                "# HELP vaqp_queries_total Queries processed.",
                "# TYPE vaqp_queries_total counter",
                f"vaqp_queries_total {self.queries}",
                "# HELP vaqp_verified_total Queries passing verification.",
                "# TYPE vaqp_verified_total counter",
                f"vaqp_verified_total {self.verified}",
                "# HELP vaqp_repairs_total Fallback repairs executed.",
                "# TYPE vaqp_repairs_total counter",
                f"vaqp_repairs_total {self.repairs}",
                "# HELP vaqp_query_latency_ms_sum Total query latency.",
                "# TYPE vaqp_query_latency_ms_sum counter",
                f"vaqp_query_latency_ms_sum {self.total_latency_ms:.3f}",
            ]
            for route, count in sorted(self.routes.items()):
                lines.append(f'vaqp_routes_total{{strategy="{route}"}} {count}')
            return "\n".join(lines) + "\n"


METRICS = Metrics()

