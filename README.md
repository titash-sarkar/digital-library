# My Digital Library

A personal reading and learning library built with Python 3.9+ and the standard library on macOS or Linux.

## Build and preview

From the repository root, run

```sh
python3 scripts/build.py
python3 scripts/serve.py
```

Open [the library](http://127.0.0.1:8765/) for local feed refresh or [the static preview](http://127.0.0.1:8765/blog/) for GitHub Pages behavior. Both serve the same files over HTTP. Rebuild after editing content or source files.

## Repository layout

| Directory | Purpose |
| --- | --- |
| [content/](content/) | Edit the Markdown collections, [people](content/people.json) and [shared channels](content/channels.json). |
| [cache/](cache/) | Stored feed results and external thumbnail URLs for offline builds. Local reports and discovery reviews are ignored. |
| [src/](src/) | Edit the HTML, CSS and JavaScript here. The build embeds the CSS and JavaScript into the page. |
| [scripts/](scripts/) | Build, preview, refresh feeds and discover new links. |
| [tests/](tests/) | Offline tests for feeds, maintenance and publication. |
| `dist/` | Generated site. GitHub Actions builds and publishes this directory on pushes to main. |

## Maintenance

Run `python3 scripts/maintenance.py` to preview due work. A daily external trigger can run `python3 scripts/maintenance.py --scheduled`. See the [maintenance guide](scripts/README.md) for feed recovery, thumbnail URLs and discovery.

## Tests

Run `python3 -B -m unittest discover -s tests`.

## Migration for external readers

Readers such as the Daily Digest should use `content/` for files formerly under `knowledge/information-diet/` and `knowledge/learning/`. The two renamed files are [youtube.md](content/youtube.md) (formerly `educational-channels.md`) and [saved.md](content/saved.md) (formerly `read-it-later.md`). Scheduled jobs that called `maintenance/library.py` should use `scripts/maintenance.py` with the same arguments.
