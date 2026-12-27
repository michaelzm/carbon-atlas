// Asks the chat-guard before every tool call of opencode; a refusal stops the call. No guard, no tool calls.
import { existsSync } from "node:fs"
import { spawnSync } from "node:child_process"
import { homedir } from "node:os"
export const ChatGuard = async ({ directory }) => ({
  "tool.execute.before": async (input, output) => {
    const guard = ["/usr/local/lib/chat-guard/guard.py", homedir() + "/chat-guard/guard.py"].find((p) => existsSync(p))
    if (!guard) throw new Error("The guard for private chats is missing; nothing is let through.")
    const r = spawnSync("/usr/bin/python3", ["-I", guard], { input: JSON.stringify({ tool_name: input.tool, tool_input: output.args ?? {}, cwd: directory }), encoding: "utf8", timeout: 20000 })
    if (r.status !== 0 || r.error) throw new Error("The guard for private chats failed; nothing is let through.")
    if (r.stdout.trim()) throw new Error(JSON.parse(r.stdout).hookSpecificOutput.permissionDecisionReason)
  },
})
