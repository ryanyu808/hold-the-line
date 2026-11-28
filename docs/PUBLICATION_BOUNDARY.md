# Source-only publication boundary

The original local repository is a private evidence workspace. Its initial history contains derived per-game validation and lineup evidence. No raw NBA CSV or official PDF is tracked, and a credential-signature scan found no tokens/private keys. Nevertheless, the original history is unsuitable for direct publication while sharing rules remain unresolved. Ignore rules do not remove old Git objects.

A separate clean repository at local `.work/github-release/` is used for `https://github.com/ryanyu808/hold-the-line`. Its explicit allowlist contains application/analytical source, tests, method/disclosure/deployment documentation, dependencies, Docker configuration and theme. It excludes every `data/`, `competition/`, `reports/`, `presentation/`, historical `analysis/`, cache, private archive and original Git object. The remote is private; no collaborators or public access are added automatically.

Aggregated findings in explanatory documentation and assertions are retained to make the code interpretable. No row-level files, full source prompts, official copies, machine test logs or credentials are sent. A manifest and remote tree audit record exact paths and commit. Publication of source does not authorize redistribution of derived observations or a public dashboard.

The checkout needs approved local data to run the dashboard. Follow README for reconstruction from the supplied CSV. For updates, review changes in the main evidence workspace, copy only the allowlist into the existing source clone, inspect its diff, commit there and push that clone's `main`. Do not connect the original evidence repository or force-push its history. Share the private URL with judges through the permitted access process.
