# dog snap

Snap packaging for [l1a/dog](https://github.com/l1a/dog), a maintained fork of
[ogham/dog](https://github.com/ogham/dog). The snap and installed command are both
named `dog`. This repository maintains the packaging; DNS client development
and releases happen upstream.

The snap uses `core24`, strict confinement, and the `network` interface. It builds
from a tagged source archive using the upstream Cargo lockfile, with the targeted
exception described below. TLS uses Rustls; OpenSSL is not required.

## Build and test locally

With Snapcraft and LXD installed and configured:

```bash
snapcraft --use-lxd
```

Install the exact `.snap` filename printed by the build (for example,
`sudo snap install --dangerous ./dog_0.9.8_amd64.snap`). This replaces an existing
local installation of `dog`. `--dangerous` permits a locally built, unsigned snap;
it does not disable strict confinement.

Run the installed snap's smoke tests:

```bash
python3 tools/smoke-test.py
```

The script uses `/snap/bin/dog`, reads the expected version from the recipe, and
writes `smoke-results.json`. It checks version/help/completions, invalid options,
the system resolver, default A and AAAA answers, UDP, TCP, DNS-over-TLS,
DNS-over-HTTPS, TXT and HTTPS records, reverse lookup, short output, and NXDOMAIN
exit status. Each command has a 25-second limit; failures return a nonzero status.

Live checks query `example.com`, `cloudflare.com`, and the reserved `.invalid`
domain, using the system resolver and Cloudflare at `1.1.1.1`. They require
outbound UDP/TCP 53, TCP 853, and TCP 443. Network restrictions or resolver outages
can fail these checks independently of a packaging bug; inspect the saved output.
These smoke tests do not establish IPv6 transport or other-architecture support.

For the five checks that do not query DNS:

```bash
python3 tools/smoke-test.py --offline
```

To test an extracted executable instead, pass `--binary /path/to/dog`; this does
not test snap confinement. `--expected-version` overrides the recipe version.

## Migration from ogham/dog 0.1.0

This fork retains the command name but has behaviour changes that can affect scripts:

| Behaviour | Previously | Now |
| --- | --- | --- |
| Default query | A | A and AAAA; specify `A` to retain the old query |
| JSON answers | Structured record objects | DNS records represented as strings in `responses[].answers[]` |
| Version shortcut | `-v` | `-V`; `-v` now enables verbose output |
| Timing option | `--time` | Not supported |
| Short output | First result | Each answer's data, one per line |

Examples:

```bash
dog example.com A
dog example.com MX @1.1.1.1
dog example.com A @1.1.1.1 -S
dog example.com A @1.1.1.1 -H
dog 1.1.1.1
dog --json example.com A | jq -r '.responses[].answers[]'
```

## Automation

The build workflow runs on pull requests, pushes to `main`, and manual dispatch.
It tests version-update handling, builds and reviews the amd64 snap, installs it
with strict confinement, and runs the smoke tests. The snap and available JSON
test results are uploaded as workflow artifacts even when runtime checks fail.

The daily version workflow reads the latest stable release from `l1a/dog` using
the authenticated GitHub API. It accepts only `vX.Y.Z` tags, rejects missing or
malformed values, and never downgrades the recipe. Updating `version` also changes
the source archive URL. It opens or updates `auto-update-dog` and explicitly
dispatches the build workflow on that branch, without requiring a personal token.
Enable “Allow GitHub Actions to create and approve pull requests” in the
repository's Actions settings for the updater to create PRs.

The workflows do not merge PRs or publish to the Snap Store. Review migration
changes and test results before promoting a build to stable. Store visibility and
listing text are managed separately; this README does not claim the new release
is already available from the store.

The updater can be exercised locally without changing the recipe:

```bash
python3 tools/update-version.py v0.9.8
python3 -m unittest discover -s tests -v
```

Add `--apply` to apply a newer version. Its regression tests cover missing and
malformed tags, prereleases, downgrades, numeric version ordering, and recipe
validation.

## Temporary dependency patch

Upstream v0.9.8 locks `pin-project-lite` to 0.2.18, which was yanked because of
soundness bugs fixed in 0.2.19. See the
[dependency changelog](https://github.com/taiki-e/pin-project-lite/blob/main/CHANGELOG.md#0219---2026-12-02).

For v0.9.8 only, `snap/patches/pin-project-lite-0.2.19.patch` updates that package's
version and registry checksum. Other lockfile entries remain unchanged, and
Snapcraft builds with `--locked`. Revisit and remove this exception when adopting
an upstream release with a corrected lockfile. This is not a claim that dog
exercises the affected macro patterns.

## Reporting issues and licensing

Report packaging and confinement problems to
[popey/dog-snap](https://github.com/popey/dog-snap/issues), and DNS client bugs to
[l1a/dog](https://github.com/l1a/dog/issues).

The packaging in this repository uses the [MIT licence](LICENSE). The packaged
l1a/dog application declares GPL-3.0-or-later; its licence is included at
`/snap/dog/current/usr/share/doc/dog/LICENSE`. The man page is included at
`/snap/dog/current/usr/share/man/man1/dog.1`.
