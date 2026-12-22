import os
import unittest

#prevent classifier import from failing if the API key isn't available in the test environment
os.environ.setdefault("GROQ_API_KEY", "test-key")
os.environ["AI_PROVIDER"] = "groq"

from classifier import validate_result, generate_cache_key

class TestClassifier(unittest.TestCase):

    def setUp(self):
        self.valid_result = {
            "categories": ["AI"],
            "explanation": "The article discusses artificial intelligence.",
            "confidence": 0.95
        }

    def test_valid_response(self):
        result = validate_result(self.valid_result)

        self.assertEqual(result["categories"], ["AI"])

    def test_invalid_category(self):
        result = self.valid_result.copy()
        result["categories"] = ["InvalidCategory"]

        with self.assertRaises(ValueError):
            validate_result(result)

    def test_missing_fields(self):
        result = {
            "categories": ["AI"]
        }

        with self.assertRaises(ValueError):
            validate_result(result)

    def test_invalid_confidence(self):
        result = self.valid_result.copy()
        result["confidence"] = 1.5

        with self.assertRaises(ValueError):
            validate_result(result)

    def test_duplicate_categories(self):
        result = self.valid_result.copy()
        result["categories"] = ["AI", "AI"]

        with self.assertRaises(ValueError):
            validate_result(result)

    def test_cache_key_consistency(self):
        key1 = generate_cache_key("Title", "example.com", "Content")
        key2 = generate_cache_key("Title", "example.com", "Content")

        self.assertEqual(key1, key2)

if __name__ == "__main__":
    unittest.main()
