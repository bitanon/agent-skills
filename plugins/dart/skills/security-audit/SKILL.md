---
name: "security-audit"
description: "Audit a Dart library or app for security flaws: agree an attacker model, review each surface an attacker reaches against a checklist of the flaws that recur in crypto, codec and parsing code, challenge every finding before it counts, and report one table the owner picks fixes from. Use for a security review, an audit, \"is this safe?\", new API that handles keys, nonces, secrets or untrusted input, or before a release that touches them."
---

# Security audit

An audit is done when every surface an attacker reaches has been reviewed
against the checklist, every finding has survived an attempt to refute it,
and the owner has one table to pick fixes from. First read the repository's
notes (last section): its attacker model, scope and accepted risks.

## Hard rules

- **An audit reports; it changes no code.** Security behavior and API shape
  are the owner's call: give the options and what each costs users.
- **Evidence, or it is not a finding:** the file and line, the input or
  sequence that triggers it, and what the attacker gains under the model.
  A worry with no path to it goes under questions.
- **Challenge every finding before it counts.** A second reviewer, or a
  fresh pass that starts from the code and not from the claim, tries to
  refute it. Mark each verified, refuted or unverified.
- **No real secrets** in findings, tests or logs.
- **Accepted risks stay accepted,** unless new evidence changes one; then
  say what changed.
- **Disclosure is the owner's call.** A serious flaw in a released version
  goes to the owner before any public commit, issue or CHANGELOG text.

## Steps

1. **Agree the attacker model** and write it down: input over the network;
   a copy of stored data or a stolen locked device; brief access to an
   unlocked app; another app or user on the device; a reader of process
   memory after the fact (a crash dump, a swap file, a disclosure bug);
   root (usually out of scope). For a library, add a caller passing hostile
   input, an observer of ciphertexts, tags, timing and error text, and a
   careless caller who keeps every default.
2. **List the surfaces:** every public entry point that takes untrusted
   input (decoders, parsers, decrypt, verify, encoded hashes); every place
   a secret lives; every platform (VM, JavaScript, WebAssembly); the docs
   and defaults callers copy; the release pipeline.
3. **Review each surface** against the checklist, reading the code, not its
   docs. Note each candidate finding with its evidence.
4. **Merge duplicates,** then challenge each finding.
5. **Rate each one.** High: the attacker gets a secret or forges data.
   Medium: a crash or denial of service on untrusted input, a repeated
   nonce, or a default that leads callers there. Low: hardening and docs.
   Say whether a released version has it.
6. **Propose fixes,** smallest first. Mark each that changes output, errors
   or API as breaking, and name the test that fails today.
   - **A wipe** zeroes with `setRange` from a block of zeros (the
     `optimize` skill's byte idioms) and is measured like any hot-path
     change (one more write pass over a large working memory: 5.5-10% for
     a one-pass Argon2). It zeroes only what the object owns: never a
     shared table, the caller's key or input, or a result handed out.
   - **Whether a wipe pays is measured:** a native build hashes a known
     secret and scans its own memory for samples of each buffer (stored
     XOR a mask, read through a call that fails on a freed page), right
     after the call and after app-like allocation. Wipes matter for large
     buffers, buffers old enough to be promoted, and the time right after
     the call; small buffers that die young are overwritten either way.
   - **A fix no public test can see** names its proof: an instrumented
     scratch copy that checks every buffer is zero after the call, native
     and JIT, and fails when one wipe is removed. Pick input that makes
     every buffer non-zero.
7. **Report** (below), and stop. Each fix the owner picks goes through the
   `bug-fix` skill, with the `testing` skill's evidence table for crypto
   code, then `preflight` and `commit-and-changelog`.

## Checklist

### Secrets

- **In errors and logs:** an exception whose value or message holds key,
  nonce, passphrase or input bytes (`ArgumentError.value(key, ...)`, a
  `FormatException` that echoes its input), or a `toString` of an object
  that holds a key. A parse error that quotes what it could not read leaks
  too. Check every throw of a parser: name the field and its length, never
  its bytes.
- **Left behind:** derived keys, subkeys or keystream cached in long-lived
  objects or statics, or reachable through public fields. And what a
  finished call leaves in the heap:
  - a password hash's working memory (Argon2's blocks give the tag without
    the password; an early scrypt or PBKDF2 block tests a guess cheaply);
  - copies the code makes: a padded or hashed key, a saved key state, a
    list copied to clip its values, the UTF-8 bytes of a `String`;
  - the tag computed to check a message, which after a failed check is the
    right tag for the forgery;
  - a finished hash object: its buffer holds the end of the input, and a
    sponge's state runs backwards to any input shorter than one block;
  - a key kept by reference instead of copied;
  - a result that keeps the configuration it was made with, key included.

  Each message derives what it needs and zeroes its scratch buffers when
  done, on failure too. A call checks its inputs before it copies a key.
  The docs say what cannot be wiped: a `String`, copies the garbage
  collector made, pages swapped out.
- **Time that depends on a secret:** a tag, MAC, hash or key compared with
  `==` or an early exit; a branch or table index on secret data. Compare
  by OR-ing the differences of every byte, each masked with `& 0xFF`.
- **Weak randomness:** a key, nonce, salt or token from anything but a
  cryptographically secure generator; a token alphabet that skews.

### Nonces, counters and AEADs

- **Nonce reuse made easy:** an object that encrypts twice under one nonce;
  a reset that keeps the key; a random nonce too short for the message
  count (12 bytes: about 2^32 messages a key; 24 bytes: about 2^80); a
  nonce helper that truncates or pads silently.
- **Counter overflow:** a block counter that wraps back to a used block
  instead of refusing; the spec's length limit not enforced.
- **Unverified plaintext:** plaintext handed out before the tag is checked,
  an optional tag, or a tag shorter than the spec allows without a
  warning. Where a stream must release early, the docs say so.
- **Streams cut short:** Dart's default `Converter.bind` closes the sink
  when the source ends, even after an error, so a cut message gets its
  last block or tag and passes for whole; a cancel never reaches the sink,
  so its key is never zeroed. A converter that holds a key overrides
  `bind` so that an error or a cancel ends the message unfinished, zeroed
  and with no tag. A `fuse`d converter and a sink from
  `startChunkedConversion` end only at `close()`; the docs say so.
- **Key and nonce out of step:** a MAC key made once but used after the
  nonce changed; a tag that does not cover the AAD or the lengths.
- **Different from the references** for a documented form, unsaid.

### Platforms

Each finding here gets a test on the VM, JavaScript and WebAssembly.

- **64-bit values on JavaScript:** integers lose precision above 2^53 and
  bitwise operators truncate to 32 bits, so a nonce, counter or length
  that loses its high bits repeats nonces or makes wrong tags. Check every
  `<<`, `>>` and `&` on a value that can pass 2^32: a range check such as
  `((a | b) & ~0xFF) != 0` passes a value 2^32 away from a byte. Sweep
  every decoder with values 2^32 above and below valid ones.
- **Lengths of 2^32 on JavaScript:** an optimized build (`dart2js -O4`)
  drops index checks, a read past a typed list gives `undefined`, and
  `x ^ undefined` is `x`: a keystream loop whose length lost its high bits
  passes the rest of the message through as plaintext. Before any read,
  refuse every input (message, associated data, stream chunk) whose
  length, or a length made from it, reaches 2^32. A fake list whose
  `length` is 2^32 and whose reads throw tests it without 4 GiB.
- **Bounds checks removed on the VM:** a function marked
  `vm:unsafe:no-bounds-checks` corrupts memory on a bad index, in AOT code
  only, also where it is inlined into a caller without the pragma. Check
  the proof in its comment for every caller and list type, and run its
  tests AOT-compiled (`dart test -p vm -c exe`).
- **Byte stores on WebAssembly:** a store of a value outside 0..255
  through a `Uint8List` view of a wider buffer may not truncate. Mask it.
- **Values outside 0..255** in `List<int>` input (`Int8List`, `codeUnits`):
  each is read as its low byte, or rejected, as the docs say, the same on
  every platform.

### Untrusted input

- **Crashes:** every decoder and parser on empty, cut-short, oversized and
  all-byte-value input, and on every type its signature allows (a `Set`
  or lazy `Iterable` where the code casts to `List`): a `RangeError` or
  type error instead of the documented exception.
- **Denial of service:** a quadratic loop or no length cap; a buffer
  allocated from a length before it is checked; work factors read from an
  encoded hash with no cap; a chunked sink that copies what it holds back
  on every chunk.
- **Parameters outside their limits** accepted, giving wrong output or no
  return (a base below 2) instead of a throw.
- **Ambiguous parsing:** input two decoders read differently, look-alike
  separators, a non-canonical form accepted where a canonical one is
  compared. The notes say how strict each format is; a lenient one says
  so in its docs and says to compare decoded bytes, not text.
- **Text to bytes:** a `String` made into bytes with `codeUnits` or Latin-1
  where UTF-8 was meant.

### Defaults and docs

- A default or preset weaker than current guidance (OWASP's for password
  hashing) without a warning.
- An example that teaches a fixed salt, a reused nonce, a fast generator
  or an unauthenticated mode as enough.
- A claim the code does not keep: "constant time", "secure random",
  "authenticated", "throws for …", or a cost it understates.

### Release pipeline

- Publishing with no required reviewer, or from a branch rather than a
  version tag; an input that lets a workflow publish without the tests.
- Actions pinned by tag instead of a full commit SHA; a third-party action
  where the platform's own CLI would do.
- A SECURITY.md without a working contact and the supported versions.

## Report

1. The attacker model, the surfaces reviewed, and any not reviewed, with
   why.
2. The findings, most severe first:

   | ID | Severity | Surface | Finding | Evidence (file:line, trigger) | Verdict | Released? | Fix | Breaking? |
   | -- | -------- | ------- | ------- | ----------------------------- | ------- | --------- | --- | --------- |

3. What holds: the surfaces checked and found sound.
4. Refuted findings, one line each, so nobody reports them again.
5. The decisions the owner must make.

## In this repository

Read `.claude/security-audit-notes.md` at the repository root when it
exists: the attacker model, scope, accepted risks, and the repository's own
surfaces and traps. Where the two disagree, the repository's notes win.
