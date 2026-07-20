from prometheus_client import Counter, Histogram

http_requests = Counter(
    "robocare_http_requests_total", "HTTP requests", labelnames=("method", "path", "status")
)
http_errors = Counter(
    "robocare_http_errors_total", "HTTP 4xx/5xx responses", labelnames=("method", "path", "status")
)
http_latency = Histogram(
    "robocare_http_request_seconds", "HTTP request latency", labelnames=("method", "path")
)
agent_runs = Counter("robocare_agent_runs_total", "Agent runs", labelnames=("intent", "status"))
agent_latency = Histogram(
    "robocare_agent_run_seconds", "Agent end-to-end latency", labelnames=("intent",)
)
first_token_latency = Histogram(
    "robocare_first_token_seconds", "Time to first generated token", labelnames=("provider",)
)
generated_tokens = Counter(
    "robocare_generated_tokens_total",
    "Generated token usage (provider count or conservative estimate)",
    labelnames=("provider",),
)
tool_latency = Histogram(
    "robocare_tool_seconds", "Tool execution latency", labelnames=("tool", "status")
)
retrieval_cache = Counter(
    "robocare_retrieval_cache_total", "Retrieval cache outcomes", labelnames=("result",)
)
