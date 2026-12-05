# Bundled skill sources

These skill directories are versioned with this repository so clones use the
same instructions and supporting files without a user-home installation.

- `rag-development` and `rag-evaluation`: authored for this project.
- `impeccable`: Impeccable 4.10.0, copied from
  [pbakaus/impeccable](https://github.com/pbakaus/impeccable/tree/b49177d32788f2dc585c42831d845dacf1ebed2c/.agents/skills/impeccable)
  at revision `b49177d32788f2dc585c42831d845dacf1ebed2c` on 2026-11-22,
  as requested by the owner. The upstream root Apache-2.0 `LICENSE` is included.
  Its launchers pin engine 0.1.27 and verify downloaded engines against the
  bundled checksums. Engines/caches are machine-local development tools, not
  application dependencies. No account login or automatic hook was configured.
  Only trailing whitespace/end-of-file blank lines in `extract.md`, `harden.md`,
  and `optimize.md` were normalized for the repository diff check. The POSIX
  launcher is tracked as executable with LF line endings.
- `pdf`, `jupyter-notebook`, `gh-fix-ci`, and `security-best-practices`: snapshots
  of the previously installed [OpenAI curated skills](https://github.com/openai/skills/tree/main/skills/.curated),
  bundled on 2026-10-13. Each directory retains its upstream `LICENSE.txt`,
  helper scripts, assets, and reference files.
- `deslop`: copied from
  [cursor/plugins](https://github.com/cursor/plugins/tree/a19705b938adff9da71d626b13e8c7901370f8ef/cursor-team-kit/skills/deslop)
  (`cursor-team-kit/skills/deslop`) at revision
  `a19705b938adff9da71d626b13e8c7901370f8ef` on 2026-12-05, as requested by the
  owner. The plugin's MIT `LICENSE` is included. Instructions only; no scripts
  or hooks.
- `thermo-nuclear-code-quality-review`: copied unchanged from
  [cursor/plugins](https://github.com/cursor/plugins/tree/a19705b938adff9da71d626b13e8c7901370f8ef/cursor-team-kit/skills/thermo-nuclear-code-quality-review)
  (`cursor-team-kit/skills/thermo-nuclear-code-quality-review`, identical to the
  `thermos` plugin copy) at the same revision on 2026-12-05, as requested by the
  owner, with the plugin's MIT `LICENSE`. Instructions only; its
  `disable-model-invocation: true` keeps it user-invoked. The Cursor-specific
  companion agent definition was not bundled.
- `migrate-oxlint-config`: copied unchanged from
  [cloudflare/oxlint-config](https://github.com/cloudflare/oxlint-config/tree/4dd1bb82e63eac925f31917f22d09a8650b26bd5/skills/migrate-oxlint-config)
  at revision `4dd1bb82e63eac925f31917f22d09a8650b26bd5` on 2026-12-05, as
  requested by the owner, with the repository's Apache-2.0 `LICENSE`.
  Instructions only; no scripts or hooks.
- Local changes: `deslop` diffs against the branch's base (`dev` for feature
  branches) instead of `main`, because `main` trails `dev` here. `rag-development` uses the portable project runner;
  `jupyter-notebook` uses repository-relative helper paths and shell-neutral
  commands instead of a user-home installation. Trailing whitespace was removed
  from four security reference files. The RAG skill follows dev's real embedding
  provider and query-aware contracts.

The original installation did not record an upstream commit SHA. Do not claim
one. The committed repository snapshot is the reproducible version. For future
upgrades, select and record a specific upstream revision, preserve licenses,
review helper/instruction changes, and validate before committing the update.

Optional notebook kernels, PDF renderers, and GitHub CLI are not bundled Python
runtime dependencies. Install these only when the relevant workflow needs them.
