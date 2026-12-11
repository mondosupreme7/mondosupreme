import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import backyard_chef_detect as bc  # noqa: E402

FEED = """<?xml version="1.0"?>
<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns="http://www.w3.org/2005/Atom">
 <entry><yt:videoId>AAAAAAAAAAA</yt:videoId><title>Old &amp;amp; known</title><published>2026-12-01T10:00:00+00:00</published></entry>
 <entry><yt:videoId>BBBBBBBBBBB</yt:videoId><title>New Jackfruit Sliders</title><published>2026-12-10T16:45:16+00:00</published></entry>
 <entry><yt:videoId>CCCCCCCCCCC</yt:videoId><title>Not a recipe</title><published>2026-12-08T09:00:00+00:00</published></entry>
</feed>"""

PAGE = '..."videoRenderer":{"videoId":"DDDDDDDDDDD","thumbnail":{},"title":{"runs":[{"text":"Page \\u0026 title"}]},"x":1}'


class Detect(unittest.TestCase):
    def test_feed_sorted_and_unescaped(self):
        rows = bc.parse_feed(FEED)
        self.assertEqual([r["id"] for r in rows], ["BBBBBBBBBBB", "CCCCCCCCCCC", "AAAAAAAAAAA"])
        self.assertEqual(rows[2]["title"], "Old & known")

    def test_pending_excludes_known_and_ignored(self):
        rows = bc.pending(bc.parse_feed(FEED), {"AAAAAAAAAAA"}, {"CCCCCCCCCCC"})
        self.assertEqual([r["id"] for r in rows], ["BBBBBBBBBBB"])
        self.assertEqual(rows[0]["url"], "https://www.youtube.com/watch?v=BBBBBBBBBBB")

    def test_state_shape(self):
        state = bc.build_state(bc.pending(bc.parse_feed(FEED), set(), set()))
        self.assertEqual(state["latestId"], "BBBBBBBBBBB")
        self.assertEqual(state["pendingCount"], 3)
        self.assertEqual(sorted(state), ["channelId", "channelUrl", "latestId", "pending", "pendingCount", "schemaVersion"])
        empty = bc.build_state([])
        self.assertIsNone(empty["latestId"])
        self.assertEqual(empty["pendingCount"], 0)
        json.loads(bc.render(empty))

    def test_page_fallback(self):
        rows = bc.parse_page(PAGE)
        self.assertEqual(rows[0]["id"], "DDDDDDDDDDD")
        self.assertEqual(rows[0]["title"], "Page & title")

    def test_index_ids(self):
        self.assertEqual(bc.indexed_ids({"items": [["id", "t", "c", "VID12345678", 3]]}), {"VID12345678"})

    def test_repo_index_has_video_ids(self):
        index = bc.load_json(bc.INDEX, None)
        self.assertGreater(len(bc.indexed_ids(index)), 1000)


if __name__ == "__main__":
    unittest.main()
