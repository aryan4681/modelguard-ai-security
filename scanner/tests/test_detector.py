"""Unit tests for the pickle threat detector.

These build pickles the same way an attacker (or a normal user) would, then
assert ModelGuard reaches the right verdict -- including for the modern
STACK_GLOBAL encoding that ``pickle.dumps`` emits by default.
"""
import os
import pickle
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from detector import scan_pickle_bytes  # noqa: E402


class _OsSystem:
    def __reduce__(self):
        return (os.system, ("echo pwned",))


class _Subprocess:
    def __reduce__(self):
        return (subprocess.call, (["true"],))


class _Eval:
    def __reduce__(self):
        return (eval, ("1+1",))


def test_clean_object_is_clean():
    data = pickle.dumps({"name": "clf", "weights": [0.1, 0.2, 0.3]})
    result = scan_pickle_bytes(data)
    assert result.verdict == "clean"
    assert not [f for f in result.findings if f.severity == "critical"]


def test_os_system_is_malicious():
    result = scan_pickle_bytes(pickle.dumps(_OsSystem()))
    assert result.verdict == "malicious"
    assert any("system" in f.detail for f in result.findings if f.severity == "critical")


def test_subprocess_is_malicious():
    result = scan_pickle_bytes(pickle.dumps(_Subprocess()))
    assert result.verdict == "malicious"


def test_eval_is_malicious():
    result = scan_pickle_bytes(pickle.dumps(_Eval()))
    assert result.verdict == "malicious"


def test_detection_holds_across_protocols():
    # protocol 0/1 use GLOBAL; 2+ use STACK_GLOBAL. Both must be caught.
    for proto in range(0, pickle.HIGHEST_PROTOCOL + 1):
        data = pickle.dumps(_OsSystem(), protocol=proto)
        assert scan_pickle_bytes(data).verdict == "malicious", f"missed at protocol {proto}"


def test_garbage_is_error_not_crash():
    result = scan_pickle_bytes(b"\x80\x05not-a-real-pickle\xff\xff")
    assert result.verdict in ("error", "clean")  # must not raise
