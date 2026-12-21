import unittest
from analyzer import analyze_stories


class TestAnalyzer(unittest.TestCase):

    def setUp(self):
        self.stories = [
            {
                "title": "AI News",
                "score": 100,
                "comments": 50,
                "categories": ["AI"]
            },
            {
                "title": "Python News",
                "score": 200,
                "comments": 100,
                "categories": ["Python", "AI"]
            },
            {
                "title": "Linux News",
                "score": 150,
                "comments": 75,
                "categories": ["Linux"]
            }
        ]

    def test_category_counts(self):
        result = analyze_stories(self.stories)

        self.assertEqual(result["AI"], 2)
        self.assertEqual(result["Python"], 1)
        self.assertEqual(result["Linux"], 1)

    def test_empty_stories(self):
        result = analyze_stories([])

        self.assertEqual(sum(result.values()), 0)


if __name__ == "__main__":
    unittest.main()
