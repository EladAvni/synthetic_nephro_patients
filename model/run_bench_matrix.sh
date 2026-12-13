#!/bin/zsh
# M3 matrix: 3 models x 3 CPU throttles, in the offscreen document; plus a tab cross-check at 4x for the pruned model.
cd "$(dirname "$0")"
out=results_m3_bench.jsonl; : > $out
for m in role e5-pruned e5-full; do
  for r in 1 4 6; do node bench_driver.mjs $m $r >> $out 2>>bench_errors.log; done
done
node bench_driver.mjs e5-pruned 4 --tab >> $out 2>>bench_errors.log
echo done >> bench_done.flag
