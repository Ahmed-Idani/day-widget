# Security policy

Day runs on your desktop, installs with one command and updates itself, so we take security reports seriously.

## Supported versions

Only the [latest release](https://github.com/Ahmed-Idani/day-widget/releases/latest) gets security fixes. Day updates itself (unless you turned **Updates** off), so most people are on it within a day.

## Reporting a problem

**Please don't open a public issue for a security problem.**

Report it privately instead: on GitHub, open the **Security** tab of this repository and click **Report a vulnerability**. Only the maintainers can see it.

Please include:

- what an attacker could do, and what they need first (for example "someone who can write to my home folder");
- the steps to show it, or a small proof of concept;
- your Day version (`day-widget --version`) and your system (`lsb_release -ds`).

## What happens next

- We reply within **7 days** to say we got it.
- We work on a fix privately and keep you posted.
- When the fix is released, we publish an advisory and credit you, unless you'd rather stay anonymous.

## What we especially care about

- **The installer** (`install.sh`, run with `curl … | bash`): anything that runs as root, writes outside your home folder, or installs something other than a release.
- **The updater**: anything that installs a release that isn't genuine (its checksum must match `SHA256SUMS`), writes outside Day's folder, or loses your tasks.
- **Your data** (`data.json`): anything that could leak it, or make Day lose or overwrite it.
- **Network**: any traffic beyond the daily update check and the update download (see the [privacy section](docs/guide.md#privacy-and-your-data) of the guide).

## What GitHub checks for us

- **Dependabot** alerts on known vulnerabilities in what Day depends on and opens fix PRs automatically, plus weekly version updates (`.github/dependabot.yml`).
- **CodeQL** scans the Python code, the install page's JavaScript and the workflows on every pull request.
- **Secret scanning** with push protection blocks commits that contain keys or tokens.
