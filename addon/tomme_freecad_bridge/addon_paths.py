"""Resolve optional workbenches without borrowing another Python runtime."""
import json
import os
import sys
import hashlib
import xml.etree.ElementTree as ET
from pathlib import Path


def _identity(path):
    """Read installed metadata; a validated revision is not an installed revision."""
    root = Path(path)
    result = {'version': None, 'commit': None, 'package_xml_sha256': None}
    metadata = root / 'package.xml'
    if metadata.is_file():
        data = metadata.read_bytes()
        result['package_xml_sha256'] = hashlib.sha256(data).hexdigest()
        try:
            xml = ET.fromstring(data)
            result['version'] = next((e.text.strip() for e in xml.iter()
                                      if e.tag.rsplit('}', 1)[-1] == 'version' and e.text), None)
        except ET.ParseError:
            pass
    git = root / '.git'
    if git.is_dir() and (git / 'HEAD').is_file():
        head = (git / 'HEAD').read_text(encoding='utf-8').strip()
        if head.startswith('ref: '):
            ref = head[5:]
            ref_file = git / ref
            head = ref_file.read_text(encoding='utf-8').strip() if ref_file.is_file() else ''
            if not head and (git / 'packed-refs').is_file():
                for line in (git / 'packed-refs').read_text(encoding='utf-8').splitlines():
                    if line.endswith(' ' + ref):
                        head = line.split()[0]
                        break
        if len(head) == 40 and all(c in '0123456789abcdefABCDEF' for c in head):
            result['commit'] = head.lower()
    return result


def _activate(root):
    root = Path(root)
    config = root / 'config' / 'addons.json'
    configured = json.loads(config.read_text(encoding='utf-8-sig')) if config.is_file() else {}
    resolved = {}
    defaults = {'fasteners': ('Fasteners', 'fasteners', 'FreeCAD_FastenersWB'),
                'cables': ('Cables', 'cables')}
    roaming = Path(os.environ.get('APPDATA', '')) / 'FreeCAD' / 'Mod'
    for key, folders in defaults.items():
        explicit = os.environ.get('TOMME_' + key.upper() + '_PATH') or configured.get(key)
        if explicit:
            candidate = Path(explicit).expanduser()
            if not candidate.is_absolute():
                candidate = root / candidate
            if not candidate.is_dir():
                raise ValueError('Configured workbench path is missing: ' + str(candidate))
        else:
            candidate = next((roaming / folder for folder in folders
                              if (roaming / folder).is_dir()), None)
        if candidate:
            candidate = candidate.resolve()
            # Some addons use absolute sibling imports in addition to packages.
            sys.path.insert(0, str(candidate))
            os.environ['TOMME_' + key.upper() + '_PATH'] = str(candidate)
            resolved[key] = str(candidate)
    return resolved
