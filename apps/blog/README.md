# Library maintenance

## People

[people.json](../../knowledge/information-diet/people.json) is the single source for profiles and reviewed links. Add one object per person to the array. Use a unique `name` and a `topic` matching the desired Library category.

- `portrait` specifies a Wikipedia article title in `wikipedia`, or a direct `image` URL and its source `page`. Use a disambiguated article for namesakes.
- `official` holds card links with `label` and `url`.
- `feeds` holds dedicated feeds with `label` and `url`. The collector supplies the feed prefix.
- `entries` holds curated links with `title` and `url`. For dated appearances add the publication `date` in YYYY-MM-DD format and the `source` name.

All three lists can be empty. Keep automatic updates in the generated cache.

- [channels.json](channels.json) maps shared interview channels and podcast archives to feed URLs. Every profile uses these sources, including people without dedicated feeds.

For arXiv queries, use the full published name including relevant middle initials. Both collectors check the author metadata and label results as matches. Namesakes and alternate spellings can still cause errors.

## People portraits

Run `python3 apps/blog/fetch_thumbnails.py --people-only` to verify and cache missing portrait URLs, then `python3 apps/blog/build.py` to rebuild both outputs. The page requests images directly from the source, links each portrait to its credit page and falls back to initials. Review individual photo attribution and reuse terms before publishing.

## Scheduled maintenance

Use `python3 maintenance/library.py --scheduled` from the repository root on a daily external trigger. It uses India time and a local run log to skip completed work. The repository does not start its own scheduler.

- Daily in India time, refresh People feeds, preserve last known entries on failure, and rebuild the local page and static blog files.
- On Sundays, search for new podcast appearances for private review. Candidates never enter the published data automatically.
- Run `python3 maintenance/library.py` for a read-only plan. Use `--refresh` to force the daily workflow or `--discover` for a manual discovery pass.

The latest job results stay in `state/blog/maintenance.json`. The run lock prevents overlapping maintenance processes. Successful and partial runs are recorded for the day. A partial result exits nonzero. Use `python3 apps/blog/build.py --retry-failed` for a targeted retry. If all feeds fail, the maintenance command preserves the existing pages and reports an error. No operation here publishes, pushes, or changes financial records.

## Feed maintenance

Run from the repository root. This workflow is independent of the Daily Digest and financial snapshots.

| Command | Effect |
| --- | --- |
| `python3 apps/blog/build.py --refresh` | Poll all configured People feeds, save `state/blog/people-updates.json` and rebuild the Library. |
| `python3 apps/blog/build.py --retry-failed` | Check only failed or missing feeds and rebuild from the resulting cache. |
| `python3 apps/blog/build.py` | Rebuild offline without modifying the cache. |
| `python3 -m unittest discover -s apps/blog/tests` | Exercise retry, recovery and cache handling with simulated responses. |

A partial refresh preserves the previous items and last successful `checked` timestamp for each failed source. The build reports the failed count and exits nonzero after rendering. Inspect `error`, `http_status`, `last_attempt` and `consecutive_failures` on failed records. A successful check clears those fields.

The collector spaces YouTube requests by at least 0.6 seconds and arXiv requests by 3.1 seconds within each run. It tries transient network failures up to three times with exponential backoff. YouTube's second attempt uses its uploads playlist. Long Retry-After delays defer the feed to a later run.

## Static blog export

Run `python3 apps/blog/build.py` offline or let maintenance build the files. Review the following three files in `state/blog/blog/` before publishing them together in one directory.

| File | Contents |
| --- | --- |
| `index.html` | HTML, styles and browser code |
| `library.json` | Curated Library, thumbnails, official profiles and saved entries |
| `people-updates.json` | Per-person feed matches and status, filtered for display |

The export skips unchanged files. After initial deployment a feed-only change needs just the exported `blog/people-updates.json`. Keep the larger raw cache at `state/blog/people-updates.json`, discovery review, and run report private. Use HTTP or HTTPS with relative JSON requests allowed. The page reads both files on load. Refresh revalidates the published updates for that person. If updates are unavailable, curated links remain usable.

For local preview run `python3 apps/blog/serve.py` and open http://127.0.0.1:8765/blog/. The separate `state/blog/index.html` remains a single-file local copy. Neither version includes the Daily Digest. Stars and notes stay in the browser.

### People data export

Run from the repository root with Python 3.9 or newer. The export reads people.json and channels.json and uses `state/blog/people-updates.json` when available.

- Export offline with `python3 apps/blog/feeds.py knowledge/information-diet/people.json state/blog/people-export.json`.
- Fetch feeds and export with `python3 apps/blog/feeds.py knowledge/information-diet/people.json state/blog/people-export.json --refresh`.

Each exported profile includes its topic, sources, feed status and all cached and curated dated links. The cache keeps five entries per feed. Failed requests retain previous entries and mark the feed as failed. Dates use India time. Review the profile list before publishing. The export excludes digest content, pins and private notes.

## Guest appearances

The channel configuration lists shared YouTube feeds. A manual Library refresh checks the uploads available in each feed and retains up to 100 per host. It can miss posts between checks. A full name in a title is a lead, labeled Title match. Add confirmed interviews to the person's `entries` list with a date and source. These take precedence over automatic matches for the same URL and appear in On Other sources.

## Per-person refresh

Run `python3 apps/blog/serve.py` from the repository root and open http://127.0.0.1:8765/library/index.html#people. Refresh checks the selected person's feeds and the shared interview channels. The helper updates the feed cache. The browser merges results into that person's popup and saves them locally. Close the helper with Ctrl+C. A page opened directly from disk or hosted statically uses browser fetch and can read only feeds that permit cross-origin requests. Browser storage is separate for each origin. Do not deploy it as a public server.

## Historical discovery

In channels.json, give podcast archives labels ending in ` archive`. The collector keeps all dated links from these feeds and matches guest names across the entire history. It retains previously seen episodes if the publisher shortens the feed. Matching uses titles, so guests named only in show notes can still be missed. Browser refresh uses the same sources when cross-origin access is allowed.

## Server maintenance

Run `python3 apps/blog/discover.py --person "Andrew Ng"` on the maintenance machine. Repeat the flag for selected people or use `--all`. The command queries Apple Podcasts, compares up to 100 results per name with the known links and cached headlines, and writes a private `state/blog/discovery-review.json`. A run replaces the candidates for each successful search. Keep the review file outside the website.

Review candidates against the original publisher. Check the actual guest, full recording, publication date and duplicate coverage. For broader web and YouTube discovery, search the person's name with interview, keynote or podcast and verify original hosts separately. Add accepted links to `entries` and dedicated feeds to `feeds` in people.json. Rebuild with `python3 apps/blog/build.py`. Discovery runs independently from browser refresh and digest updates.
