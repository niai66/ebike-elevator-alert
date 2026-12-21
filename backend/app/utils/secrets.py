from urllib.parse import urlsplit, urlunsplit


def mask_connection_uri(value: str | None) -> str | None:
    if not value:
        return value
    try:
        parsed = urlsplit(value)
    except ValueError:
        return "***"
    if parsed.username is None and parsed.password is None:
        return value

    try:
        hostname = parsed.hostname or ""
        port_value = parsed.port
    except ValueError:
        return "***"
    port = f":{port_value}" if port_value else ""
    masked_netloc = f"***:***@{hostname}{port}"
    return urlunsplit(
        (
            parsed.scheme,
            masked_netloc,
            parsed.path,
            parsed.query,
            parsed.fragment,
        )
    )

