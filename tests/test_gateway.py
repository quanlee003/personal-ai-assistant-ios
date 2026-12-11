import io
import json
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

from iphone_assistant.gateway import chat_completion, GatewayError, NoRedirect


class GatewayTests(unittest.TestCase):
    def test_posts_schema_once_without_sdk(self):
        body = {'choices': [{'finish_reason': 'stop', 'message': {'content': '{}'}}]}
        with patch('iphone_assistant.gateway.build_opener') as build:
            build.return_value.open.return_value.__enter__.return_value.read.return_value = json.dumps(body).encode()
            result = chat_completion(api_key='test-only', timeout=30, model='model', messages=[], response_format={'type': 'json_schema'})
        request = build.return_value.open.call_args.args[0]
        self.assertEqual(request.full_url, 'https://ai-gateway.vercel.sh/v1/chat/completions')
        self.assertEqual(json.loads(request.data)['response_format']['type'], 'json_schema')
        self.assertEqual(result.choices[0].message.content, '{}')
        self.assertIsNone(result.choices[0].message.refusal)
        build.return_value.open.assert_called_once()

    def test_connection_and_http_errors_never_retry_or_expose_body(self):
        for error in (URLError('private detail'), HTTPError('url', 401, 'private detail', {}, io.BytesIO(b'secret'))):
            with patch('iphone_assistant.gateway.build_opener') as build:
                build.return_value.open.side_effect = error
                with self.assertRaises(GatewayError) as caught:
                    chat_completion(api_key='test-only', timeout=30)
                build.return_value.open.assert_called_once()
                self.assertNotIn('private detail', str(caught.exception))
                self.assertNotIn('secret', str(caught.exception))

    def test_invalid_and_oversized_responses_rejected(self):
        for raw in (b'not json', b'{}', b'{"choices": "wrong"}', b'x' * 2_000_001):
            with patch('iphone_assistant.gateway.build_opener') as build:
                build.return_value.open.return_value.__enter__.return_value.read.return_value = raw
                with self.assertRaises(GatewayError):
                    chat_completion(api_key='test-only', timeout=30)

    def test_redirect_is_not_followed(self):
        self.assertIsNone(NoRedirect().redirect_request(None, None, 302, '', {}, 'https://other.example'))
