"""Single HTTPS Chat Completions request using Python's standard library."""
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, HTTPRedirectHandler, build_opener

from pydantic import BaseModel, ValidationError


class GatewayError(RuntimeError):
    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code


class Message(BaseModel):
    content: str | None = None
    refusal: str | None = None


class Choice(BaseModel):
    finish_reason: str | None
    message: Message


class Completion(BaseModel):
    choices: list[Choice]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def chat_completion(*, api_key, timeout, **payload):
    request = Request('https://ai-gateway.vercel.sh/v1/chat/completions',
                      data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
                      headers={'Authorization': 'Bearer ' + api_key,
                               'Content-Type': 'application/json', 'Accept': 'application/json'},
                      method='POST')
    try:
        # No redirects and no retries: never forward credentials or replay a request.
        with build_opener(NoRedirect()).open(request, timeout=timeout) as response:
            raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise GatewayError('Gateway response exceeded size limit')
        return Completion.model_validate_json(raw)
    except HTTPError as exc:
        exc.close()
        raise GatewayError('Gateway HTTP request failed', exc.code) from None
    except (URLError, OSError) as exc:
        raise GatewayError('Gateway connection failed') from None
    except ValidationError:
        raise GatewayError('Gateway returned an invalid response') from None
