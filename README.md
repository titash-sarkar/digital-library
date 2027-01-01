# digital-library

Personal reading, learning and discovery library. The repository owns the data, the web interface and feed maintenance. It runs independently with Python 3.9+ on macOS or Linux and uses the standard library.

## Sources

Edit [information-diet](knowledge/information-diet/) for People, podcasts, channels, blogs, finance sources and saved items. Edit [learning](knowledge/learning/) for books, courses, papers and study paths. The [People directory](knowledge/information-diet/people.json) includes official profiles, feeds and curated appearances. The Daily Digest reads the committed sources from this repository's main branch. Treat the paths under knowledge/ as the reader interface.

## Build and preview

Run `python3 apps/blog/build.py` to rebuild [the standalone page](state/blog/index.html) and generate a three-file site under `state/blog/blog/`. Run `python3 apps/blog/serve.py` and open [the local Library](http://127.0.0.1:8765/) or [the static preview](http://127.0.0.1:8765/blog/). No deployment is required.

## Maintenance

Run `python3 maintenance/library.py` to preview due work. An external daily trigger can run `python3 maintenance/library.py --scheduled` from a trusted checkout. See [maintenance and deployment](apps/blog/README.md) for feed recovery, portrait credits and private discovery results.

## Tests

Run `python3 -B -m unittest discover -s apps/blog/tests` and `python3 -B -m unittest discover -s maintenance/tests`.
