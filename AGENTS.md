# AGENTS.md

This file only lists what is not already documented. Read the files below
first, and a similar existing module before writing code.

## Where to look

- `BUILDING.md`: building GMT.
- `doc/rst/source/devdocs/contributing.rst`: pull requests, code style, running
  and adding tests, baseline images (Git LFS), building the docs.
- `doc/rst/source/devdocs/api.rst`: the C API; `debug.rst`: debugging.
- `doc/rst/source/devdocs/custom_supplements.rst` and `src/custom_supp_templates/`:
  the skeleton of a module.
- `doc/rst/source/devdocs/long_options.rst` and `src/longopt/<module>_inc.h`:
  long-option names, to update with every new option or modifier.
- `doc/rst/source/std-opts.rst`: the common options, whose letters a module
  must not reuse for its own options.
- `doc/rst/source/begin.rst`: how modern-mode sessions are found
  (`GMT_SESSION_NAME`, parent process).
- `src/gmt_init.c` (common options, defaults), `src/gmt_api.c`,
  `src/gmt_support.c`, `src/gmt_plot.c`, `src/gmt_map.c`: shared code. Look
  here for an existing function before writing a new one.
- `test/gmtest.in`: the test harness. Tests are `test/<dir>/<name>.sh`, with the
  baseline `<name>.ps` next to them.
- `.github/workflows/`: what CI checks.

## What reviewers keep asking for

- Never commit or push to `master`; work on a branch. A human opens the pull
  request and checks its description.
- In the PR description, name the AI tool, model and version used (also in the
  commit message), and say clearly what the AI did and what the person did
  (e.g. "bug found and fix written by <model>; reproduced and tested by me").
  Maintainers trust smaller models less for non-trivial C changes.
- The person submitting the PR should run the fix themselves before opening it,
  not rely on the AI's report that it works.
- Large automatically generated changes are rejected: keep each PR to one
  small change.
- Before fixing a bug, reproduce it with plain `gmt` command lines (not Python,
  PyGMT or Julia) and show the result before and after the fix. Check whether
  it is a recent regression, by comparing with an older release, before
  changing long-standing code.
- Reuse what GMT already has (existing modifiers such as `+o<offset>`, existing
  functions) and extend an existing function rather than writing a parallel
  one. Do not add options for trivial needs or for problems nobody reported.
- Do not change a function shared by many modules, or the meaning of an option
  used by several modules, to fix one case. Do not add external dependencies.
- Do not make a failing test pass by editing old test or example scripts,
  loosening tolerances, adding `GMT_KNOWN_FAILURE`, or rewriting the test so it
  no longer exercises the feature. Do not regenerate a baseline image because
  the new one "looks right"; check it against an older release or an
  independent calculation first.
- Keep PR descriptions short: no "Test plan" sections or long generated text.
  Keep code comments few, describing the code, not the history of the bug.
- Do not merge `master` into your branch unless there are conflicts.
- In new C code: no `for (...) if (...)` on one line; `return x;`, not
  `return (x);`; `(double)i`, not `i * 1.0`.
- Keep old syntax working: when an option's syntax changes, keep accepting the
  old form behind `gmt_M_compat_check (GMT, <version>)`.

## Pitfalls

- A core module is registered only by adding its `.c` to `GMT_PROGS_SRCS` in
  `src/CMakeLists.txt`. After adding a test script, re-run `cmake`: scripts are
  found at configure time.
- `src/gmt_make_module_purpose.sh` builds the `|<module>_purpose|` substitutions
  from the `#define THIS_MODULE_PURPOSE` line, split on a TAB: put exactly one
  TAB before the string, or the purpose comes out empty.
- Without GraphicsMagick the test harness prints `[PASS] (without comparison)`,
  which is not a pass. Only PostScript is compared, so bugs that appear only in
  PDF output pass CI.
- CI runs the tests only when a PR touches `src/`, `test/`, `doc/examples/`,
  `doc/scripts/` or `.github/actions/`, and builds the docs for a PR only with
  the `preview-docs` label. The local docs build prints nothing: warnings go to
  `<build>/doc/rst/html.log`, which already has thousands of them; look only at
  those that mention your files.
- Each tool call usually starts a new shell, so it does not see a modern-mode
  session opened in another call (see `begin.rst`): run `gmt begin` ... `gmt end`
  in one call. If a `gmt begin` never reaches `gmt end`, later plot commands
  from that shell exit 0 but `> file.ps` gets an empty file, because the drawing
  goes into the session's figure.
