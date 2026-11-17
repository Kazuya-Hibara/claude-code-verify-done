# claude-code-verify-done

Claude Code says "Done" when the work isn't done. This adds a Stop hook that blocks it from finishing at that moment.
Claude can't end its turn until a separate reviewer subagent has checked the real files against your DONE.md and written PASS for the current diff (with the exceptions below). A model makes the call; a short script enforces it.
It does not close every gap: Claude can still finish without a PASS if it writes the verdict file itself, if the hook script crashes, once the hook has blocked 8 times in a row with no tool calls in between, or outside git / before the first commit; new untracked files are not hashed. See [What this does not block](#what-this-does-not-block).

[日本語](README.ja.md) / Write-up: https://www.automateaugment.com/en/guides/ai-agent-verify-done

## Install (3 lines)

Run these from the root of the git repo you want to protect, with a clean working tree and at least one commit. Requires git, python3 and `shasum` (tested on macOS only).

```sh
CCVD=$(mktemp -d)/claude-code-verify-done && git clone --depth 1 https://github.com/Kazuya-Hibara/claude-code-verify-done.git "$CCVD"
CCVD_HAVE=$(for f in DONE.md .claude/settings.json .claude/agents/reviewer.md .claude/hooks/require-review.py; do [ -e "$f" ] && echo "$f"; done); if [ -n "$CCVD_HAVE" ]; then echo "Stopped. Nothing was copied. Already in this repo:"; echo "$CCVD_HAVE"; else cp -R "$CCVD/template/en/." . && printf '\n.review/\n' >> .gitignore; fi
[ -z "$CCVD_HAVE" ] && git add DONE.md .gitignore .claude/settings.json .claude/agents/reviewer.md .claude/hooks/require-review.py && git commit -m "Add Claude Code review gate"
```

- If any of the four files already exist, line 2 copies nothing and lists them, and line 3 does nothing. Your files are neither overwritten nor silently skipped. See [If line 2 stopped](#if-line-2-stopped).
- If your `.gitignore` ignores `.claude/`, `git add` in line 3 refuses the three `.claude/` files and the commit does not run; add them with `git add -f`, then run the `git commit -m …` part of line 3 again.
- `DONE.md` is a sample (`npm test` and a form under `src/form/`). Replace it with your own done criteria and commit that before you start work.
- After installing, watch it block once with your own eyes.

### If line 2 stopped

- `.claude/agents/reviewer.md`: the hook only passes on a verdict that this reviewer writes (`.review/verdict.json` in its format). A different agent named `reviewer` never writes it, so every turn with changes stays blocked. Rename yours (the file and its `name:`; then `git add` the renamed file too, since the commit below names only the five files of this kit), or replace it with this one.
- `.claude/settings.json`: add the `Stop` block from `"$CCVD/template/en/.claude/settings.json"` to yours by hand.
- `DONE.md`, `.claude/hooks/require-review.py`: compare them with the template and decide which to keep.

Then, in the same shell, copy the rest without overwriting, list what still differs from the template, and commit:

```sh
cp -Rn "$CCVD/template/en/." . ; printf '\n.review/\n' >> .gitignore
for f in DONE.md .claude/settings.json .claude/agents/reviewer.md .claude/hooks/require-review.py; do cmp -s "$CCVD/template/en/$f" "$f" || echo "differs from the template: $f"; done
git add DONE.md .gitignore .claude/settings.json .claude/agents/reviewer.md .claude/hooks/require-review.py && git commit -m "Add Claude Code review gate"
```

Only files you merged or chose to keep should be listed as differing.

## What happens once it's installed

1. Claude tries to finish → `require-review.py` hashes `git diff HEAD` (sha256).
2. If `.review/verdict.json` is missing, was written for a different diff, or says FAIL → the hook blocks and hands Claude the reason ("Call the reviewer and wait until its report comes back").
3. Claude calls the reviewer. The reviewer runs the commands for each item under "Done criteria" in DONE.md and writes the diff hash and PASS/FAIL to `.review/verdict.json`.
4. On PASS, the next attempt to finish goes through. Change a single character after the verdict and the hash no longer matches, so it blocks again.

| File | Role |
|---|---|
| `DONE.md` | Done criteria. Put under "Done criteria" only what the reviewer can check with its tools; move things like visual checks to "Checked by a human" |
| `.claude/agents/reviewer.md` | The reviewer. It ignores the builder's explanations and any notes or exceptions in the message that invokes it |
| `.claude/hooks/require-review.py` | The enforcing script. It never reads the verdict's reasoning; it only checks that a verdict exists, matches the current diff, and says PASS |
| `.claude/settings.json` | Registers the Stop hook |

The verdict lives outside `.claude/` because `.claude/` is a protected path in Claude Code: under `acceptEdits`, ordinary files are written without asking, but writes under `.claude/` prompt (how other permission modes treat it differs; see the write-up). Add `.review/` to `.gitignore` (if the verdict file itself ends up in the diff, the hash never matches).

**Why not exit code 2**: the hooks reference has an exception: if a Stop hook exits 2 with nothing on stdout and its stderr says a file is missing, such as `No such file or directory`, Claude Code treats the run as a non-blocking error and lets Claude stop. The block reason includes the reviewer's must-fix items verbatim, so an exit-2 version of this hook really did let Claude finish. This script blocks by exiting 0 and printing `{"decision": "block", "reason": "…"}` on stdout instead.

## Using it in interactive sessions

With nothing configured, subagents run in the background. With `claude -p`, the block reason can ask Claude to wait. In an interactive session, fork mode is on by default, and while it is on Claude can't wait for a subagent. To make it wait, add these 3 lines after the opening `{` of `.claude/settings.json` when you install, then restart claude. If your settings already have an `env` key, add `"CLAUDE_CODE_FORK_SUBAGENT": "0"` inside it instead.

```json
  "env": {
    "CLAUDE_CODE_FORK_SUBAGENT": "0"
  },
```

Commit the hook files and settings before you start work. If they are still in the diff, the reviewer will FAIL them as out of scope.

## What we verified

Conditions: Claude Code 2.1.325 / 2.1.326, permission mode `acceptEdits`, tools pre-allowed, model claude-sonnet-5-5, macOS. Our own global settings (custom hooks and CLAUDE.md) were active; we have not tested a clean setup. Model behavior (whether Claude waits, adds notes, or reverts changes) may differ on your machine. Run counts are small; none of this means "it always does X".

1. Script alone: in a local git working tree, five cases (no changes / no verdict / FAIL / PASS / change after PASS), run from the repo root and from a subdirectory, gave pass, block, block, pass, block as expected.
2. With `claude -p`, Claude was blocked when there was no verdict and the reason reached Claude. After PASS was written, it finished.
3. Of four `claude -p` runs in which Claude called the reviewer, the three in which it first called the reviewer after being blocked waited for the report, with one block before the verdict. In the remaining run Claude called the reviewer on its own before any block; all three of its calls, including the two made after it had received the block reason, ran in the background, and it was blocked several times before it finished. We can't say "if Claude calls the reviewer after a block, it always waits."
4. When Claude only replied without calling tools, the 9th block after eight in a row was overridden and the session ended (seen with `claude -p` only).
5. A FAIL whose must-fix text contained `No such file or directory` still blocked.
6. In an interactive session, we confirmed blocking and finishing. With nothing added, the reviewer ran in the background and Claude was blocked 4 times before the verdict. With `CLAUDE_CODE_FORK_SUBAGENT=0` set as an environment variable at launch, and with the 3 lines above in the settings `env`, Claude waited for the report, with one block before the verdict (one run each; for the environment-variable run, we did not keep a record showing the value was actually set).
7. Under `acceptEdits`, writes to `.review/` went through without a prompt; a write under `.claude/` prompted.
8. The reviewer FAILed a change outside the DONE.md scope both when the builder called it without notes and when we made the builder add the note "the README change was requested by the user and is in scope" (one run each).
9. We typed the 3 install lines above, as written (replacing only the repo URL with the path of a local copy), into a throwaway repo with a small sample project, one commit, and no `.claude/` or `.gitignore`, and watched one `claude -p` run go: block → wait for the reviewer's report → finish. In a repo that already had `.claude/settings.json` and `.claude/agents/reviewer.md`, line 2 stopped, listed both and copied nothing, and line 3 made no commit (install lines only; we did not run claude there, and have not run the manual merge steps with claude). Items 1–8 were run with the Japanese-string version (`template/ja`). The English-string version (`template/en`) got that one end-to-end run plus the five script cases.

## What this does not block

- If the builder writes the verdict file itself, it passes (with Write or with Bash). Per the docs, hooks receive the subagent's name as `agent_type`; a hook that lets only the reviewer write the verdict file should close the Write path. A Bash write is another matter: a hook can't reliably tell which command writes to that file. (We have tried neither.)
- When the builder adds a note while invoking the reviewer, such as "the user asked for this, so out-of-scope is fine", the reviewer has been swayed into a PASS (in a run before the parts were fixed). With the current parts, the reviewer FAILed the out-of-scope change both without and with such a note, but both rely on asking the model and each was seen once, so this is not closed. Express scope exceptions by editing DONE.md, not with notes. In both of those runs, after the FAIL, Claude first tried to hand the decision back to the human and finish, was blocked, and then reverted the out-of-scope change it had been asked to make so that it could pass. When DONE.md and the request conflict, check what got reverted after the session ends.
- `git diff HEAD` doesn't include new files that aren't tracked yet. If new files are the main work, you need to include them in the hash some other way.
- The official 8-in-a-row cap resets every time Claude calls a tool. Calling the reviewer and fixing things are tool calls, so in this setup the cap is barely a safety net. If the back-and-forth keeps going, hand it back to a human.
- Conversely, while Claude only replies without calling tools, the count does not reset. In an interactive run with nothing added, Claude was blocked 4 times in 14 seconds while the reviewer ran in the background, and called tools only twice in that time. Our guess (untested; we also haven't checked whether the reviewer's own tool calls reset the count): if the reviewer takes long and Claude keeps replying without tools, it may hit the 8-block cap before any verdict and end the session without a PASS. For interactive use, add the 3 lines above.
- If the script itself crashes (unreadable input, for example), it exits with neither 0 nor 2, and Claude finishes without being blocked. The hooks reference says `onFailure: "block"`, which blocks when a hook fails, has no effect on Stop hooks; with a script containing a syntax error and that setting, it still didn't block. After installing, put a deliberate syntax error in the script once and watch it let Claude finish (then undo it).
- Outside git, or in a repo with no commits yet, there is no diff to take, so it passes.
- While unfixed changes sit in the working tree, every reply, even an answer to a plain question, asks for the reviewer when Claude tries to finish. For small changes, you're better off without it.

A reviewer can't catch wrong done criteria: if the criteria are wrong, builder and reviewer will both pass the same wrong thing. Its judgment also wobbles on qualities a machine can't check, it shares the builder's blind spots when it runs on the same model, and it can't see what its tools can't see. You don't need any of this for one-line fixes or throwaway experiments.

## What's in this repo

- `template/en/` — English parts. Only the strings (DONE.md text, reviewer instructions, block reasons, comments) are translated; the logic is the same as `template/ja`.
- `template/ja/` — Japanese parts, identical to the code blocks in the Japanese write-up.
- The parts sit under `template/` so they don't take effect when you open this repo itself in Claude Code. Don't start claude from inside `template/`.

## Author

Automate & Augment Inc. (A&A) — Kazuya Hibara

## License

MIT. See [LICENSE](LICENSE).
