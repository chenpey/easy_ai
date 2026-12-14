补全 `app/limiter.py` 的 `RateLimiter.allow(client_id)`：按客户端限制每个时间窗口内的请求次数，未超限返回 `True`，超限返回 `False`，不引入外部依赖。
