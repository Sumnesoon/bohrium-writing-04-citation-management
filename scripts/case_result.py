"""Inspect the supplied case and write a checked Harbor result.json."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile


JSON_TYPES = {
    'object': (dict,), 'array': (list,), 'string': (str,), 'number': (int, float),
    'integer': (int,), 'boolean': (bool,), 'null': (type(None),),
}


def read_json(path):
    def reject_constant(value):
        raise ValueError(f'non-JSON number: {value}')

    return json.loads(path.read_text(encoding='utf-8-sig'), parse_constant=reject_constant)


def contract_fields(contract):
    if isinstance(contract, dict):
        properties = contract.get('properties')
        if isinstance(properties, dict):
            required = contract.get('required', list(properties))
            if not isinstance(required, list) or any(not isinstance(name, str) for name in required):
                raise ValueError('contract required must be an array of names')
            return properties, required
        if 'fields' in contract and isinstance(contract['fields'], (list, dict)):
            return contract_fields(contract['fields'])
        return contract, list(contract)
    if isinstance(contract, list):
        fields = {}
        for item in contract:
            if isinstance(item, str):
                fields[item] = {}
            elif isinstance(item, dict):
                name = item.get('name') or item.get('field') or item.get('key')
                if not isinstance(name, str) or not name:
                    raise ValueError(f'unnamed field descriptor: {item!r}')
                fields[name] = item
            else:
                raise ValueError(f'unsupported field descriptor: {item!r}')
        return fields, [name for name, spec in fields.items() if spec.get('required') is not False]
    raise ValueError('output_contract must declare fields in an object or array')


def type_errors(value, spec, path):
    if not isinstance(spec, dict):
        return []
    types = spec.get('type')
    if isinstance(types, str):
        types = [types]
    recognized = [kind for kind in types if isinstance(kind, str) and kind in JSON_TYPES] if isinstance(types, list) else []
    if recognized and not any(type(value) in JSON_TYPES[kind] for kind in recognized):
        return [f'{path}: expected {" or ".join(recognized)}']
    errors = []
    if isinstance(value, dict) and isinstance(spec.get('properties'), dict):
        errors.extend(f'{path}.{name}: missing' for name in spec.get('required', []) if name not in value)
        for name, item in value.items():
            errors.extend(type_errors(item, spec['properties'].get(name), f'{path}.{name}'))
    if isinstance(value, list) and isinstance(spec.get('items'), dict):
        for index, item in enumerate(value):
            errors.extend(type_errors(item, spec['items'], f'{path}[{index}]'))
    return errors


def inventory(input_root):
    sources = []
    for path in sorted(input_root.rglob('*')):
        if path.is_symlink() or not path.is_file() or input_root not in path.resolve().parents:
            continue
        digest = hashlib.sha256()
        with path.open('rb') as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(chunk)
        sources.append({'path': path.relative_to(input_root).as_posix(), 'sha256': digest.hexdigest()})
    return sources


def finalize(case, payload, output):
    fields, required = contract_fields(case['output_contract'])
    result = dict(payload)
    if 'case_id' in result and result['case_id'] != case['case_id']:
        raise ValueError('payload case_id differs from case.json')
    result['case_id'] = case['case_id']
    for name in ('status', 'sources', 'uncertainty', 'change_records'):
        if name not in result:
            raise ValueError(f'payload is missing {name}')
    if not isinstance(result['status'], str) or not result['status'].strip():
        raise ValueError('status must be a nonempty string')
    errors = [f'{name}: missing' for name in required if name not in result]
    for name in fields.keys() & result.keys():
        errors.extend(type_errors(result[name], fields[name], name))
    artifacts = result.get('artifact_paths', [])
    if not isinstance(artifacts, list) or not all(isinstance(name, str) for name in artifacts):
        raise ValueError('artifact_paths must be an array of relative path strings')
    for name in artifacts:
        relative = Path(name)
        path = (output / relative).resolve()
        if relative.is_absolute() or output not in path.parents or path == output / 'result.json' or not path.is_file():
            errors.append(f'artifact missing or outside output: {name}')
    if errors:
        raise ValueError('\n'.join(sorted(errors)))
    result.setdefault('output_contract', case['output_contract'])
    text = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + '\n'
    output.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode='w', dir=output, encoding='utf-8', newline='\n', delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(text)
    try:
        os.replace(temporary, output / 'result.json')
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    inspect = commands.add_parser('inspect', help='list declared result fields and source hashes')
    inspect.add_argument('case', type=Path)
    write = commands.add_parser('finalize', help='validate a populated payload and atomically write result.json')
    write.add_argument('case', type=Path)
    write.add_argument('payload', type=Path)
    write.add_argument('output', type=Path)
    args = parser.parse_args()
    try:
        case_path = args.case.resolve()
        case = read_json(case_path)
        if args.command == 'inspect':
            fields, required = contract_fields(case['output_contract'])
            report = {'case_id': case['case_id'], 'fields': list(fields), 'required': required,
                      'output_contract': case['output_contract'], 'source_inventory': inventory(case_path.parent)}
            print(json.dumps(report, ensure_ascii=True, indent=2))
        else:
            output = args.output.resolve()
            if output / 'result.json' in {case_path, args.payload.resolve()}:
                raise ValueError('result would overwrite an input')
            finalize(case, read_json(args.payload), output)
    except (ValueError, TypeError, KeyError, AttributeError, OSError) as exc:
        print(f'Case result failed: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
