"""Offline integration checks for scheduled maintenance and static site files."""
from datetime import datetime
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import maintenance as maintain
from paths import SCRIPTS, CONTENT, SRC


class PipelineTests(unittest.TestCase):
    def test_sunday_runs_once_and_weekdays_skip_discovery(self):
        with tempfile.TemporaryDirectory() as folder:
            temp = Path(folder)
            for name in ('index.html', 'library.json', 'people-updates.json'):
                (temp/name).touch()
            sun = datetime.fromisoformat('2027-01-03T07:30:00+05:30')
            with patch.multiple(maintain, REPORT=temp/'maintenance.json', FEED_CACHE=temp, DIST=temp), \
                 patch.object(maintain, 'refresh', return_value={'status':'ok'}) as refresh, \
                 patch.object(maintain, 'discovery', return_value={'status':'ok'}) as discover:
                self.assertEqual(maintain.run(sun, 'scheduled'), 0)
                self.assertEqual(maintain.run(sun.replace(hour=21), 'scheduled'), 0)
                refresh.assert_called_once()
                discover.assert_called_once()
                self.assertEqual(maintain.plan(sun.replace(day=4), maintain.read(maintain.REPORT)), ['refresh'])

    def test_partial_refresh_renders_and_reports_missing_feed(self):
        sources = [('Topic', 'Person', [], [('Feed · Posts', 'https://example.org/posts')])]
        with patch.object(maintain, 'people', return_value=sources), \
             patch.object(maintain, 'hosts', return_value={'Podcast': 'https://example.org/rss'}), \
             patch.object(maintain, 'refresh_cache', return_value=(2, 1)), \
             patch.object(maintain, 'read', return_value={'https://example.org/rss': {'items': [['cached']]}}), \
             patch.object(maintain.subprocess, 'run') as build:
            result = maintain.refresh()
            build.assert_called_once()
            self.assertEqual(result['status'], 'partial')
            self.assertEqual(result['failed'], ['https://example.org/posts'])

    def test_total_failure_preserves_page(self):
        with patch.object(maintain, 'refresh_cache', return_value=(68,68)), \
             patch.object(maintain, 'read', return_value={}), \
             patch.object(maintain.subprocess, 'run') as build:
            with self.assertRaisesRegex(RuntimeError, 'All feeds failed'):
                maintain.refresh()
            build.assert_not_called()

    def test_thumbnails_read_json_without_html(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            app = root/'scripts'
            shutil.copytree(SCRIPTS, app, ignore=shutil.ignore_patterns('__pycache__'))
            knowledge = root/'content'
            knowledge.mkdir(parents=True)
            (knowledge/'people.json').write_text('[]')
            (root/'dist').mkdir()
            catalog = {'data': {'Blogs': [['Topic', 'Blog', 'https://example.org/', False]]}}
            (root/'dist/library.json').write_text(json.dumps(catalog))
            cache = root/'cache/thumbnails.json'
            cache.parent.mkdir(parents=True)
            images = {'https://example.org/': 'https://example.org/image.jpg'}
            cache.write_text(json.dumps(images))
            subprocess.run([sys.executable, app/'fetch_thumbnails.py'], check=True, capture_output=True)
            self.assertEqual(json.loads(cache.read_text()), images)

    def test_feed_update_changes_only_public_updates(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            app = root/'scripts'
            shutil.copytree(SCRIPTS, app, ignore=shutil.ignore_patterns('__pycache__'))
            (root/'content').symlink_to(CONTENT)
            (root/'src').symlink_to(SRC)
            state = root/'cache'
            dist = root/'dist'
            def build():
                subprocess.run([sys.executable, app/'build.py'], check=True, stdout=subprocess.PIPE)
                return {p.name: p.read_bytes() for p in dist.iterdir()}
            initial = build()
            self.assertEqual(set(initial), {'index.html','library.json','people-updates.json'})
            profile = next(p for p in json.loads((CONTENT/'people.json').read_text()) if p['feeds'])
            url = profile['feeds'][0]['url']
            row = ['2026-10-01T17:00:00+05:30','Example update','https://example.org/test']
            (state/'people-updates.json').write_text(json.dumps({url:dict(items=[row],error='PRIVATE_ERROR')}))
            (state/'discovery-review.json').write_text('{"candidate":"PRIVATE_REVIEW"}')
            updated = build()
            self.assertEqual([key for key in initial if initial[key]!=updated[key]], ['people-updates.json'])
            public = json.loads(updated['people-updates.json'])
            self.assertIn(row + [profile['feeds'][0]['label']],public[profile['name']]['items'])
            self.assertNotIn(b'PRIVATE_',b''.join(updated.values()))
            self.assertFalse((state/'index.html').exists())
            self.assertFalse((state/'blog').exists())
            self.assertNotIn(url.encode(), updated['index.html'])
            self.assertFalse((root/'state/daily-brief').exists())


if __name__ == '__main__':
    unittest.main()
