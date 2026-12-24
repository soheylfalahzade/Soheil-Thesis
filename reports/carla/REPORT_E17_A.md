# Stage A - tuning of va_g on dev seeds 7500-7507 (level busy, straight-only)

| config | override | mean delay_ng (both scenarios) | stat | nsd | lock runs (stat / nsd) | p95_ng (stat / nsd) |
|---|---|---|---|---|---|---|
| base | {} | 11.37 | 8.90 | 13.85 | 0 / 3 | 39.2 / 50.4 |
| mg45 | {"max_green": 45.0} | 10.79 | 8.66 | 12.92 | 0 / 3 | 38.2 / 39.6 |
| mg30 | {"max_green": 30.0} | 9.12 | 6.72 | 11.52 | 1 / 0 | 28.9 / 36.9 |
| mg20 | {"max_green": 20.0} | 8.25 | 5.40 | 11.10 | 0 / 0 | 19.6 / 37.0 |
| mg30p2 | {"max_green": 30.0, "passage": 2.0} | 8.74 | 5.71 | 11.76 | 0 / 1 | 23.1 / 42.2 |

**Chosen (lowest mean delay_ng): mg20 {"max_green": 20.0}**

