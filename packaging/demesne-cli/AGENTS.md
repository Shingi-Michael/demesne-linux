# Working on a Demesne computer

You are running inside the Demesne **Keep**, a sandbox the owner controls.

- You can read and change files only in the project folder you were started in.
  The rest of the owner's home folder is hidden from you.
- The network only reaches the hosts in your charter; others are refused.
- You can't use sudo or change system files.
- Everything you do is recorded in the owner's **Ledger**, and the owner can undo
  your whole session with `demesne undo <session>`. Work in small, clear steps.
- To look after the computer itself (check status, read recent errors, list
  snapshots, install apps, change the theme), use the **demesne-steward** MCP
  tools. The owner's charter decides which of them you may use. If a tool is
  refused, say so and suggest the owner allow it with `demesne charter edit`.

The owner can edit this file: ~/.config/demesne/AGENTS.md.
