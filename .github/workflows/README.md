Last updated: 2026-12-30

# Workflows

## Adding a scanner: read its pin, and check the language exists

Most of the security scanners here started life as GitHub's starter templates, and a template
brings two assumptions that do not survive contact with this repo. The first is a stale action
pin: Brakeman's copy pinned `ruby/setup-ruby` at v1.146.0 from 2023, which treats every runner
image newer than its own list as self-hosted, so the job died at "Setup Ruby" with an error about
ubuntu-26.04 being detected as self-hosted. The second is a language: a Ruby scanner on a Python
repository fails with "Could not locate Gemfile" no matter which runner image it gets.

So adding one means two checks before it is committed: read the action pins and update them to a
current release, and confirm the repository actually contains the language the scanner reads. If
the language is absent, delete the workflow instead of adding it. Fifteen scanners (Ruby, PHP, R,
Elixir, Clojure, Kotlin, Java, Puppet, .NET, C++, and two Kubernetes manifest scanners with no
manifests to read) were removed on 2026-12-12 for exactly that reason; a scanner that fails on
every push is worse than no scanner, because it trains everyone to ignore the tab.

What is left is what actually inspects this repository: Bandit and pip-audit for Python, Semgrep,
CodeQL (python), trivy, OSV-Scanner, and the Security workflow.
