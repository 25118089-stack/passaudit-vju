# M12 benchmark results

Generated (UTC): `2026-12-27T22:45:55.223532+00:00`; seed `20261228`; R=`30`.

Machine: Intel64 Family 6 Model 151 Stepping 2, GenuineIntel | 12 logical CPUs | RAM 16890322944 bytes | Windows-11-10.0.26300-SP0 | Python 3.14.4 | Node not installed.

Median and IQR use milliseconds; IQR = Q3 − Q1 (linear interpolation).

| Benchmark | Status | n | Median ms | Q1 ms | Q3 ms | IQR ms | Max ms |
|---|---|---:|---:|---:|---:|---:|---:|
| `count_len_128` | measured | 30 | 0.0154 | 0.0153 | 0.0158 | 0.0005 | 0.0422 |
| `dfa_dp_before_route` | measured | 30 | 0.1982 | 0.1958 | 0.2030 | 0.0073 | 0.2896 |
| `dfa_auto_route` | measured | 30 | 0.1092 | 0.1077 | 0.1137 | 0.0060 | 0.2076 |
| `dfa_matrix_reference` | measured | 30 | 0.1055 | 0.1052 | 0.1058 | 0.0006 | 0.1116 |
| `bloom_build_3000` | measured | 30 | 1368.2336 | 1356.4299 | 1385.8313 | 29.4014 | 1403.6797 |
| `bloom_lookup_1000` | measured | 30 | 348.4536 | 345.5861 | 353.3675 | 7.7815 | 358.6775 |
| `markov_mc_250` | measured | 30 | 19.4488 | 19.2599 | 19.6233 | 0.3634 | 32.5189 |
| `extension_evaluate_password` | skipped | 0 | n/a | n/a | n/a | n/a | n/a |

## N1/N3 checks

- N1 `count_len(94, [26,26,10,32], 128)` maximum sample: 0.0422 ms — PASS (<1000 ms).
- N3 Bloom design: 19,000,032 bytes / 20,000,000 bytes — PASS.
- N3 extension <50 ms: NOT MEASURED: Node.js is not installed; extension evaluation could not be measured..

Profile artifact: `E:\passaudit-vju\results\m12\after\profiles\dfa_auto_after.prof` (top cumulative entries are embedded in JSON).
