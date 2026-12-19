#!/usr/bin/env python3
"""Run an ngspice deck of this folder through BetterSPICE's ngspice at one or more temperatures, and print signals.
Dedicated to the public domain under CC0 1.0.

Run: /usr/bin/python3 -I -B run_deck.py DECK.cir --temps=-40,25,125 --signals 'V(VIN)' 'I(V3V3)'
     (write --temps with '=' when the list starts with a minus sign)

Needs BetterSPICE 1.2.0 (`bspice`) with its model library in /usr/lib/BetterSPICE/models. The vendor model files stay
there; no deck in this folder copies one. A deck names a vendor subcircuit that ngspice cannot include whole with

    *@subckt NAME FILE

and this script puts that one `.SUBCKT NAME ... .ENDS` block in its place before it runs the deck. The deck must not
hold `.options temp`: this script adds it, once per temperature. An `.op` deck prints one line per temperature; a sweep
or a transient prints CSV with the sweep variable or `TIME` first.
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys
import tempfile

SUBCKT_DIRECTIVE = re.compile(r"^\*@subckt\s+(\S+)\s+(\S+)\s*$", re.MULTILINE)


def extract_subckt(name, library_text):
    """The `.SUBCKT name ... .ENDS` block of a library, case-insensitive on the keywords and the name."""
    match = re.search(rf"^\.SUBCKT\s+{re.escape(name)}\s.*?^\.ENDS\b[^\n]*$", library_text,
                      re.IGNORECASE | re.MULTILINE | re.DOTALL)
    if match is None:
        raise ValueError(f"no subcircuit {name} in the library")
    return match.group(0)


def expand(deck_text, read=lambda path: pathlib.Path(path).read_text(errors="replace")):
    """The deck with each `*@subckt NAME FILE` line replaced by that subcircuit."""
    return SUBCKT_DIRECTIVE.sub(lambda match: extract_subckt(match.group(1), read(match.group(2))), deck_text)


def with_temperature(deck_text, temperature):
    if re.search(r"^\.options\b.*\btemp\s*=", deck_text, re.IGNORECASE | re.MULTILINE):
        raise ValueError("the deck sets its own temperature")
    head, separator, tail = deck_text.rpartition("\n.end")
    if not separator:
        raise ValueError("the deck has no .end line")
    return f"{head}\n.options temp={temperature}{separator}{tail}"


def run(deck_text, temperature):
    with tempfile.TemporaryDirectory(prefix="gdh-deck-") as scratch:
        path = pathlib.Path(scratch) / "deck.cir"
        path.write_text(with_temperature(deck_text, temperature))
        result = subprocess.run(["bspice", "ngspice", str(path), "--out", "json"], capture_output=True, text=True,
                                timeout=900, cwd=scratch)
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        sys.exit(f"ngspice output was not JSON:\n{result.stdout[:2000]}\n{result.stderr[:2000]}")
    if "series" not in data:
        sys.exit(f"no results at {temperature} degC: {json.dumps(data)[:1500]}")
    signals = {series["name"].upper(): series["values"] for series in data["series"]}
    if "x" in data:
        signals[data.get("x_name", "x").upper()] = data["x"]
    return signals


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("deck", type=pathlib.Path)
    parser.add_argument("--temps", default="25")
    parser.add_argument("--signals", nargs="+", required=True)
    arguments = parser.parse_args()
    deck_text = expand(arguments.deck.read_text())
    for temperature in arguments.temps.split(","):
        series = run(deck_text, temperature)
        missing = [name for name in arguments.signals if name.upper() not in series]
        if missing:
            sys.exit(f"signals not in the output: {missing}; available: {sorted(series)[:60]}")
        columns = [series[name.upper()] for name in arguments.signals]
        if len(columns[0]) == 1:
            print(f"T={temperature:>4} " + "  ".join(f"{name}={column[0]:.6g}"
                                                     for name, column in zip(arguments.signals, columns)))
        else:
            print(f"# T={temperature}")
            print(",".join(arguments.signals))
            for row in zip(*columns):
                print(",".join(f"{value:.6g}" for value in row))


if __name__ == "__main__":
    main()
