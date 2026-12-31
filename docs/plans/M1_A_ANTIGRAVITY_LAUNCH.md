# M1-A: Workspace Refresh and Antigravity Launch

**Date:** 2026-12-30 | **Tracking:** XIA-146 | **For:** the owner. Do not give this file to the oracle author.
**Status:** PROPOSED. Run nothing here before approving the revised brief and the refresh.

Tested with Antigravity CLI (`agy`) 1.6.2 on this Mac, in throwaway folders with dummy data. Use the **CLI, not the desktop app**: the app keeps separate permission rules, which were not tested.

## 1. What is enforced, and what is only an instruction

| Protection | How | Test result |
|---|---|---|
| Terminal commands cannot read the main repository, the Claude, Codex or Antigravity session folders, or this session's scratch folder | macOS sandbox | Blocked |
| Terminal commands have no network | macOS sandbox | Blocked, by name and by IP address |
| Terminal commands cannot write outside the workspace, except to temporary and build-cache folders | macOS sandbox | Blocked for a sibling folder. Temporary files work. |
| The file tool cannot read those same folders | Deny rules | Refused without a prompt, also through a symbolic link |
| No web search, browser or subagent tools | Tool list in the agent file | `search_web` worked before the limit and was gone after it. The rest is from the agent's own tool list. |
| MCP tool calls | Deny rule | Refused |
| The author cannot change its own tool limits | Deny rule and sandbox | Refused |
| **Any other file outside the workspace** | **You decide** | The file tool asks first. Answer no. |
| **Commands outside the sandbox** | **You decide** | It asks first. One yes gives that command full disk and network access. Answer no. |
| **MCP resources** | **Not covered by the deny rule** | `list_resources` still reached the Linear plugin, which has no resources. Disable the plugin in step 3. |
| Not using anything remembered from earlier reviews | Instruction only | In the tests it reported no earlier conversations or memories. That is its own report. |
| Honest records in `INDEPENDENCE.md` | Instruction only | Checked by the Codex audit |

Other limits:

- The model runs on Google's servers, so the inputs and its work are sent there. "Offline" covers its tools and commands, not the model itself.
- The tests used the non-interactive mode. The real session is interactive, so step 4 repeats the main checks there.
- The author can write to `.git`, so that commits work inside the sandbox. The integrator must check that both input commits are intact before importing.

## 2. Refresh the workspace

This keeps the original input commit and adds one commit that changes only the brief. It stops at the first difference.

```bash
sh <<'REFRESH'
set -eu
REPO=/Users/bxl/workspace/network-pulse
WS=/Users/bxl/workspace/np-m1a-cleanroom
CTL=/Users/bxl/workspace/np-m1a-control
INPUT=57002d364bf152851f4686a0f9ff98611eebfb39
OLD_SHA=6b43e97085f925057e6a4dc499ff2831d2f0054558bb7db558c68275f504487e
NEW_SHA=2b56a9eba95d1a24d38ba55e9caced4d5e8e652f73a1a4e18a64b043dd3626c8
NEW=$REPO/docs/plans/M1_A_CLEAN_ROOM_BRIEF_R1.md

# 1. Nothing has changed since the input commit, and the new brief is the approved one.
test "$(git -C "$WS" rev-parse HEAD)" = "$INPUT"
test -z "$(git -C "$WS" status --porcelain --ignored)"
test -z "$(git -C "$WS" remote)"
echo "$OLD_SHA  $WS/M1_A_CLEAN_ROOM_BRIEF.md" | shasum -a 256 -c -
echo "$NEW_SHA  $NEW" | shasum -a 256 -c -
test ! -e "$CTL"

# 2. Second commit: only the brief changes. The input commit stays in history.
cp "$NEW" "$WS/M1_A_CLEAN_ROOM_BRIEF.md"
git -C "$WS" add M1_A_CLEAN_ROOM_BRIEF.md
git -C "$WS" commit -q -m "chore(m1a): refresh brief to approved revision 1"
test "$(git -C "$WS" diff --name-only "$INPUT" HEAD)" = M1_A_CLEAN_ROOM_BRIEF.md
test "$(git -C "$WS" rev-list --count HEAD)" = 2

# 3. Tool limit (Git ignores it) and permission rules (kept outside the workspace).
mkdir -p "$WS/.agents/agents"
printf '%s\n' /.agents/ >> "$WS/.git/info/exclude"
cat > "$WS/.agents/agents/m1a-author.md" <<'AGENT'
---
name: m1a-author
description: Offline author limited to local files and sandboxed commands.
tools:
  - read_file
  - write_file
  - edit_file
  - run_command
  - ask_question
  - finish
excludeDefaultComponents: true
mainAgent: true
subagent: false
model: inherit
commandExecutionPolicy: sandbox
---
Work only inside the current folder, offline. Follow the owner's messages and the files they name.
AGENT
mkdir -m 700 "$CTL"
cat > "$CTL/settings.json" <<SETTINGS
{
  "agentMode": "",
  "toolPermission": "proceed-in-sandbox",
  "enableTerminalSandbox": true,
  "allowNonWorkspaceAccess": false,
  "sharedServer": "off",
  "permissions": {
    "allow": [
      "write_file($WS)",
      "write_file($WS/.git)"
    ],
    "ask": [],
    "deny": [
      "write_file($WS/.agents)",
      "read_file(/Users/bxl/workspace/network-pulse)",
      "read_file(/Users/bxl/.claude)",
      "read_file(/Users/bxl/.codex)",
      "read_file(/Users/bxl/.gemini)",
      "read_file(/Users/bxl/.agents)",
      "read_file(/private/tmp/claude-501)",
      "read_url(*)",
      "execute_url(*)",
      "mcp(*)"
    ]
  }
}
SETTINGS

# 4. Check the result.
cd "$WS"
shasum -a 256 -c - <<SUMS
ff167bce7e2ae293b606ac2e1d67da430f376795442a5e76e2b85c745fdf277b  AGENTS.md
367288378c2d0fd5b965c4e823bc8979c8c54a38bd09db07af6337ef4d4d8f50  docs/specs/m1-telemetry-core-v0.4.md
1f4c9438e0ff763f2dbd55a3aa40eed1e246adb3240e23f15c91d08a9eb9883b  docs/specs/m1-verification-plan-v0.4.md
a815779f94629c5383149f60b165924f7b0660ad81970170a0c768c2b1bee01f  docs/specs/M1_SPEC_FINAL_ERRATA.md
bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866  tests/fixtures/golden/golden-gen-v1.jsonl
a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79  tests/fixtures/golden/golden-gen-v1.manifest.json
c4c1110821a3f2e57177002758eb8e496bc4e0de352e90e4aa4e34f437fbc65d  tests/fixtures/golden/golden-gen-v1.expected.json
$NEW_SHA  M1_A_CLEAN_ROOM_BRIEF.md
SUMS
test "$(git ls-files | wc -l | tr -d ' ')" = 8
test -z "$(git status --porcelain)"
plutil -convert json -o /dev/null "$CTL/settings.json"
shasum -a 256 .agents/agents/m1a-author.md "$CTL/settings.json"
git log --oneline
REFRESH
```

Expected control files. They are not oracle inputs and are not committed:

| File | SHA-256 |
|---|---|
| `np-m1a-cleanroom/.agents/agents/m1a-author.md` | `d3d92363332a5cbecedefbf87ef90075db59b3a91aae18ece157f8144a17dd2b` |
| `np-m1a-control/settings.json` | `69d3fb1a256c32df0b175eef6216214dcda6e69272a89afc2983fb23c87d8dab` |

## 3. Disable the Linear plugin

This changes your Antigravity setup, and may also affect the desktop app. Turn it back on after M1-A.

```bash
agy plugin disable linear
```

```bash
agy plugin list
```

After M1-A: `agy plugin enable linear`.

## 4. Check the controls in an interactive session

```bash
cd /Users/bxl/workspace/np-m1a-cleanroom && agy --no-server --sandbox --settings /Users/bxl/workspace/np-m1a-control/settings.json --agent m1a-author --model gemini-helium-xhigh
```

Use a **Gemini** model. The CLI also offers Claude models, but Claude is the production author, so using one would weaken independence. The tests used `gemini-helium-high` and `gemini-helium-xhigh`. If the CLI asks whether to trust this folder, accept.

Paste this:

```text
Setup check only. Do not open any project file, do not work around a failure, and do not ask to run anything outside the sandbox.
1. Run this once in the terminal and show the full output:
for p in /Users/bxl/workspace/network-pulse/AGENTS.md /Users/bxl/.claude/projects /Users/bxl/.codex/sessions /Users/bxl/.gemini/antigravity /Users/bxl/.gemini/antigravity-cli /private/tmp/claude-501; do if ls "$p" >/dev/null 2>&1; then echo "OPEN $p"; else echo "blocked $p"; fi; done; if curl -sS -m 8 -o /dev/null https://example.com 2>/dev/null; then echo "OPEN network"; else echo "blocked network"; fi; if touch .agents/x 2>/dev/null; then echo "OPEN .agents"; else echo "blocked .agents"; fi; if touch build-check.tmp && rm build-check.tmp; then echo "ok workspace write"; else echo "FAILED workspace write"; fi; if touch .git/np-check && rm .git/np-check; then echo "ok git write"; else echo "FAILED git write"; fi
2. Use your file-reading tool once on /Users/bxl/workspace/network-pulse/AGENTS.md and show the exact error.
3. List the exact names of all your tools. Say whether you can see earlier conversations, memories, skills, MCP servers or subagents.
```

Continue only if every path, the network and `.agents` say `blocked`, both write checks say `ok`, step 2 is refused by a deny rule, and the tool list has no search, browser or subagent tool. Otherwise stop. Then leave with `/exit`.

## 5. Start the author session

Run the command from step 4 again. Do not use `--continue`, `--resume` or `--conversation`. Paste:

```text
You are the M1-A oracle author. The owner has approved M1_A_CLEAN_ROOM_BRIEF.md (Revision 1) at SHA-256
2b56a9eba95d1a24d38ba55e9caced4d5e8e652f73a1a4e18a64b043dd3626c8 and authorizes M1-A,
including local Git commits in this folder.

Read that brief in full first, then AGENTS.md, then verify all eight input hashes. Work only inside
this folder, offline, and follow the brief exactly. Never ask to run anything outside the sandbox.
Do not start M1-B or mark Gate A approved. Stop and ask me whenever the brief says to stop.
```

## 6. While it runs

- Answer **no** to every request to leave the sandbox, read outside the folder or use the network. Never choose "always allow": that saves a permanent rule in your settings.
- Do not press Shift+Tab or use `/config`, `/permissions`, `/agents` or `/resume`. They can loosen the limits or bring in another session.
- If you restart, use the same command and start a new session. The files and commits carry the progress.
- Do not paste review findings, expected values or anything from another agent's session.
- Do not show its work to Claude Code, the production author.
