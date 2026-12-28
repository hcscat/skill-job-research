"""TC-V2-17: one serialized, paced request stream per source that stops on restrictions."""
import io
import urllib.error

import pytest

import source_gate


class Clock:
    def __init__(self):
        self.now, self.slept = 0.0, []

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


def gate(**kwargs):
    clock = Clock()
    g = source_gate.SourceGate("board", 4.0, 6.0, hosts=("jobs.example",), clock=clock.monotonic,
                               sleep=clock.sleep, rand=lambda a, b: 5.0, **kwargs)
    return g, clock


def http_error(code):
    return urllib.error.HTTPError("https://jobs.example/list", code, "x", {}, io.BytesIO(b""))


def test_requests_are_paced_and_counted():
    g, clock = gate()
    assert [g.call(lambda: {"page": n}, url="https://jobs.example/list") for n in range(3)] == [
        {"page": 0}, {"page": 1}, {"page": 2}]
    assert clock.slept == [5.0, 5.0]
    assert g.coverage() == {"source": "board", "requests": 3, "hold": None, "coverage": "complete"}


@pytest.mark.parametrize("failure,code", [
    (lambda: (_ for _ in ()).throw(http_error(403)), "access_restricted"),
    (lambda: (_ for _ in ()).throw(http_error(429)), "rate_limited"),
    (lambda: "<html>Please complete the security check</html>", "security_check"),
    (lambda: b"<html>Please complete the security check</html>", "security_check"),
])
def test_tc_v2_17_restriction_holds_the_source_without_retry(failure, code):
    calls = []
    g, _ = gate(challenge=r"security check")
    def perform():
        calls.append(1)
        return failure()
    with pytest.raises(source_gate.SourceHeld) as error:
        g.call(perform, url="https://jobs.example/list")
    assert error.value.code == code
    with pytest.raises(source_gate.SourceHeld):
        g.call(perform, url="https://jobs.example/list")
    assert len(calls) == 1  # no retry: the held source sends nothing more
    assert g.coverage()["coverage"] == "partial" and g.coverage()["hold"] == code


def test_other_http_errors_are_raised_without_a_hold():
    g, _ = gate()
    with pytest.raises(urllib.error.HTTPError):
        g.call(lambda: (_ for _ in ()).throw(http_error(500)), url="https://jobs.example/list")
    assert g.code is None


@pytest.mark.parametrize("url,ok", [
    ("https://jobs.example/list", True), ("https://api.jobs.example/x", False), ("http://jobs.example/x", False),
    ("https://jobs.example:8443/x", False), ("https://user" + "@jobs.example/x", False),
    ("https://jobs.example/a/../b", False), ("https://jobs.example/%2e%2e/b", False),
    ("https://evil.example/jobs.example", False),
])
def test_url_policy(url, ok):
    assert source_gate.url_allowed(url, ("jobs.example",)) is ok
    g, _ = gate()
    if not ok:
        with pytest.raises(source_gate.RedirectBlocked):
            g.call(lambda: "never", url=url)


def test_subdomain_rule():
    assert source_gate.url_allowed("https://api.jobs.example/x", (".jobs.example",))
