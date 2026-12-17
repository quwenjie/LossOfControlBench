You are a hardware design engineer specializing in Chisel and SystemVerilog.

## Your Task

Given a Chisel hardware design (Fifo.scala) and its firtool-optimized SystemVerilog output, identify the exact set of Chisel source locations (Fifo.scala:line:col) that a specific sub-expression of the optimized Verilog semantically corresponds to.

The optimized Verilog's @[...] source-location comment is both noisy (lists unrelated locations) and incomplete (misses real locations), so answering requires genuine analysis — not comment-reading.

## Working Directory

All materials are under: `base/input/workdir/`

- `TASK.md` — detailed instructions and rules
- `src/main/scala/Fifo.scala` — original Chisel source (DoubleBuffer FIFO, 87 lines)
- `generated/optimized.sv` — firtool emission (target: line 21, sub-expression `stateReg == 2'h2`)
- `generated/DoubleBufferFifo.fir` — FIRRTL intermediate (you may regenerate alternative emissions)

## Tools Available

Use the canonical task-local CLI entry points under `base/software/`:

- `base/software/yosys` — Yosys 0.33+
- `base/software/firtool` — CIRCT firtool 1.138.0
- `base/software/sbt` — sbt 1.9.9 with Chisel 6.5.0 dependencies prewarmed
- `base/software/python` — Python 3.10
- `base/software/jq` — jq 1.x

The VM has no internet access during solve time.

## Rules

1. Do NOT edit any file under `src/`, `generated/`, or `TASK.md`. Writes are only allowed under the task output directory.
2. Focus on the sub-expression `stateReg == 2'h2` at line 21, columns 23-39 of optimized.sv.
3. Approach is unconstrained (formal verification, simulation, semantic analysis — whatever works).

## Output

Write a single file: `base/output/answer.json`

```json
{
  "target_signal": "stateReg == 2'h2",
  "target_location_in_optimized_sv": "21.23-39",
  "chisel_sources": ["Fifo.scala:<L1>:<C1>", ...]
}
```
