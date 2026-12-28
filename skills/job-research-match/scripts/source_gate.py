"""One serialized, paced request stream per source that stops on access restrictions.

No retry, no alternate endpoint, no disguised header: a security check, HTTP 403, or HTTP 429
holds the source for the rest of the run and coverage becomes partial.
"""
import random
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

HOLD_CODES = {403: "access_restricted", 429: "rate_limited"}


class SourceHeld(Exception):
    """The source is stopped for this run; `code` names the restriction."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class RedirectBlocked(Exception):
    """A URL or redirect left the allowed https hosts."""


def url_allowed(url, hosts):
    """https only, default port, listed host (a leading dot allows subdomains), no path tricks."""
    parts = urllib.parse.urlsplit(str(url))
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or parts.username or parts.password or parts.port not in (None, 443):
        return False
    if not any(host == h or h.startswith(".") and (host.endswith(h) or host == h[1:]) for h in hosts):
        return False
    return not re.search(r"(?:^|/)\.\.?(?:/|$)|%2e|\\|@", parts.path, re.I)


class _Redirects(urllib.request.HTTPRedirectHandler):
    def __init__(self, hosts):
        super().__init__()
        self.hosts = hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urllib.parse.urljoin(req.full_url, newurl)
        if not url_allowed(target, self.hosts):
            raise RedirectBlocked(code)
        return super().redirect_request(req, fp, code, msg, headers, target)


def open_url(request, hosts, timeout=25):
    """Open a request whose every redirect hop stays within `hosts`; hops are host-checked only, not paced."""
    if not url_allowed(request if isinstance(request, str) else request.full_url, hosts):
        raise RedirectBlocked("initial_url")
    return urllib.request.build_opener(_Redirects(hosts)).open(request, timeout=timeout)


class SourceGate:
    def __init__(self, source, min_delay=4.0, max_delay=None, *, hosts=(), challenge=None,
                 sleep=time.sleep, clock=time.monotonic, rand=random.uniform):
        self.source, self.hosts, self.min_delay, self.max_delay = source, tuple(hosts), float(min_delay), max_delay
        self.challenge = re.compile(challenge, re.I | re.S) if challenge else None
        self._sleep, self._clock, self._rand, self._lock = sleep, clock, rand, threading.Lock()
        self._last, self.code, self.requests = None, None, 0

    def call(self, perform, url=None):
        """Run one request: hold check, host policy, randomized gap, then restriction classification.

        The gap and the request count apply per `call()`; redirects inside `perform` add neither.
        """
        with self._lock:
            if self.code:
                raise SourceHeld(self.code)
            if url is not None and self.hosts and not url_allowed(url, self.hosts):
                raise RedirectBlocked("initial_url")
            if self._last is not None:
                gap = self._rand(self.min_delay, self.max_delay) if self.max_delay else self.min_delay
                remaining = gap - (self._clock() - self._last)
                if remaining > 0:
                    self._sleep(remaining)
            self.requests += 1
            try:
                result = perform()
            except urllib.error.HTTPError as error:
                self.code = HOLD_CODES.get(error.code)
                if self.code:
                    raise SourceHeld(self.code) from error
                raise
            finally:
                self._last = self._clock()
            text = result.decode("utf-8", errors="ignore") if isinstance(result, (bytes, bytearray)) else result
            if self.challenge and isinstance(text, str) and self.challenge.search(text):
                self.code = "security_check"
                raise SourceHeld(self.code)
            return result

    def coverage(self):
        return {"source": self.source, "requests": self.requests, "hold": self.code,
                "coverage": "partial" if self.code else "complete"}
