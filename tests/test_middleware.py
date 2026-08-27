import asyncio

from app.core.middleware import RequestSizeLimitMiddleware


def invoke(middleware, messages):
    sent = []

    async def receive():
        return messages.pop(0) if messages else {"type": "http.disconnect"}

    async def send(message):
        sent.append(message)

    asyncio.run(middleware({"type": "http", "method": "POST", "path": "/", "headers": []}, receive, send))
    return sent


def test_request_size_guard_replays_safe_chunked_body():
    observed = []

    async def app(scope, receive, send):
        observed.append((await receive())["body"])
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    sent = invoke(RequestSizeLimitMiddleware(app, 4), [
        {"type": "http.request", "body": b"ab", "more_body": True},
        {"type": "http.request", "body": b"cd", "more_body": False},
    ])
    assert observed == [b"abcd"]
    assert sent[0]["status"] == 200


def test_request_size_guard_rejects_oversized_chunked_body():
    async def app(scope, receive, send):
        raise AssertionError("oversized request must not reach app")

    sent = invoke(RequestSizeLimitMiddleware(app, 4), [
        {"type": "http.request", "body": b"abcde", "more_body": False},
    ])
    assert sent[0]["status"] == 413

