"""Verify every displayed cost against forward simulation and elapsed-time sets."""
import json
import unittest

from examples.fallback_map import ROOT, data
from test_pause_frontier import optimum


class FallbackMap(unittest.TestCase):
    def test_embedded_data(self):
        page = (ROOT/'fallback-map.html').read_text(encoding='utf-8')
        records = json.loads(page.split('id="data">')[1].split('</script>')[0])
        self.assertEqual(records,data(optimum))
        self.assertEqual(len(records),7)
        self.assertTrue(all(len(row[3])==276 for row in records))
