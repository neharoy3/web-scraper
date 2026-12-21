import unittest
from unittest.mock import patch, Mock

from article_extractor import extract_article

class TestArticleExtractor(unittest.TestCase):

    @patch("article_extractor.trafilatura.extract")
    @patch("article_extractor.requests.get")
    def test_successful_extraction(self, mock_get, mock_extract):

        response = Mock()
        response.text = "<html>Article content</html>"

        mock_get.return_value = response
        mock_extract.return_value = "This is an article."

        result = extract_article("https://example.com")

        self.assertEqual(result, "This is an article.")
        mock_get.assert_called_once()

    @patch("article_extractor.requests.get")
    def test_failed_request(self, mock_get):

        mock_get.side_effect = Exception("Connection failed")

        # Your extractor catches requests.RequestException,
        # so test that specific exception instead.
        import requests
        mock_get.side_effect = requests.RequestException(
            "Connection failed"
        )

        result = extract_article("https://example.com")

        self.assertIsNone(result)

    @patch("article_extractor.trafilatura.extract")
    @patch("article_extractor.requests.get")
    def test_empty_article(self, mock_get, mock_extract):

        response = Mock()
        response.text = "<html></html>"

        mock_get.return_value = response
        mock_extract.return_value = None

        result = extract_article("https://example.com")

        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
