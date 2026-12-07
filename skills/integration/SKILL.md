---
name: "integration"
description: "Maintain a Dart package's test_integration/ consumer app, which runs every public feature the way an application does, and check that it names every public API element. Use when adding or changing any public API (a class, member, function, option or variant), when the integration gate fails, or for \"integration test\"."
---

# Integration test: the package as a real app uses it

`test_integration/` is a separate Dart package that depends on this one by
path, like a user's project. It answers one question: **does every public
feature resolve, compile and work in a real Dart application?** First read
the repository's notes (last section): they give the layout, where each
kind of API goes and the traps, and win where they disagree with this file.

It is not a correctness suite. Known-answer vectors, edge cases and fuzzing
belong in `test/`. Here a check passes when:

- a call runs without throwing and its result has the right shape (a
  length, a `verify` that returns true, a decode of its encode that returns
  the input); or
- two public paths that must agree do: a convenience function and the
  object it wraps, chunked and one-shot, a stream and bytes, sync and async.

## What it contains

The layout is the repository's own; the notes give it. Whatever the files
are called, the app has:

- **One entry point** (`main.dart`) that runs every section and fails
  loudly: it exits with an error if any check failed, and says so in its
  last line.
- **One section per README area,** with shared helpers that exercise every
  entry point of one kind of object.
- **End-to-end flows** an application would actually write, where the
  package's purpose has them.
- **User-defined types** on the package's open base classes, if it has any.

## Adding to it

When the public API grows, in the same change:

1. **Call the new symbol** from the section of its README area, through the
   helper for its kind when there is one. Register it wherever a list of
   all instances drives other sections.
2. **Exercise every option** (flag, variant, size, key, preset, encoding)
   at least once, and each constructor, factory and field.
3. **A new extension point:** subclass it where the app keeps
   user-defined types.
4. **A new way to use it:** if applications use it in a way the sections
   don't show, add or extend an end-to-end flow. Keep it realistic:
   what would an app or a backend actually do with it?
5. **No published vectors.** Assert shape and agreement only; print the
   rest with `run`.
6. **Keep it cheap:** the whole run takes seconds. Use the smallest presets
   of expensive operations; only read the fields of the heavy ones.

## Verify

```sh
cd test_integration && dart pub get && dart run main.dart   # must exit 0 and report success
cd .. && dart run tool/check_integration_api.dart           # if the repository has it
dart analyze --fatal-infos                                  # covers test_integration/ too
```

`tool/check_integration_api.dart` builds the dartdoc index and lists every
public element `test_integration/` never names. Fix a gap by calling the
symbol, not by adding it to the tool's `_allowed` set. That set is only for
members a consumer never writes, each with a comment saying why. Where
sibling repositories carry the same tool, keep the copies identical apart
from `_allowed`.

CI runs `main.dart` on the stable SDK and on the package's lowest supported
SDK. After using a newer language feature or SDK API in the app, check it
on that SDK too: download the SDK zip from
`storage.googleapis.com/dart-archive` into a scratch directory.

## Traps

- `List == List` is identity in Dart: compare `.join(',')` or use an
  element-wise equality helper.
- A `Uint8List` stream is not a `Stream<List<int>>`: build the stream as
  `Stream<List<int>>.fromIterable(...)` before `.transform(...)`.
- Anything that starts a timer or keeps a port open (a periodic stream, an
  isolate) must be cancelled or closed, or the app never exits. End
  periodic streams with `.first` and a timeout.
- Files go in `Directory.systemTemp.createTempSync`, deleted in `finally`.

## In this repository

Read `.claude/integration-notes.md` at the repository root when it exists:
the layout, the helpers, where each kind of API goes, what kind of checks it
makes, extra commands and the repository's traps. Where it and this file disagree, the repository's notes
win.
