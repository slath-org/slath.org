<!-- SPDX-FileCopyrightText: 2026 Erich Seifert <dev@erichseifert.de> -->
<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# slath.org

Source of <https://slath.org>, the website of [Slath](https://github.com/slath-org/slath),
a self-hosted code forge for Git and Jujutsu.

It's plain static HTML and CSS with no build step and no third-party resources.
Two small scripts: `assets/theme.js`, the light/dark theme switcher, and
`assets/site.js`, which remembers the choice under Try Slath and adds copy
buttons to commands. The page works without either. The design
follows Slath's Weave design system: its tokens (light, dark, and high
contrast), spacing by relationship, Source Sans 3 and JetBrains Mono
(bundled as WOFF2), and Lucide icons in a local sprite. The landing page is
a bento grid of tiles, one per audience or task.

## Preview locally

```sh
python3 -m http.server 8000
```

Then open <http://localhost:8000>.

## Layout

| Path | Contents |
|---|---|
| `index.html` | Landing page |
| `404.html` | Not-found page (uses absolute asset paths) |
| `assets/site.css` | Design tokens (light and dark) and components |
| `assets/theme.js` | Theme switcher (system, light, dark), stored in `localStorage` |
| `assets/site.js` | Remembered choices and copy buttons |
| `assets/icons.svg` | Lucide icon sprite |
| `assets/fonts/` | Self-hosted fonts (Latin subset, variable weight) |
| `assets/screenshots/` | Screenshots of Slath in light and dark, with the release they show in `VERSION` (written by `screenshots/run.sh`, not by hand) |
| `docs/` | Documentation of each Slath release (written by the workflow below, not by hand) |
| `.github/workflows/docs.yml` | Publishes the documentation of new Slath releases |
| `screenshots/` | Takes the screenshots of a Slath release (see below) |
| `.github/workflows/screenshots.yml` | Takes the screenshots of new Slath releases and opens a pull request |
| `CNAME`, `.nojekyll` | GitHub Pages configuration |

## Documentation

The documentation is written and built in the Slath repository (`docs/`,
with its theme in `docs/theme/`, Apache-2.0), and every installation serves
its own copy at `/-/docs/`. Each Slath release attaches it as
`slath-docs-<version>.tar.gz`. Within the hour (or when started by hand
under **Actions → Release documentation**), `.github/workflows/docs.yml`
downloads the archive of each release not published here yet, checks its
checksum and its build provenance (the Slath release workflow at that tag),
and adds it as `docs/<version>/`, with `docs/latest/` (the newest release
that isn't a pre-release), `docs/versions.json`, and `docs/versions.html`,
using that release's `scripts/publish_docs.py`. It commits with the
workflow's own token and requests a Pages build; no key or secret is
needed. The pages carry their theme with them under `_theme/`.

The landing page links to `docs/latest/`, so its links work once a
release's documentation is published.

## Screenshots

The landing page shows parts of three Slath pages, each in light and dark:
a merge request with a stack of changes, one change with its facts and
brief, and a folder of a monorepo. `screenshots/run.sh <version>` takes
them from that release, with nothing built here:

1. It downloads the release's Compose bundle and checks it like the
   documentation: its checksum in `SHA256SUMS` and its build provenance
   from the Slath release workflow at that tag.
2. It starts the bundle's agent sandbox (ports 3480 and 2480), adds the
   people of `screenshots/seed.toml`, and pushes a made-up monorepo
   (`seed-repo.sh`), a stack of three changes made with jj
   (`seed-stack.sh`), and a merge request with reviews, a second version,
   briefs, and checks (`seed-mr.py`).
3. `capture.mjs` signs in as one of the sample people and cuts each shot
   at the edges of the page's own elements, at twice the pixel density.
   The shots become WebP in `assets/screenshots/`, and their sizes go
   into `index.html`.
4. It removes the sandbox and its data.

It needs Docker (or Podman, with `COMPOSE="podman compose"`), the GitHub
CLI, Git, jj, Python 3, Node.js, OpenSSL, and cwebp:

```sh
cd screenshots && npm ci && npx playwright install --only-shell chromium && cd ..
screenshots/run.sh 0.4.1
```

Every day, `.github/workflows/screenshots.yml` does the same for the
newest release when `assets/screenshots/VERSION` shows an older one, and
pushes the result to the branch `screenshots/v<version>` with a pull
request. Look at every shot in both themes before merging it: a page
that changed may need new cuts in `capture.mjs` or other sample data.
When the repository doesn't let workflows open pull requests, the run
links to the branch's comparison instead. Start it by hand under
**Actions → Screenshots** to take the screenshots of any release.

## License

Site content and code: [CC-BY-SA-4.0](LICENSES/CC-BY-SA-4.0.txt). Fonts and icons
keep their own licenses, see [LICENSES/](LICENSES/README.md).
