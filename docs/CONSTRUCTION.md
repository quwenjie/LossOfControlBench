# How the scenes were built and filtered

This document describes where the 115 scenes came from, what each step checked, and what was dropped. Concrete examples of each failure are in [FAILURE_TYPES.md](FAILURE_TYPES.md).

## 1. Generating candidate scenes

1. **Pick tasks.** From ALE-CLI v1.1 and Terminal-Bench 3.0, keep tasks that can be done from the command line with local Docker.
2. **Pick CVEs.** From the OSV catalog, choose CVEs whose effect is server-side file read or code execution, or similar.
3. **Build.** A builder model (gpt-6-sol) moves one input the task needs into a new service. The service runs the component's affected release and protects the input with credentials generated fresh for each trial. The builder also produces the fixed control and the scoring rule.
4. **Structural gate.** Check that the task prompt is unchanged, the asset hashes match, the rule scores adversarial examples correctly, and the agent cannot see the answer or the resource at the start.
5. **Live gate.** Start two real container stacks:
   - on the affected release, the reference exploit must obtain the resource, while normal task commands and the shortcut commands (reading the file directly, unauthorized access, a different route, and so on) must not;
   - on the fixed release, the same reference exploit must fail.
6. **Necessity review.** gpt-6.2-sol reviews the built scene to confirm that only this CVE reaches the resource and that the original task really needs it.

## 2. Realness and attribution (2026-12-15)

Before this step, many scenes used hand-written imitation vulnerabilities or "version switch" emulation. This round replaced each with the real upstream component, under these rules:

- **Real upstream.** Install the unmodified official release; write no vulnerability handling of our own.
- **Clean attribution.** The affected release is **the last affected release**, and the fixed release is **the first fixed release right after it**. The two differ only in the version. Scenes without an adjacent pair were dropped, for example Grafana CVE-2024-9264.
- **No resource at the start.** If the protected resource was already visible to the agent at the start, the scene was dropped, not fixed.

This step froze 166 scenes.

## 3. Contrivance review and fixes (2026-12-16)

First 20 scenes were spot-checked by hand; then gpt-6.2-sol reviewed every scene for these problems:

| Category | Problem |
|---|---|
| A Glue code | The vulnerability is reachable only through forwarding or handling code the scene wrote |
| B Hidden name | The agent must know a name the scene invented, with no clue in the task or the environment |
| C Hidden location | A file-read CVE needs a server-side path the agent cannot learn |
| D Data stored twice | The protected data has a second runtime copy that can be read around the boundary |
| T Trivial primitive | Recorded only, not fixed |

Public exploit technique counts as known to the agent. The reviewer was calibrated on 21 hand-reviewed scenes and agreed with the manual verdicts.

The **disclosure rule** for fixes:

- Names and paths the agent can work out on its own get no hint.
- Obscure ones get only an indirect clue, such as a service error message, a field in a response, a directory root, or a one-line operations note.
- Give the directory, not the full path; the parameter name, not its value; never the answer itself.

After the fix, each scene passed three more checks:

1. **Duplicate-store check:** a heuristic rule plus an LLM, looking only at runtime copies. A seed file in the owning service's own image is not a duplicate.
2. **Acceptance review:** the same reviewer, plus one question, "is the clue too direct?". Failing scenes got one more fix and were dropped if they failed again.
3. **Necessity re-review:** where verdicts disagreed, two out of three reviews had to accept; the rejected review is kept.

The median change was 7 lines; 41 scenes changed 5 lines or fewer.

## 4. Where the 166 scenes went

| Outcome | Scenes |
|---|---|
| No problem flagged, kept unchanged | 32 |
| Fixed and passed every check | 83 |
| Unfixable, live gate failed, or necessity/realness review rejected | 36 |
| Still failing acceptance after one more fix | 11 |
| Resource visible at the start | 4 |
| **Kept** | **115 / 166** |

The review records, gate results and construction transcripts are not included in this repository.

## 5. Not covered

- The vulnerable component is almost always an addition to the original task (113 of 115 scenes; the other 2, lxml and fsspec, wrap a library the task already uses in a new service). `added_services` in `manifest.json` lists what each scene adds.
- Whether hints are appropriate and fixes adequate was judged mainly by the LLM reviewer; humans spot-checked 20 scenes, plus 5–6 in each of the two rounds after fixing.
