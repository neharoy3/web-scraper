import unittest
from unittest.mock import patch, Mock

from article_extractor import extract_article

class TestArticleExtractor(unittest.TestCase):

    @patch("article_extractor.trafilatura.extract")
    @patch("article_extractor.requests.get")
    def test_successful_extraction(self, mock_get, mock_extract):
        mock_response = Mock()
        mock_response.headers = {"Content-Type": "text/html"}
        mock_response.text = "<html><body>Article</body></html>"
        mock_response.raise_for_status.return_value = None

        mock_get.return_value = mock_response
        mock_extract.return_value = "This is an article."

        result = extract_article("https://example.com/article")

        self.assertEqual(
            result,
            {
                "content": "This is an article.",
                "content_source": "full_article"
            }
        )

    @patch("article_extractor.requests.get")
    def test_failed_request(self, mock_get):
        mock_get.side_effect = Exception("Connection failed")

        result = extract_article("https://example.com/article")

        self.assertIsNone(result)

    @patch("article_extractor.requests.get")
    def test_empty_article(self, mock_get):
        mock_response = Mock()
        mock_response.headers = {"Content-Type": "text/html"}
        mock_response.text = "<html></html>"
        mock_response.raise_for_status.return_value = None

        mock_get.return_value = mock_response

        with patch("article_extractor.trafilatura.extract", return_value=None):
            result = extract_article("https://example.com/article")

        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()