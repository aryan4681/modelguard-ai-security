"""Pickle threat detector -- the core of ModelGuard.

A pickle is a little stack program. The opcodes that make pickles dangerous are:

  GLOBAL          push a reference to ``module attr`` (protocol 0/1 form)
  STACK_GLOBAL    push a reference resolved from the two strings already on the
                  stack (protocol 2+ form -- what modern ``pickle.dump`` emits)
  REDUCE          call the top-of-stack callable with the given args
  INST / OBJ / NEWOBJ   construct an object, which can invoke a constructor

We never *execute* the pickle. We statically walk its opcode stream with
``pickletools.genops`` and flag any reference to a known-dangerous callable plus
any REDUCE that would invoke one. Because modern pickles use STACK_GLOBAL (the
module and attribute are pushed as separate string opcodes immediately before),
we track recently pushed strings to recover the ``module.attr`` being referenced.

This mirrors the idea behind tools like ``fickling``, kept deliberately small
and readable.
"""
from __future__ import annotations

import io
import pickletools
from dataclasses import dataclass, field, asdict
from typing import Any

# module -> attributes that enable code execution / I/O when called.
# A "*" means "any attribute of this module is suspicious".
DANGEROUS: dict[str, set[str]] = {
    "os": {"system", "popen", "exec", "execv", "execve", "execvp", "spawnv", "spawnl"},
    "posix": {"system", "popen", "exec", "execv", "execve"},
    "nt": {"system", "popen"},
    "subprocess": {"*"},
    "builtins": {"eval", "exec", "compile", "__import__", "getattr", "open"},
    "__builtin__": {"eval", "exec", "compile", "__import__", "getattr", "open"},
    "socket": {"*"},
    "shutil": {"rmtree", "move", "copy"},
    "importlib": {"*"},
    "pty": {"spawn"},
    "code": {"interact", "InteractiveInterpreter"},
    "webbrowser": {"open"},
    "ctypes": {"*"},
}

# String-pushing opcodes whose argument is the literal string value.
_STRING_OPCODES = {
    "SHORT_BINUNICODE", "BINUNICODE", "BINUNICODE8", "UNICODE",
    "SHORT_BINSTRING", "BINSTRING", "STRING",
}

# Opcodes that construct an object during unpickling (worth noting, not damning).
_CONSTRUCT_OPCODES = {"INST", "OBJ", "NEWOBJ", "NEWOBJ_EX", "BUILD"}


@dataclass
class Finding:
    severity: str          # "critical" | "warning"
    opcode: str
    detail: str
    position: int


@dataclass
class ScanResult:
    verdict: str                       # "clean" | "malicious" | "error"
    findings: list[Finding] = field(default_factory=list)
    opcode_count: int = 0
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _is_dangerous(module: str, attr: str) -> bool:
    allowed = DANGEROUS.get(module)
    if allowed is None:
        return False
    return "*" in allowed or attr in allowed


def scan_pickle_bytes(data: bytes) -> ScanResult:
    """Statically analyze pickle bytes without executing them."""
    result = ScanResult(verdict="clean")
    recent_strings: list[str] = []   # rolling buffer of recently pushed strings
    saw_dangerous_global = False

    def flag_global(module: str, attr: str, opcode: str, pos: int) -> None:
        nonlocal saw_dangerous_global
        if module and _is_dangerous(module, attr):
            saw_dangerous_global = True
            result.findings.append(
                Finding("critical", opcode,
                        f"references dangerous callable `{module}.{attr}`", pos))
        else:
            result.findings.append(
                Finding("warning", opcode,
                        f"references global `{module}.{attr}`" if module
                        else "dynamic global reference", pos))

    try:
        for opcode, arg, pos in pickletools.genops(io.BytesIO(data)):
            result.opcode_count += 1
            name = opcode.name

            if name in _STRING_OPCODES and isinstance(arg, str):
                recent_strings.append(arg)
                if len(recent_strings) > 4:
                    recent_strings.pop(0)
                continue

            if name == "GLOBAL":
                # protocol 0/1: arg is "module attr"
                module = attr = ""
                if isinstance(arg, str):
                    parts = arg.split(" ", 1)
                    if len(parts) == 2:
                        module, attr = parts
                flag_global(module, attr, name, pos)

            elif name == "STACK_GLOBAL":
                # protocol 2+: module and attr are the last two strings pushed
                module = recent_strings[-2] if len(recent_strings) >= 2 else ""
                attr = recent_strings[-1] if len(recent_strings) >= 1 else ""
                flag_global(module, attr, name, pos)

            elif name == "REDUCE":
                result.findings.append(
                    Finding("warning", name,
                            "invokes a callable during unpickling (__reduce__)", pos))

            elif name in _CONSTRUCT_OPCODES:
                result.findings.append(
                    Finding("warning", name,
                            "constructs an object during unpickling", pos))

    except Exception as exc:  # malformed / truncated pickle
        return ScanResult(verdict="error", error=str(exc))

    # A reference to a known-dangerous callable is the damning signal.
    result.verdict = "malicious" if saw_dangerous_global else "clean"
    return result
