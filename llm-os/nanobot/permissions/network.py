"""Bound the bytes delivered to the model SDK before it decodes JSON."""
import httpx

NETWORK_LIMIT = 1_048_576


class BoundedStream(httpx.AsyncByteStream):
    def __init__(self, source):
        self.source = source

    async def __aiter__(self):
        size = 0
        async for chunk in self.source:
            size += len(chunk)
            if size > NETWORK_LIMIT:
                raise ValueError("Model response exceeds byte limit")
            yield chunk

    async def aclose(self):
        await self.source.aclose()


class LocalTransport(httpx.AsyncHTTPTransport):
    async def handle_async_request(self, request):
        if (request.url.scheme, request.url.host, request.url.port) != ("http", "127.0.0.1", 11434):
            raise PermissionError("Unapproved model endpoint")
        request.headers["Accept-Encoding"] = "identity"
        response = await super().handle_async_request(request)
        if response.headers.get("content-encoding", "identity") != "identity":
            await response.aclose()
            raise ValueError("Unsupported model response encoding")
        response.stream = BoundedStream(response.stream)
        return response


def local_client():
    return httpx.AsyncClient(transport=LocalTransport(trust_env=False), timeout=30,
                             follow_redirects=False, trust_env=False)
