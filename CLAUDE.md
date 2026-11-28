# Claude Code V1 construction assignment

Read STATE.md, standards/BASELINE.md, standards/ACCEPTANCE.md, standards/roster.json and standards/contract-format.md. They control this work. No runtime development, new infrastructure, app changes or private data.

Phase 1: Eight branches lane/executive, lane/personal, lane/legal, lane/business, lane/engineering, lane/knowledge, lane/operations, lane/governance; separate Git worktrees, one writer per lane. Fan out within available capacity. Each lane writes only source/<lane>/<id>.json, exactly one per assigned role. Run python tests/validate.py --lane <lane>, and python tests/test_validate.py. Commit and open one PR per lane against main. Return exact PR URLs, commit IDs and actual check results. No merge, self-approval, bypass, or modifying frozen tests, standards, CI, distribution, other lanes or Max Connection. One targeted correction per failed lane, then report blocker. No duplicate research or architecture report.

Phase 2: Advisor independently examines each exact diff, results and semantics; merge only after required checks and distinct approval. Advisor owns full integration and generated distribution; Claude does not publish or install. All contracts and package must pass complete validation. Do not hand-edit generated files.

Phase 3: Advisor conducts authorized G2/G3 live qualification with fictional data. Founder accepts and STOP. If a missing capability blocks tests, report precise gap; do not redesign Max Connection. Use STATE.md for successor continuity.
