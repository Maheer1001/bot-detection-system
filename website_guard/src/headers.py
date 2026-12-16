from email.utils import formatdate
from http import HTTPStatus

HEADER_NAME_CHARS = frozenset(
    b"!#$%&'*+-.^_`|~"
    b"0123456789"
    b"ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    b"abcdefghijklmnopqrstuvwxyz"
)

class RequestHeaders:
    def __init__(self, raw_header):
        self.headers = {}
        self.cookies = {}

        lines = raw_header.split(b"\r\n")

        request_line_parts = lines[0].split(b" ")
        if len(request_line_parts) != 3 or any(not part for part in request_line_parts):
            raise ValueError("Malformed request line")
        self.method, self.target, self.version = request_line_parts
        
        if not self.method in {b"CONNECT", b"DELETE", b"GET", b"HEAD", b"OPTIONS",
                          b"PATCH", b"POST", b"PUT", b"QUERY", b"TRACE"}:
            raise ValueError(f"Unsupported request method: {self.method!r}")

        if self.version != b"HTTP/1.1":
            raise ValueError(f"Unsupported HTTP version: {self.version!r}")

        for line in lines[1:]:
            if not line:
                break

            if b":" not in line:
                raise ValueError("Malformed HTTP header")
            if line.startswith((b" ", b"\t")):
                raise ValueError("Obsolete folded header")

            name, value = line.split(b":", 1)
            name = name.lower()
            if not name or any(c not in HEADER_NAME_CHARS for c in name):
                raise ValueError("Invalid HTTP header name")
            value = value.strip(b" \t")
            self.headers.setdefault(name, []).append(value)
            if name == b"cookie":
                self.update_cookies_from_header(value)

        hosts = self.headers.get(b"host", [])
        if len(hosts) != 1 or not hosts[0]:
            raise ValueError("HTTP/1.1 requires exactly one Host header")

        if self.headers.get(b"transfer-encoding"):
            raise NotImplementedError("Transfer-Encoding is unsupported")

    def __getitem__(self, key):
        return self.headers.get(key.lower(), [])

    def __setitem__(self, key, value):
        self.headers[key.lower()] = value

    def __bytes__(self):
        s = self.method + b" " + self.target + b" " + self.version + b"\r\n"
        for key, values in self.headers.items():
            for value in values:
                s += key + b": " + value + b"\r\n"

        s += b"\r\n"
        return s

    def update_cookies_from_header(self, cookie_header_value):
        for entry in cookie_header_value.split(b";"):
            entry = entry.strip()
            if b"=" not in entry:
                raise ValueError("Malformed Cookie header")
            name, value = entry.split(b"=",1)
            self.cookies[name] = value

    def update_header_from_cookies(self):
        self[b"cookie"] = [
            b"; ".join(
                key + b"=" + value
                for key, value in self.cookies.items()
            )
        ]

    def set_cookie(self, cookie_key, value):
        self.cookies[cookie_key] = value
        self.update_header_from_cookies()

    def get_cookie(self, cookie_key):
        if not cookie_key in self.cookies:
            return None
        return self.cookies[cookie_key]

    def requested_conn_close(self):
        connection_headers = self.headers.get(b"connection", [])
        tcp_conn_close_requested = any(
            entry.strip().lower() == b"close"
            for header in connection_headers
            for entry in header.split(b",")
        )
        return tcp_conn_close_requested

    def strip_conn_headers(self):
        connection_headers = self.headers.get(b"connection", [])
        names = {
            name.strip().lower()
            for value in connection_headers
            for name in value.split(b",")
        }
        for name in names:
            self.headers.pop(name, None)
        self.headers.pop(b"connection", None)

    def is_navigation(self):
        return (
            self.method in {b"GET", b"POST"}
            and self.headers.get(b"sec-fetch-mode") == [b"navigate"]
            and self.headers.get(b"sec-fetch-dest") == [b"document"]
        )

    def set_length(self, length):
        self[b"Content-Length"] = [str(length).encode("ascii")]
        
    @staticmethod
    async def read_headers(reader):
        raw_header = await reader.readuntil(b"\r\n\r\n")
        return RequestHeaders(raw_header)



class ResponseHeaders:
    def __init__(self, **kwargs):
        self.status = HTTPStatus.OK
        self.version = b"HTTP/1.1"
        self.headers = {}
        self.cookies = {}

        if "raw_header" in kwargs:
            lines = kwargs["raw_header"].split(b"\r\n")

            status_line_parts = lines[0].split(b" ", 2)
            if len(status_line_parts) < 2:
                raise ValueError("Malformed status line")

            self.version = status_line_parts[0]
            if len(status_line_parts[1]) != 3 or not status_line_parts[1].isdigit():
                raise ValueError(f"Malformed HTTP status code: {status_line_parts[1]!r}")
            try:
                self.status = HTTPStatus(int(status_line_parts[1]))
            except ValueError:
                raise ValueError(f"Unknown HTTP status code: {status_line_parts[1]!r}")

            if self.version != b"HTTP/1.1":
                raise ValueError(f"Unsupported HTTP version: {self.version!r}")

            for line in lines[1:]:
                if not line:
                    break

                if b":" not in line:
                    raise ValueError("Malformed HTTP header")
                if line.startswith((b" ", b"\t")):
                    raise ValueError("Obsolete folded header")

                name, value = line.split(b":", 1)
                name = name.lower()
                if not name or any(c not in HEADER_NAME_CHARS for c in name):
                    raise ValueError("Invalid HTTP header name")
                value = value.strip(b" \t")
                self.headers.setdefault(name, []).append(value)

        if "status" in kwargs:
            self.status = kwargs["status"]

        if "headers" in kwargs:
            for (name, values) in kwargs["headers"].items():
                name = name.lower()
                self[name] = list(values)

        if self.headers.get(b"transfer-encoding"):
            raise NotImplementedError("Transfer-Encoding is unsupported")

        if "cookies" in kwargs:
            for (cookie_key, value, expires) in kwargs["cookies"]:
                self.set_cookie(cookie_key, value, expires)

    def __getitem__(self, key):
        return self.headers.get(key.lower(), [])

    def __setitem__(self, key, value):
        key = key.lower()
        self.headers[key] = value

    def __bytes__(self):
        s = self.version + b" " \
            + str(self.status.value).encode("ascii") + b" " \
            + self.status.phrase.encode("ascii") + b"\r\n"

        for key, values in self.headers.items():
            for value in values:
                s += key + b": " + value + b"\r\n"

        for key, value in self.cookies.items():
            c = b"Set-Cookie: "
            c += key + b"=" + value[0] + b"; "
            c += b"path=/; "
            c += b"expires=" + formatdate(value[1], usegmt=True).encode("ascii") + b"; "
            c += b"Secure; HttpOnly; SameSite=Lax\r\n"
            s += c

        s += b"\r\n"
        return s

    def clear_cookie(self, cookie_key):
        self.cookies[cookie_key] = (b"deleted", 0)

    def set_cookie(self, cookie_key, value, expires):
        self.cookies[cookie_key] = (value, expires)

    def set_length(self, length):
        self[b"Content-Length"] = [str(length).encode("ascii")]

    def requested_conn_close(self):
        connection_headers = self.headers.get(b"connection", [])
        tcp_conn_close_requested = any(
            entry.strip().lower() == b"close"
            for header in connection_headers
            for entry in header.split(b",")
        )
        return tcp_conn_close_requested

    def strip_conn_headers(self):
        connection_headers = self.headers.get(b"connection", [])
        names = {
            name.strip().lower()
            for value in connection_headers
            for name in value.split(b",")
        }
        for name in names:
            self.headers.pop(name, None)
        self.headers.pop(b"connection", None)

    @staticmethod
    async def read_headers(reader):
        raw_header = await reader.readuntil(b"\r\n\r\n")
        return ResponseHeaders(raw_header=raw_header)
