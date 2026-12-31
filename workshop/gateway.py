import httpx


class GatewayError(Exception):
    """A connector call failed. `unsure` means it may still have gone through."""

    def __init__(self, message, status=None, body=None, unsure=False):
        super().__init__(message)
        self.status = status
        self.body = body
        self.unsure = unsure


def post(url, timeout=25, **kwargs):
    """POST through the Sprites gateway, which adds the key. Returns parsed JSON."""
    try:
        response = httpx.post(url, timeout=timeout, **kwargs)
    except (httpx.UnsupportedProtocol, httpx.InvalidURL) as error:
        raise GatewayError(
            f"The address in .env is wrong. It must start with http:// but the elves got: {url}"
        ) from error
    except (httpx.ConnectError, httpx.ConnectTimeout) as error:
        raise GatewayError("Could not reach the gateway.") from error
    except httpx.HTTPError as error:
        raise GatewayError(
            f"No answer from the gateway ({type(error).__name__}).", unsure=True
        ) from error
    try:
        body = response.json()
    except ValueError:
        body = None
    if response.is_error:
        raise GatewayError(
            f"The gateway said {response.status_code}: {response.text[:200]}",
            status=response.status_code,
            body=body,
            unsure=response.status_code >= 500,
        )
    return body
