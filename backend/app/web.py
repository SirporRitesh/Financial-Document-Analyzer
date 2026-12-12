"""Request body cap and a last-resort error handler, below the framework."""
import logging

from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

logger = logging.getLogger("app")
TOO_LARGE = "Request body too large."


class Guard:
    def __init__(self, app, max_body_size):
        self.app = app
        self.max_body_size = max_body_size  # a callable, so it can change at runtime

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        limit = self.max_body_size()
        length = dict(scope["headers"]).get(b"content-length", b"")
        if length.isdigit() and int(length) > limit:
            return await JSONResponse({"detail": TOO_LARGE}, 413)(scope, receive, send)

        received = 0
        started = False

        async def capped_receive():  # chunked requests declare no length
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > limit:
                raise HTTPException(413, TOO_LARGE)
            return message

        async def tracked_send(message):
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, capped_receive, tracked_send)
        except Exception as error:
            # The type only: messages and tracebacks can hold URLs, passwords or data.
            logger.error("request failed error=%s", type(error).__name__)
            if not started:
                response = JSONResponse({"detail": "Something went wrong."}, 500)
                await response(scope, receive, send)
