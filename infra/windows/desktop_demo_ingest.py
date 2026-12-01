"""Initialize or resynchronize the bundled desktop demonstration data."""

import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from teacher_import import import_bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    seed = Path(__file__).resolve().parents[2] / 'database/desktop-demo.json'
    result = import_bundle(seed, os.environ)
    if args.output:
        result['quality'] = json.loads(seed.read_text(encoding='utf-8'))['quality']
        args.output.write_text(json.dumps(result), encoding='utf-8')


if __name__ == '__main__':
    main()
