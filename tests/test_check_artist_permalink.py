import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from check_artist_permalink import verify, BASE
class ArtistPermalink(unittest.TestCase):
    def test_correct_without_image(self):
        verify("example",'<head><link rel="canonical" href="'+BASE+'artistes/example/"><meta property="og:title" content="Example · PPD"></head>',[{"id":"example","name":"Example"}])
    def test_wrong_page(self):
        with self.assertRaises(ValueError):
            verify("example",'<head><link rel="canonical" href="'+BASE+'artistes/other/"><meta property="og:title" content="Example"></head>',[{"id":"example","name":"Example"}])
    def test_duplicate_canonical(self):
        with self.assertRaises(ValueError):
            verify("example",'<head><link rel="canonical" href="'+BASE+'artistes/example/"><link rel="canonical" href="'+BASE+'artistes/other/"><meta property="og:title" content="Example"></head>',[{"id":"example","name":"Example"}])
if __name__=="__main__": unittest.main()
