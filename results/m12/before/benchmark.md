# M12 benchmark results

Generated (UTC): `2026-12-27T22:42:05.530674+00:00`; seed `20261228`; R=`30`.

Machine: Intel64 Family 6 Model 151 Stepping 2, GenuineIntel | 12 logical CPUs | RAM 16890322944 bytes | Windows-11-10.0.26300-SP0 | Python 3.14.4 | Node not installed.

Median and IQR use milliseconds; IQR = Q3 − Q1 (linear interpolation).

| Benchmark | Status | n | Median ms | Q1 ms | Q3 ms | IQR ms | Max ms |
|---|---|---:|---:|---:|---:|---:|---:|
| `count_len_128` | measured | 30 | 0.0153 | 0.0152 | 0.0157 | 0.0005 | 0.0395 |
| `dfa_dp_before_route` | measured | 30 | 0.1961 | 0.1948 | 0.2003 | 0.0055 | 0.2542 |
| `dfa_auto_route` | measured | 30 | 0.1996 | 0.1966 | 0.2111 | 0.0146 | 0.2857 |
| `dfa_matrix_reference` | measured | 30 | 0.1071 | 0.1066 | 0.1082 | 0.0016 | 0.1802 |
| `bloom_build_3000` | measured | 30 | 1359.2994 | 1343.3180 | 1366.9498 | 23.6318 | 1397.4425 |
| `bloom_lookup_1000` | measured | 30 | 352.3060 | 346.8758 | 356.3180 | 9.4422 | 399.0112 |
| `markov_mc_250` | measured | 30 | 19.3081 | 19.0861 | 19.4683 | 0.3822 | 32.8785 |
| `extension_evaluate_password` | skipped | 0 | n/a | n/a | n/a | n/a | n/a |

## N1/N3 checks

- N1 `count_len(94, [26,26,10,32], 128)` maximum sample: 0.0395 ms — PASS (<1000 ms).
- N3 Bloom design: 19,000,032 bytes / 20,000,000 bytes — PASS.
- N3 extension <50 ms: NOT MEASURED: Node.js is not installed; extension evaluation could not be measured..

Profile artifact: `results\m12\before\profiles\dfa_auto_before.prof` (top cumulative entries are embedded in JSON).
