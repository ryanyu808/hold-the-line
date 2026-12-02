# Source-only publication boundary

The original local repository is a private evidence workspace. Its initial history contains derived per-game validation and lineup evidence. No raw NBA CSV or official PDF is tracked, and a credential-signature scan found no tokens/private keys. Nevertheless, the original history is unsuitable for direct publication while sharing rules remain unresolved. Ignore rules do not remove old Git objects.

A separate clean checkout at local `.work/github-release/` is used for the [public project repository](https://github.com/ryanyu808/hold-the-line). The public repository includes the app and analysis source, tests, documentation, dependencies, Docker configuration, theme and reviewed presentation materials. Raw and derived files under `data/`, competition PDFs, local reports, caches, private archives and original Git objects stay private.

The [public dashboard](https://hold-the-line-usc.streamlit.app/) displays aggregate findings and observed lineup comparisons. Its three runtime files live in a separate private repository. Organizer inputs, full prompts, local test logs and credentials stay private.

The public checkout needs the organizer-supplied files to run locally. Follow the [teammate setup guide](TEAM_SETUP.md) to rebuild them. For code updates, review the changes in the evidence workspace and copy only the reviewed files to the release checkout before committing and pushing.
