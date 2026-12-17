---
name: "security-audit"
description: "Audit a Dart library or app for security flaws: agree an attacker model, review each surface an attacker reaches against a checklist of the flaws that recur in crypto, codec and parsing code, challenge every finding before it counts, and report one table the owner picks fixes from. Use for a security review, an audit, \"is this safe?\", new API that handles keys, nonces, secrets or untrusted input, or before a release that touches them."
---

# Security audit

An audit is done when every surface an attacker reaches has been reviewed
against the checklist, every finding has survived an attempt to refute
it, and the owner has one table to pick fixes from. First read the
repository's notes (last section): its attacker model, what is in scope,
and the risks the owner has already accepted.

## Hard rules

- **An audit reports; it changes no code.** Security behavior and API
  shape are the owner's call: give the options and what each costs users.
  Fixes start only after the owner picks them.
- **Evidence, or it is not a finding.** Each finding names the file and
  line, the input or sequence that triggers it, and what the attacker
  gains under the agreed model. A worry with no path to it goes under
  questions, not findings.
- **Challenge every finding before it counts.** A second reviewer, or a
  fresh pass of your own that starts from the code rather than from the
  claim, tries to refute it: is the code really like that, can the
  attacker reach it, would the fix work? Mark each verified, refuted or
  unverified.
- **No real secrets** in findings, tests or logs: no real keys,
  passphrases, tokens or user data. Use made-up values.
- **Accepted risks stay accepted.** Don't report again what the notes
  accept, unless new evidence changes it; then say what changed.
- **Disclosure is the owner's call.** A serious flaw in a released version
  goes to the owner before any public commit, issue or CHANGELOG text
  describes it.

## Steps

1. **Agree the attacker model.** Who attacks, and with what: input over
   the network; a copy of stored data, or a stolen locked device; brief
   hands-on access to an unlocked app; another app or user on the device;
   a reader of the process memory after the fact (a crash dump, a swap or
   hibernation file, a memory-disclosure bug); root (usually out of
   scope). For a library, add a caller passing hostile input, an observer
   of ciphertexts, tags, timing and error text, and a careless caller who
   keeps every default. Write it down: each finding refers to it.
2. **List the surfaces:**
   - every public entry point that takes untrusted input: decoders,
     parsers, decrypt, verify, encoded hashes;
   - every place a secret lives: keys, nonces, one-time keys, subkeys,
     passphrases, derived keys;
   - every platform the code runs on: VM, JavaScript, WebAssembly;
   - the docs and defaults that callers copy;
   - the release pipeline.
3. **Review each surface on its own** against the checklist, reading the
   code, not its docs. Small surfaces can share a pass. Note each
   candidate finding with its evidence.
4. **Merge duplicates,** then challenge each finding (hard rules).
5. **Rate each one.** High: the attacker gets a secret or forges data
   under the model. Medium: a crash or denial of service on untrusted
   input, a repeated nonce, or a default that leads callers there. Low:
   hardening and docs. Say whether a released version has it.
6. **Propose fixes,** smallest first. Mark each one that changes output,
   errors or API as breaking, and name the test that fails today.
   - **A wipe** zeroes with `setRange` from a block of zeros (the
     `optimize` skill's byte idioms), and its cost is measured like any
     hot-path change: over a large working memory it is one more write
     pass, 5.5-10% for a one-pass Argon2 and within noise from two passes.
     Wiping inside every plain hash call costs short inputs, so offer the
     choice between that and wiping only where secrets go. A wipe zeroes
     only what the object owns: never a shared table, the caller's key or
     input, or a result already handed out.
   - **Whether a wipe pays** is measured, not argued. A native build
     hashes a known secret and scans its own memory for 32-byte samples
     of each buffer, right after the call and again after app-like
     allocation, with and without the wipes, beside a control buffer no
     build wipes. Store the samples XOR a mask, so the scanner holds no
     copy, and read memory through a call that fails on a freed page
     (`ReadProcessMemory` on Windows), not a pointer: the garbage
     collector frees pages during the scan. Without wipes, Argon2's
     blocks, a bcrypt key and scrypt blocks were readable right after the
     call, and one scrypt block outlived 600 MB of later allocation; with
     them, nothing was left after it. Small buffers that die young were
     overwritten by the next allocations either way. So wipes matter for
     large buffers, buffers old enough to be promoted, and the time right
     after the call, which lasts as long as the app stays idle.
   - **A fix no public test can see,** such as a private buffer zeroed,
     names its proof instead: an instrumented scratch copy that records
     each buffer, checks after the call, native and JIT, that every byte
     is zero, and fails when one wipe is removed. Pick input that makes
     every buffer non-zero: an empty password can leave a key buffer all
     zeros, so a missing wipe passes.
7. **Report** (below), and stop. Each fix the owner picks goes through the
   `bug-fix` skill, with the `testing` skill's evidence table for crypto
   code, then `preflight` and `commit-and-changelog`.

## Checklist

### Secrets

- **Secrets in errors and logs.** An exception whose value or message
  holds key, nonce, passphrase or input bytes (`ArgumentError.value(key,
  ...)`, a `FormatException` that echoes its input), or a `toString` of an
  object that holds a key. A parse error that quotes the part it could
  not read leaks too: a malformed segment can be the secret itself, such
  as a hash whose `=` padding makes it look like `name=value` parameters.
  Check every throw of the parser, not only the one reported. Name the
  field and its length, never its bytes.
- **Secrets left behind.** Derived keys, subkeys, one-time keys or
  keystream cached in long-lived objects or statics, or reachable through
  public fields. And what a finished call leaves in the heap for a memory
  reader:
  - a password hash's working memory: Argon2's blocks give the tag
    without the password, and scrypt's first block or an early PBKDF2
    block tests a guess for the price of one hash, which undoes the work
    factor;
  - copies the code makes: a padded or hashed key (an HMAC pad is the key
    XOR a constant), a saved key state, a list copied to clip its values
    to bytes, the UTF-8 bytes of a `String`;
  - the tag computed to check a message: after a failed check it is the
    right tag for the forged ciphertext, so whoever reads it can make the
    forgery pass;
  - a finished hash object: its buffer holds the end of the input, and a
    sponge's state (Keccak, SHA-3) runs backwards to any input shorter
    than one block;
  - a key kept by reference instead of copied: the caller cannot zero
    theirs without silently changing later results, nor the object
    without changing the caller's;
  - a result that keeps the configuration it was made with, key included.

  Each message derives what it needs and zeroes its scratch buffers when
  done, on failure too. A call checks its inputs and limits before it
  copies a key, so a call it refuses leaves no copy. The docs say what
  cannot be wiped: a `String`, copies the garbage collector made, and
  pages swapped out while the call ran.
- **Time that depends on a secret.** A tag, MAC, hash or key compared
  with `==` or a loop that exits early; a branch, early exit or table
  index that depends on secret data. Compare by OR-ing the differences of
  every byte, each masked with `& 0xFF`.
- **Weak randomness.** A key, nonce, salt or token from anything but a
  cryptographically secure generator; a fast generator described as
  secure; a token alphabet that skews.

### Nonces, counters and AEADs

- **Nonce reuse made easy.** An object that encrypts twice under one
  nonce; a reset that keeps the key; a random nonce too short for the
  message count (12 bytes: about 2^32 messages per key; 24 bytes: about
  2^80); a nonce helper that truncates or pads silently.
- **Counter overflow.** A block counter that wraps back to a used block,
  such as the one that made the one-time MAC key, instead of refusing;
  the spec's length limit not enforced.
- **Unverified plaintext.** Decryption that hands out plaintext before
  the tag is checked, a decrypt path where the tag is optional, or a tag
  shorter than the spec allows without a warning. Where a stream must
  release data early, the docs say it is unverified until the end.
- **Streams cut short.** Dart's default `Converter.bind` closes the sink
  when the source ends, even after the source sent an error, and by
  default a listener keeps its subscription through an error: the message
  gets its last block or tag and passes for whole. A cancel never reaches
  the sink, so its key and buffers are never zeroed. A converter that
  holds a key overrides `bind` so that an error or a cancel ends the
  message unfinished, zeroed and with no tag. A `fuse`d converter and a
  sink from `startChunkedConversion` end only at `close()`; the docs say
  so.
- **Key and nonce out of step.** A MAC key made once but used after the
  nonce changed; a tag that does not cover the AAD or the lengths.
- **Different from the references.** Output differs from the reference
  implementations for a documented form without the docs saying so.

### Platforms

- **64-bit values on JavaScript.** Integers lose precision above 2^53, and
  bitwise operators truncate to 32 bits. A nonce, counter or length word
  that loses its high bits repeats nonces or makes wrong tags. Check every
  `<<`, `>>` and `&` on a value that can pass 2^32, the caller's input
  included: a range check written with bitwise operators, such as
  `((a | b) & ~0xFF) != 0`, passes a value 2^32 away from a byte, and
  `>>>` on a length of 2^32 or more keeps only its low 32 bits. Sweep
  every decoder with values 2^32 above and below valid ones on
  JavaScript, and compare with the VM.

  An optimized build (`dart2js -O4`, the default of a Flutter web
  release) drops index checks: a read past a typed list gives
  `undefined`, and `x ^ undefined` is `x`. So a keystream loop whose
  length lost its high bits passes the rest of the message through as
  plaintext, with no error. Before any read, refuse a call or stream
  chunk whose length, or a length made from it (rounded up to a block,
  plus a tag), reaches 2^32. Refuse every other input of the caller's
  length the same way, not only the message: an AEAD that checked only
  its message took 2^32 + 17 bytes of associated data, MACed one block of
  it where 2^28 were due, through a view sized by `>>> 2`, and still
  opened after a change to a byte in the middle. A fake list whose
  `length` is 2^32 or more and whose reads throw tests each input without
  allocating 4 GiB.
- **Bounds checks removed on the VM.** A function marked
  `vm:unsafe:no-bounds-checks` corrupts memory on a bad index instead of
  throwing, in AOT code only. The pragma stays in effect where the
  function is inlined into a caller without it, and covers a `List<int>`
  parameter that the whole program passes only one list class. Check
  each against the proof in its comment for every caller and every list
  type, and run its tests AOT-compiled (`dart test -p vm -c exe`).
- **Byte stores on WebAssembly.** A store of a value outside 0..255
  through a `Uint8List` view of a wider buffer may not truncate. Mask with
  `& 0xFF`.
- **Values outside 0..255.** `List<int>` input holding negative numbers
  or code units (`Int8List`, `codeUnits`): every value is read as its low
  byte, or rejected, as the docs say, the same on every platform.

Each finding here gets a test on the VM, JavaScript and WebAssembly.

### Untrusted input

- **Crashes.** Every decoder and parser on empty, cut-short, oversized,
  all-escaped and all-byte-value input, and on every type its signature
  allows, such as a `Set` or a lazy `Iterable` where the code casts to
  `List`: a `RangeError` or type error instead of the documented
  exception.
- **Denial of service.** A quadratic loop or no length cap; a buffer
  allocated from a length before the length is checked; work factors
  (memory, iterations, cost) read from an encoded hash with no cap; a
  chunked sink that copies the input it holds back on every chunk, which
  is quadratic when the unit it waits for, such as a line, is long and the
  chunks are small.
- **Parameters outside their limits.** A width, base or length outside
  what the code handles is accepted, and gives wrong output or never
  returns (a base below 2) instead of throwing.
- **Ambiguous parsing.** Input that two decoders read differently,
  look-alike separators, or a non-canonical form accepted where a
  canonical one is compared. The notes say how strict each format is
  meant to be. Where the owner keeps a format lenient, its docs say so
  and say to compare the decoded bytes, not the text.
- **Text to bytes.** A `String` made into bytes with `codeUnits` or
  Latin-1 where UTF-8 was meant, so different strings hash or encrypt the
  same.

### Defaults and docs

- A default or preset weaker than current guidance (OWASP's for password
  hashing) without a warning.
- A README or dartdoc example that teaches a fixed salt, a reused nonce,
  a fast generator or an unauthenticated mode as enough.
- A claim the code does not keep: "constant time", "secure random",
  "authenticated", "throws for …", or a cost it understates.

### Release pipeline

- Publishing that needs no required reviewer, or runs from a branch
  rather than a version tag.
- Actions pinned by tag instead of a full commit SHA; a third-party action
  where the platform's own CLI would do.
- An input that lets a workflow publish without running the tests.
- A SECURITY.md without a working contact and the supported versions.

## Report

1. The attacker model, the surfaces reviewed, and any not reviewed, with
   why.
2. The findings, most severe first:

   | ID | Severity | Surface | Finding | Evidence (file:line, trigger) | Verdict | Released? | Fix | Breaking? |
   | -- | -------- | ------- | ------- | ----------------------------- | ------- | --------- | --- | --------- |

3. What holds: the surfaces checked and found sound, so the next audit
   can start from them.
4. Refuted findings, one line each, so nobody reports them again.
5. The decisions the owner must make.

## In this repository

Read `.claude/security-audit-notes.md` at the repository root when it
exists. It holds only what this file cannot know: the attacker model, what
is in and out of scope, the risks the owner accepted, and the repository's
own surfaces and traps. Where the two disagree, the repository's notes
win.
