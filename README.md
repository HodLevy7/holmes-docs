# Holmes documentation kit

Instructions for an AI assistant (Claude Code or OpenCode) that reads the code of your services and writes short troubleshooting files (skills) for [HolmesGPT](https://github.com/HolmesGPT/holmesgpt).

It can use the code in GitLab, a system diagram from an MCP (called `diagram-mcp` here), Confluence pages, and answers from your team.

## Start
1. Download this repo as a ZIP and unpack it.
2. Connect your MCPs: see the start of [how-to-run.md](how-to-run.md).
3. Start `claude` or `opencode` in the folder and type `/initialize-holmes`.

- [commands.md](commands.md): all commands on one page
- [how-to-run.md](how-to-run.md): the full guide

The names `diagram-mcp`, `component`, `KafkaProducer` and `KafkaConsumer` are examples. Replace them with your own.

**Keep your results private.** The files it creates describe your internal systems, so do not push them to a public repo.

The OpenCode files follow its documentation but have not been tested in OpenCode yet.
