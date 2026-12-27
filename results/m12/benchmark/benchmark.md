# M12 benchmark results

Generated (UTC): `2026-12-27T22:44:10.791950+00:00`; seed `20261228`; R=`3`.

Machine: Intel64 Family 6 Model 151 Stepping 2, GenuineIntel | 12 logical CPUs | RAM 16890322944 bytes | Windows-11-10.0.26300-SP0 | Python 3.14.4 | Node not installed.

Median and IQR use milliseconds; IQR = Q3 − Q1 (linear interpolation).

| Benchmark | Status | n | Median ms | Q1 ms | Q3 ms | IQR ms | Max ms |
|---|---|---:|---:|---:|---:|---:|---:|
| `count_len_128` | measured | 3 | 0.0255 | 0.0235 | 0.0347 | 0.0113 | 0.0440 |
| `dfa_dp_before_route` | measured | 3 | 0.2127 | 0.2125 | 0.2502 | 0.0377 | 0.2877 |
| `dfa_auto_route` | measured | 3 | 0.1233 | 0.1218 | 0.1409 | 0.0191 | 0.1585 |
| `dfa_matrix_reference` | measured | 3 | 0.1188 | 0.1169 | 0.1201 | 0.0032 | 0.1214 |
| `bloom_build_3000` | measured | 3 | 1594.1241 | 1568.1985 | 1620.1259 | 51.9274 | 1646.1277 |
| `bloom_lookup_1000` | measured | 3 | 387.7172 | 385.6789 | 407.8560 | 22.1771 | 427.9948 |
| `markov_mc_250` | measured | 3 | 19.8242 | 19.7577 | 28.0289 | 8.2712 | 36.2336 |
| `extension_evaluate_password` | skipped | 0 | n/a | n/a | n/a | n/a | n/a |

## N1/N3 checks

- N1 `count_len(94, [26,26,10,32], 128)` maximum sample: 0.0440 ms — PASS (<1000 ms).
- N3 Bloom design: 19,000,032 bytes / 20,000,000 bytes — PASS.
- N3 extension <50 ms: NOT MEASURED: Node.js is not installed; extension evaluation could not be measured..

Profile artifact: `E:\passaudit-vju\results\m12\benchmark\profiles\dfa_auto_after.prof` (top cumulative entries are embedded in JSON).
