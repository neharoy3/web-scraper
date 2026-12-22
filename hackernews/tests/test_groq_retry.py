import os
import unittest
from unittest.mock import Mock, patch

import httpx

# Ensure tests use Groq even if the developer's .env selects Gemini.
os.environ["AI_PROVIDER"] = "groq"
os.environ.setdefault("GROQ_API_KEY", "test-key")

from groq import RateLimitError
from classifier import (
    call_groq,
    GroqRateLimitExceeded,
    TokenQuotaExceeded
)


class TestGroqRetry(unittest.TestCase):

    def make_rate_limit_error(self, message="Rate limit reached"):
        request = httpx.Request(
            "POST",
            "https://api.groq.com/openai/v1/chat/completions"
        )

        response = httpx.Response(
            429,
            request=request
        )

        return RateLimitError(
            message,
            response=response,
            body={"error": message}
        )

    @patch("classifier.time.sleep")
    @patch("classifier.client.chat.completions.create")
    def test_retries_then_succeeds(self, mock_create, mock_sleep):

        error = self.make_rate_limit_error()

        successful_response = Mock()

        mock_create.side_effect = [
            error,
            successful_response
        ]

        result = call_groq([{"role": "user", "content": "Test"}])

        self.assertEqual(result, successful_response)
        self.assertEqual(mock_create.call_count, 2)
        mock_sleep.assert_called_once()

    @patch("classifier.time.sleep")
    @patch("classifier.client.chat.completions.create")
    def test_stops_after_max_attempts(self, mock_create, mock_sleep):

        error = self.make_rate_limit_error()

        mock_create.side_effect = [error] * 4

        with self.assertRaises(GroqRateLimitExceeded):
            call_groq([{"role": "user", "content": "Test"}])

        self.assertEqual(mock_create.call_count, 4)
        self.assertEqual(mock_sleep.call_count, 3)

    @patch("classifier.time.sleep")
    @patch("classifier.client.chat.completions.create")
    def test_daily_quota_exceeded(self, mock_create, mock_sleep):

        error = self.make_rate_limit_error(
            "TPD limit reached: tokens per day exceeded"
        )

        mock_create.side_effect = error

        with self.assertRaises(TokenQuotaExceeded):
            call_groq([{"role": "user", "content": "Test"}])

        self.assertEqual(mock_create.call_count, 1)
        mock_sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
