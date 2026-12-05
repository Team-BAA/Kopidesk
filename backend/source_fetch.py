"""Bounded, robots-aware reads of public source sites and feeds."""

import ipaddress
import socket
import time
from functools import lru_cache
from typing import NamedTuple
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import urllib3

USER_AGENT = "Kopidesk"
MAX_BYTES = 2 * 1024 * 1024


class SourceUnavailable(ValueError):
    pass


class PublicResource(NamedTuple):
    url: str
    headers: dict[str, str]
    body: bytes
    status: int = 200


@lru_cache(maxsize=32)
def _fetch(url: str, cache_period: int) -> tuple[int, dict[str, str], bytes]:
    target = urlsplit(url)
    host = target.hostname
    if (target.scheme not in {"http", "https"} or not host or target.username is not None
            or target.port not in {None, 80, 443}):
        raise SourceUnavailable("Source must use a public HTTP or HTTPS address.")
    port = target.port or (443 if target.scheme == "https" else 80)
    addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    for _, _, _, _, address in addresses:
        ip = ipaddress.ip_address(address[0])
        if not ip.is_global or ip.is_multicast:
            raise SourceUnavailable("Source does not resolve to a public address.")

    # Connect to the validated IP, preserving the original Host header and TLS name.
    address = addresses[0][4][0]
    if target.scheme == "https":
        pool = urllib3.HTTPSConnectionPool(address, port, server_hostname=host, assert_hostname=host)
    else:
        pool = urllib3.HTTPConnectionPool(address, port)
    path = target.path or "/"
    if target.query:
        path += "?" + target.query
    with pool, pool.urlopen(
        "GET", path, headers={"Host": target.netloc, "User-Agent": USER_AGENT,
                              "Accept-Encoding": "identity"},
        redirect=False, retries=False, preload_content=False,
        timeout=urllib3.Timeout(connect=3, read=5),
    ) as response:
        body = response.read(MAX_BYTES + 1, decode_content=False)
        if len(body) > MAX_BYTES:
            raise SourceUnavailable("Source response exceeded the size limit.")
        headers = {k: response.headers[k] for k in (
            "location", "content-type", "content-encoding", "content-security-policy",
            "access-control-allow-origin", "x-content-type-options",
        ) if k in response.headers}
        return response.status, headers, body


def _read(url: str, *, robots: bool = False, fresh: bool = False) -> PublicResource:
    for _ in range(6):
        target = urlsplit(url)
        if not robots:
            policy = RobotFileParser()
            rules = _read(urljoin(url, "/robots.txt"), robots=True, fresh=fresh)
            policy.parse(rules.body.decode("utf-8-sig", "replace").splitlines())
            if not policy.can_fetch(USER_AGENT, url):
                raise SourceUnavailable("Access denied by robots.txt.")
        status, headers, body = _fetch(url, time.monotonic_ns() if fresh else int(time.monotonic() // 300))
        if status in {301, 302, 303, 307, 308} and (location := headers.get("location")):
            url = urljoin(target.geturl(), location)
            continue
        if robots and status in {404, 410}:
            return PublicResource(url, {}, b"")
        if not 200 <= status < 300:
            kind = "robots.txt" if robots else "Source"
            raise SourceUnavailable(f"{kind} returned HTTP {status}.")
        return PublicResource(url, headers, body, status)
    raise SourceUnavailable("Too many redirects.")


def read_public_resource(url: str, *, fresh: bool = False) -> PublicResource:
    try:
        return _read(url, fresh=fresh)
    except SourceUnavailable:
        raise
    except (ValueError, OSError, urllib3.exceptions.HTTPError) as exc:
        raise SourceUnavailable("Could not load the source or its robots.txt.") from exc


def read_public(url: str, *, fresh: bool = False) -> bytes:
    return read_public_resource(url, fresh=fresh).body
