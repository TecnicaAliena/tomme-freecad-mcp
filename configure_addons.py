"""Register existing Fasteners/Cables installations in this portable package."""
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fasteners', help='Directory containing FastenersCmd.py')
    parser.add_argument('--cables', help='Root of the Cables workbench')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    config = root / 'config' / 'addons.json'
    values = json.loads(config.read_text(encoding='utf-8-sig')) if config.is_file() else {}
    for key, signature in [('fasteners', 'FastenersCmd.py'), ('cables', 'freecad/cables')]:
        value = getattr(args, key)
        if value:
            path = Path(value).expanduser().resolve()
            if not (path / signature).exists():
                parser.error('Missing %s in %s' % (signature, path))
            values[key] = str(path)
    if args.fasteners or args.cables:
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(json.dumps(values, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(values, indent=2))


if __name__ == '__main__':
    main()
