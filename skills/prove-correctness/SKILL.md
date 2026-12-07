---
name: "prove-correctness"
description: "Prove an implementation matches its spec with evidence from outside the code: cited known-answer vectors, differential tests against independent implementations, agreement between every path, rare branches hit on purpose, every platform, and a mutation spot-check. Use for a new algorithm, a refactor, an audit, or \"is this correct?\"."
---

# Prove correctness

"Correct" is a claim about evidence: every variant and path of the code
gives the answer a source outside the code gives. Build that evidence
layer by layer, and report it as a table with the gaps named. First read
the repository's notes (last section): its references, test layout and
known traps.

## Hard rules

- **A round trip proves nothing alone.** Decode of encode, decrypt of
  encrypt: a completely wrong transform can still round-trip. Every variant
  needs a check whose expected value comes from outside the code.
- **Never invent a vector.** Cite its source (RFC, FIPS, NIST, the
  reference repository). If none exists, generate it with an independent
  implementation and record the exact command in a comment.
- **A skipped test is not a passing one.** A vector test that runs only on
  the VM leaves the web unproven; say so.
- **Don't change a test to make it pass.** A test that disagrees with a
  cited source is a finding: report it and ask.

## Layers

1. **Known answers from the spec.** For every variant, parameter set, key
   or output size: the spec's own vectors, plus the edge lengths (empty,
   one byte, one block, one block ± 1, several blocks).
2. **Differential against independent implementations.** Same input,
   byte-for-byte equal output, over every length from 0 to a few blocks
   past every threshold, random inputs from several seeds, for every
   variant both sides support. One reference that agrees is evidence; two
   that agree with each other and with you are better.
3. **Agreement between paths.** Every way to reach the same result must
   give it: one-shot and streaming with chunk sizes 1, odd and large;
   convenience functions and the classes behind them; each input list
   type (`Uint8List`, views at offsets 1-7, plain `List<int>`); and the
   platform twins (a 32-bit or web path against the VM path).
4. **Rejection.** Invalid input throws the documented error, with the
   documented message: bad lengths, bad characters, out-of-range values,
   a changed tag or checksum. Authenticated data must fail closed.
5. **Rare branches, hit on purpose.** A carry, a counter wrap, a partial
   final block, a fix-up path: find an input that reaches it (brute force
   with an instrumented scratch copy), and add it as a named test with an
   external expected value. Random inputs seldom reach these.
6. **Every platform.** Run the tests on the VM, JavaScript and WebAssembly:
   number handling differs between them.
7. **Do the tests bite?** In a separate copy (`git worktree add
   ../<repo>-mutant HEAD`), break the code on purpose: flip a constant, drop
   a mask, swap two rounds, change a boundary by one. Run the tests; each
   mutation must fail at least one. A mutation that survives marks a gap:
   add the test that kills it. Never mutate the owner's working tree.

For a change to existing code whose output must not change, also run the
`optimize` skill's differential dump (section "Proving it") between the
baseline and the new build.

## Report

One row per variant or path:

| Variant | Known answers (source) | Differential (reference, range) | Paths agree | Rejects | Rare branches | Platforms | Mutations killed |
| ------- | ---------------------- | ------------------------------- | ----------- | ------- | ------------- | --------- | ---------------- |

Then the gaps: what is unproven, why, and the test that would close it.
Say "proven" only when every column is filled for every row.

## In this repository

Read `.claude/prove-correctness-notes.md` at the repository root when it
exists. It holds only what this file cannot know: the trusted references,
where each kind of test lives, and the repository's own traps. Where the
two disagree, the repository's notes win.
