# M12 optimization: DFA count path

Policy counts were cross-checked before timing. The previous auto rule forced DP for `hi <= 256`; the revised estimate accounts for sparse edges and may choose matrix exponentiation at `hi=128` when measured/cost estimates favor it.

- Raw product states: 7; after Hopcroft: 5.
- Same accepted count: `49022470950016013858117720948647919856273143976377616`.
- Before median: 0.1996 ms; after median: 0.1092 ms; speedup: 1.83×.
- cProfile artifacts: before `E:\passaudit-vju\results\m12\before\profiles\dfa_auto_before.prof`; after `E:\passaudit-vju\results\m12\after\profiles\dfa_auto_after.prof`.

Run `python experiments/benchmark.py --phase before --output-dir results/m12/before` on the parent revision and repeat with `--phase after --output-dir results/m12/after` to regenerate the before/after pair. The JSON files preserve per-repeat samples and machine configuration.