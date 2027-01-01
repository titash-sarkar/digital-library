"""Offline checks for Library feed maintenance."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import feeds


class FeedTests(unittest.TestCase):
    url = 'https://www.youtube.com/feeds/videos.xml?channel_id=UCtest'
    channels = {'Example': url}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache = Path(folder.name) / 'cache' / 'people-updates.json'
        for target, value in [('FEED_CACHE', self.cache), ('urlopen', Mock()), ('time', Mock(wraps=feeds.time))]:
            change = patch.object(feeds, target, value)
            change.start()
            self.addCleanup(change.stop)
        feeds.time.sleep = Mock()

    def test_failure_keeps_last_success_and_recovers(self):
        row = ['2020-01-01T00:00:00+05:30', 'Talk', 'https://example.org/talk']
        with patch.object(feeds, 'fetch_feed', return_value=[row]):
            self.assertEqual(feeds.refresh_cache({}, self.channels, failed_only=True), (1, 0))
        previous = json.loads(self.cache.read_text())[self.url]
        feeds.urlopen.side_effect = HTTPError(self.url, 503, 'Unavailable', {}, None)
        self.assertEqual(feeds.refresh_cache({}, self.channels), (1, 1))
        self.assertEqual(feeds.urlopen.call_count, 3)
        self.assertIn('playlist_id=UUtest', feeds.urlopen.call_args_list[1].args[0].full_url)
        record = json.loads(self.cache.read_text())[self.url]
        self.assertEqual(record['items'], [row])
        self.assertEqual(record['checked'], previous['checked'])
        self.assertEqual(record['http_status'], 503)
        self.assertEqual(record['consecutive_failures'], 1)
        self.assertIn('last_attempt', record)
        with patch.object(feeds, 'fetch_feed', return_value=[row]):
            self.assertEqual(feeds.refresh_cache({}, self.channels, failed_only=True), (1, 0))
            self.assertEqual(feeds.refresh_cache({}, self.channels, failed_only=True), (0, 0))
        self.assertNotIn('failed', json.loads(self.cache.read_text())[self.url])

    def test_no_retry_on_long_retry_after(self):
        feeds.urlopen.side_effect = HTTPError(self.url, 429, 'Slow down', {'Retry-After': '60'}, None)
        self.assertEqual(feeds.refresh_cache({}, self.channels), (1, 1))
        self.assertEqual(feeds.urlopen.call_count, 1)

    def test_concurrent_refresh(self):
        def update_other_feed(url, pace):
            self.cache.parent.mkdir()
            self.cache.write_text(json.dumps({'other': {'checked': 'today'}}))
            return [['2020-01-01', 'Talk', 'https://example.org/talk']]
        with patch.object(feeds, 'fetch_feed', update_other_feed):
            feeds.refresh_cache({}, self.channels)
        self.assertIn('other', json.loads(self.cache.read_text()))


if __name__ == '__main__':
    unittest.main()
