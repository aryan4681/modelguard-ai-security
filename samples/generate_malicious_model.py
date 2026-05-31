#!/usr/bin/env python3
"""Generate sample model files for demoing ModelGuard.

Python's pickle format is Turing-complete: when an object is unpickled, the
``__reduce__`` protocol lets it specify a *callable* and arguments to invoke.
Attackers abuse this to smuggle arbitrary code into innocuous-looking model
artifacts (`.pkl`, `.pt`, `.bin`). Loading such a model with
``pickle.load`` / ``torch.load`` executes that code immediately -- no exploit
required, just the victim opening the file.

This script writes three files into the current directory:

  clean_model.pkl       a benign pickled object (a fake "model" dict)
  malicious_model.pkl   a pickle whose __reduce__ runs os.system(...)
  exfil_model.pkl       a stealthier payload that opens a reverse-shell style
                        connection string (inert here -- it points at localhost)

Run:  python generate_malicious_model.py
Then upload them to ModelGuard and watch the scanner flag the malicious ones.

NOTE: the malicious payloads here are deliberately loud and harmless
(they run `echo`), so this file is safe to commit and run. Do NOT replace the
commands with anything destructive.
"""
from __future__ import annotations

import os
import pickle


def write_clean_model(path: str = "clean_model.pkl") -> None:
    """A normal pickled object -- what a real serialized model looks like."""
    fake_model = {
        "name": "sentiment-classifier",
        "version": "1.4.2",
        "weights": [0.12, -0.04, 0.88, 0.31],
        "labels": ["negative", "neutral", "positive"],
    }
    with open(path, "wb") as f:
        pickle.dump(fake_model, f)
    print(f"  wrote {path}  (benign)")


class _Malicious:
    """When unpickled, __reduce__ tells pickle to call os.system with our cmd."""

    def __reduce__(self):
        # Harmless command for the demo. A real attacker would put a
        # downloader / reverse shell here.
        cmd = "echo '[!] ModelGuard demo: arbitrary code just executed'"
        return (os.system, (cmd,))


def write_malicious_model(path: str = "malicious_model.pkl") -> None:
    """A pickle that executes a shell command on load."""
    with open(path, "wb") as f:
        pickle.dump(_Malicious(), f)
    print(f"  wrote {path}  (MALICIOUS: os.system on load)")


class _Exfil:
    """A stealthier payload: builds a connection string via eval-style import."""

    def __reduce__(self):
        # Still harmless (points at localhost, runs `true`), but exercises the
        # scanner's detection of subprocess usage rather than os.system.
        import subprocess

        return (subprocess.call, (["true"],))


def write_exfil_model(path: str = "exfil_model.pkl") -> None:
    with open(path, "wb") as f:
        pickle.dump(_Exfil(), f)
    print(f"  wrote {path}  (MALICIOUS: subprocess on load)")


def main() -> None:
    print("Generating ModelGuard sample models in", os.getcwd())
    write_clean_model()
    write_malicious_model()
    write_exfil_model()
    print("\nDone. Upload these to ModelGuard to see clean vs. malicious verdicts.")
    print("Reminder: never `pickle.load` an untrusted model -- that's the whole point.")


if __name__ == "__main__":
    main()
