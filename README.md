# Suckit snap

The core24 recipe retains the development source shipped in Store revision 49:
`103d4a7505437650702e12f94b066207c95b6801`. The old stable/beta/edge version label
was `0.2.0-30-g103d4a7`; this recipe uses the Cargo version `0.2.0` with the full
source commit pinned explicitly. It does not roll the source back to release 0.2.0.
The old Store-dependent source-selection hooks are removed. Before automatic
publication, the legacy label needs an exact-revision ordering mapping backed by
the retained Store manifest. No blanket mapping or stable promotion is authorized.

The recipe uses Ubuntu's Rust/Cargo toolchain, the unchanged upstream Cargo.lock
with `--locked`, and core24 OpenSSL. Build with `snapcraft` and install with
`sudo snap install --dangerous ./suckit_*.snap`.

CI builds, reviews and strictly installs the snap, then runs:

```sh
python3 scripts/installed-test.py -- snap run suckit
```

The test serves original local HTML/binary fixtures, checks recursive downloads,
visit exclusions, exact binary content, rewritten offline links and a dry run
without downloaded files. Temporary files live under the user's home for strict
home access. Logs, rewritten HTML, request list, hashes and result JSON are retained
with the snap. No external site is crawled. Authentication, arbitrary remote sites
and every TLS configuration are outside this fixture's coverage.
