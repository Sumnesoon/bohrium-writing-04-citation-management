"""Apply reviewed citation edits to UTF-8 Markdown or plain text."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from urllib.parse import unquote


def locate_edit(manuscript, edit):
    anchor = edit.get('anchor')
    if anchor is None:
        return edit
    if not isinstance(anchor, str) or not anchor or 'start' in edit or 'end' in edit:
        raise ValueError('use either absolute offsets or a nonempty anchor with relative offsets')
    offset = manuscript.find(anchor)
    if offset < 0 or manuscript.find(anchor, offset + 1) >= 0:
        raise ValueError(f'anchor is absent or ambiguous at {edit["location"]}')
    start, end = edit['anchor_start'], edit['anchor_end']
    if type(start) is not int or type(end) is not int or not 0 <= start <= end <= len(anchor):
        raise ValueError(f'invalid anchor offsets at {edit["location"]}')
    return dict(edit, start=offset + start, end=offset + end)


def format_marker(numbers, style, compress):
    ordered = sorted(numbers)
    runs = []
    for number in ordered:
        if runs and runs[-1][-1] + 1 == number:
            runs[-1].append(number)
        else:
            runs.append([number])
    parts = []
    for run in runs:
        if compress and len(run) >= 3:
            parts.append(f'{run[0]}–{run[-1]}')
        else:
            parts.extend(map(str, run))
    opening, closing = {'brackets': ('[', ']'), 'parentheses': ('(', ')'),
                        'superscript': ('<sup>', '</sup>')}[style]
    return opening + ', '.join(parts) + closing


def reconcile(manuscript, plan):
    references = plan['references']
    aliases = plan.get('aliases', {})
    style = plan.get('marker_style', 'brackets')
    if style not in ('brackets', 'parentheses', 'superscript'):
        raise ValueError(f'unknown marker style: {style}')
    for alias, decision in aliases.items():
        if alias in references or decision['target'] not in references or not decision['basis'].strip():
            raise ValueError(f'invalid alias decision: {alias}')
    dois = {}
    for key, record in references.items():
        for field in ('entry', 'source'):
            value = record[field]
            if not value.strip() or len(value.splitlines()) != 1:
                raise ValueError(f'invalid {field} for {key}')
        doi = record.get('doi')
        if doi:
            doi = re.sub(r'^(?:doi:\s*|https?://(?:dx\.)?doi\.org/)', '', unquote(doi.strip()), flags=re.I)
            if re.fullmatch(r'10\.\d{4,9}/\S+', doi):
                dois.setdefault(doi.casefold(), []).append(key)

    numbers = {}
    changes = []
    pieces = []
    previous_end = 0
    previous_start = -1
    edits = [locate_edit(manuscript, edit) for edit in plan['edits']]
    for edit in sorted(edits, key=lambda item: item['start']):
        start, end = edit['start'], edit['end']
        if type(start) is not int or type(end) is not int:
            raise ValueError('citation offsets must be integers')
        if not previous_end <= start <= end <= len(manuscript) or start == previous_start:
            raise ValueError(f'overlapping, ambiguous or out-of-bounds edit at {start}')
        original = manuscript[start:end]
        if original != edit['old'] or not edit['location'].strip():
            raise ValueError(f'original text or location mismatch at offset {start}')

        cited_numbers = set()
        evidence = []
        for citation in edit['citations']:
            raw_key = citation['id']
            key = aliases.get(raw_key, {}).get('target', raw_key)
            if key not in references or not citation['pinpoint'].strip() or not citation['basis'].strip():
                raise ValueError(f'unresolved source or missing support detail at {start}: {raw_key}')
            number = numbers.setdefault(key, len(numbers) + 1)
            cited_numbers.add(number)
            evidence.append(dict(citation, canonical_id=key, number=number, source=references[key]['source']))
        if cited_numbers:
            marker = format_marker(cited_numbers, style, plan.get('compress_ranges', False))
            replacement = edit.get('prefix', '') + marker + edit.get('suffix', '')
        else:
            if not original or not edit.get('reason', '').strip():
                raise ValueError(f'citation deletion requires old text and a reason at {start}')
            replacement = ''
        pieces.extend((manuscript[previous_end:start], replacement))
        changes.append(dict(location=edit['location'], start=start, end=end, old=original,
                            new=replacement, evidence=evidence, reason=edit.get('reason')))
        previous_start, previous_end = start, end
    pieces.append(manuscript[previous_end:])

    if plan.get('require_full_numeric_coverage', True):
        # Conservative audit for legacy bracketed numerical markers outside reviewed spans.
        pattern = r'\[\s*[0-9]+(?:\s*[,;–—-]\s*[0-9]+)*\s*\]'
        remaining = [match.start() for match in re.finditer(pattern, manuscript)
                     if not any(item['start'] <= match.start() and match.end() <= item['end']
                                for item in changes)]
        ignored = plan.get('non_citation_offsets', {})
        unchecked = [offset for offset in remaining if not ignored.get(str(offset), '').strip()]
        if unchecked:
            raise ValueError(f'unreviewed bracketed numbers at offsets {unchecked}')

    bibliography = [f'[{number}] {references[key]["entry"]}' for key, number in numbers.items()]
    audit = {
        'normalized_manuscript_sha256': hashlib.sha256(manuscript.encode('utf-8')).hexdigest(),
        'changes': changes,
        'aliases': aliases,
        'bibliography': [dict(references[key], id=key, number=number) for key, number in numbers.items()],
        'uncited_ids': [key for key in references if key not in numbers],
        'duplicate_doi_candidates': {doi: ids for doi, ids in dois.items() if len(ids) > 1},
    }
    return ''.join(pieces), '\n'.join(bibliography), audit


def run(manuscript_path, plan_path, output):
    manuscript = manuscript_path.read_text(encoding='utf-8-sig')
    plan = json.loads(plan_path.read_text(encoding='utf-8-sig'))
    body, bibliography, audit = reconcile(manuscript, plan)
    names = ('manuscript.md', 'references.md', 'citation-audit.json')
    destinations = [output / name for name in names]
    if any(path.resolve() in {manuscript_path.resolve(), plan_path.resolve()} for path in destinations):
        raise ValueError('output would overwrite an input')
    output.mkdir(parents=True, exist_ok=True)
    heading = plan.get('heading', '## References')
    references_text = bibliography + '\n' if bibliography else ''
    contents = [body + ('\n\n' + heading + '\n\n' + references_text if bibliography else ''),
                references_text, json.dumps(audit, ensure_ascii=False, indent=2) + '\n']
    with TemporaryDirectory(dir=output) as temporary:
        staged = [Path(temporary) / name for name in names]
        for path, content in zip(staged, contents):
            with path.open('w', encoding='utf-8', newline='\n') as stream:
                stream.write(content)
        for source, destination in zip(staged, destinations):
            source.replace(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manuscript', type=Path)
    parser.add_argument('plan', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    try:
        run(args.manuscript, args.plan, args.output)
    except (OSError, UnicodeError, ValueError, TypeError, KeyError, AttributeError) as exc:
        print(f'Citation plan failed: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
