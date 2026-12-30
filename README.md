# Holmes documentation kit

Instructions for an AI assistant (Claude Code or OpenCode) that reads the code of your services and writes short troubleshooting files (skills) for [HolmesGPT](https://github.com/HolmesGPT/holmesgpt).

It can use the code in GitLab, the relationships in the traceit diagram, the fields of the Elasticsearch log index, Confluence pages, and answers from your team.

## Start
1. Download this repo as a ZIP (Code > Download ZIP) and unpack it. Copy the whole folder, because `.claude` and `.opencode` are hidden.
2. Connect your MCPs: see the start of [how-to-run.md](how-to-run.md).
3. Start `claude` or `opencode` in the folder and type `/initialize-holmes`.

- [commands.md](commands.md): all commands on one page
- [how-to-run.md](how-to-run.md): the full guide
- [document_all.py](document_all.py): documents all remaining services while you are away
- [copy_to_holmes.py](copy_to_holmes.py): copies the finished files to your Holmes repo, with the file names Holmes needs
- [consul_values.py](consul_values.py): reads the Consul values a service uses, and follows references between keys

**Keep your results private.** The files it creates describe your internal systems, so do not push them to a public repo.

The OpenCode files follow its documentation but have not been tested in OpenCode yet.
