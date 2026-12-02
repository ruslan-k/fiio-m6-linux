#!/usr/bin/env python3
"""Classify recorded ARM64 exception syndromes; do not infer a faulty driver."""
import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re

EVENT = re.compile(
    r'\[\s*(\d+\.\d+)\]\s+\[(\d+):\s*([^:]+):\s*(\d+)\]\s+'
    r'Bad mode in (.+?) handler detected, code (0x[0-9a-fA-F]{8})')
CLASSES = {0x2f: 'SError', 0x21: 'instruction abort at current exception level'}


def classify(data):
    events = {}
    text = data.decode(errors='replace')
    for match in EVENT.finditer(text):
        timestamp, cpu, process, pid, handler, code = match.groups()
        event = dict(timestamp=timestamp, cpu=int(cpu), process=process.strip(),
                     pid=int(pid), handler=handler, code=code)
        ec = (int(code, 16) >> 26) & 0x3f
        event.update(exception_class=hex(ec), classification=CLASSES.get(ec, 'unclassified'))
        events[match.group(0)] = event
    ordered = sorted(events.values(), key=lambda event: Decimal(event['timestamp']))
    return dict(input_sha256=hashlib.sha256(data).hexdigest(), events=ordered,
                earliest_recorded_exception=ordered[0] if ordered else None,
                panic_lines=list(dict.fromkeys(line for line in text.splitlines()
                                              if 'Kernel panic - not syncing:' in line)),
                root_cause='unresolved; syndrome class and interrupted process are not fault provenance')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    args = parser.parse_args()
    print(json.dumps(classify(args.log.read_bytes()), indent=2))
