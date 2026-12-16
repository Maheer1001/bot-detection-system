from http import HTTPStatus

from headers import RequestHeaders, ResponseHeaders


def parse_content_length(headers):
    values = headers[b"content-length"]
    if not values:
        return None
    parsed_values = []
    for field_value in values:
        for value in field_value.split(b","):
            value = value.strip()
            if not value or not value.isdigit():
                raise ValueError(f"Invalid Content-Length value: {value!r}")
            parsed_values.append(int(value))
    if len(set(parsed_values)) != 1:
        raise ValueError("Conflicting Content-Length values")
    return parsed_values[0]


def validate_transfer_encoding(headers):
    fields = headers[b"transfer-encoding"]
    if not fields:
        return
    codings = [
        coding.strip().lower()
        for field in fields
        for coding in field.split(b",")
    ]
    if not codings or any(not coding for coding in codings):
        raise ValueError("Invalid Transfer-Encoding")
    if codings[-1] == b"chunked":
        raise NotImplementedError(
            "Chunked transfer coding is not supported"
        )
    raise ValueError("Unsupported Transfer-Encoding")


async def read_body(reader, headers, *, request_method=None):
    content_length = parse_content_length(headers)
    transfer_encoding = headers[b"transfer-encoding"]

    if transfer_encoding and content_length is not None:
        raise ValueError("Message contains both Transfer-Encoding and Content-Length")
    validate_transfer_encoding(headers)

    if isinstance(headers, RequestHeaders):
        if content_length is None:
            return b"", True

        return await reader.readexactly(content_length), True

    if not isinstance(headers, ResponseHeaders):
        raise TypeError("Unsupported headers type")

    if request_method is None:
        raise ValueError(
            "request_method is required when reading a response"
        )

    status = headers.status.value
    if request_method == b"HEAD":
        return b"", True
    if 100 <= status < 200:
        return b"", True
    if status in {HTTPStatus.NO_CONTENT, HTTPStatus.NOT_MODIFIED}:
        return b"", True

    if request_method == b"CONNECT" and 200 <= status < 300:
        raise NotImplementedError("Successful CONNECT tunnelling is not supported")

    if content_length is not None:
        return await reader.readexactly(content_length), True
    return await reader.read(), False
