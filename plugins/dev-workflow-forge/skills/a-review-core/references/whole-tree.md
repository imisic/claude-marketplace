# Whole-tree runs (`--full`)

One finder over a whole tree reads the parts it finds interesting. Measured on one project: 3 to 4 whole-tree finders gave 15 to 40 candidates; the same dimensions split into slices gave 230 and three High bugs in old code.

1. **Cut the tree into slices** along its own layers, each at most about 100 files or 11,000 lines, small enough to be read completely. Together they cover every tracked source file: scripts, migrations, templates, config and server rules included. A project that has a slice table uses it.
2. **One finder per dimension per slice**, with the slice's files in its `brief`, only the rules and references that apply there, and only its part of the preflight results. It reads outside the slice to trace a call, but doesn't report something whose cause sits wholly in another slice. Mark security and data slices `sensitive`.
3. **Add the diff finders**: one per dimension, as in a normal run, with the angles and the changed files since the last review, or since the base in `note`. Mark them `diff: true`, so they and their verifiers read the change and not the disk. They run in the same workflow; with no changed files, leave them out and run the slices.
4. **Say the size before starting**, in one line: files, lines, slices, about how many agents. Continue unless the user stops it.
5. Set `wholeTree: true`. Use `depth: "high"`, or `"max"` when the user asks for everything.

Afterwards compare `files_read` with the tracked files and name what nobody read.

**Another round.** When the user wants more, or the first round still found Critical or High problems, run again along what users do instead of along folders: one finder per flow (sign up, pay, publish, cancel, restore, export), from the entry point to the last write, with the findings so far in `known`. Stop when a round adds nothing that has to be fixed.
