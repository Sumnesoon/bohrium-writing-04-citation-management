# Numbered citation workflow

This synthetic example demonstrates the interface. Its sources and results are illustrative.

Save this manuscript body as `draft.md` in UTF-8. Exclude the existing bibliography from the working copy and preserve it separately as evidence.

```text
结果见原文[7]。补充结论。
```

Save the reviewed plan as `plan.json`.

```json
{
  "heading": "## 参考文献",
  "references": {
    "item-a": {"entry": "示例甲. 示例论文一. 2024.", "source": "library.json#item-a"},
    "item-b": {"entry": "示例乙. 示例论文二. 2025.", "source": "library.json#item-b"}
  },
  "aliases": {"import-a": {"target": "item-a", "basis": "示例库中题名、作者及 DOI 核对一致"}},
  "edits": [
    {"start": 5, "end": 8, "old": "[7]", "location": "正文第1段第1句",
     "citations": [{"id": "import-a", "pinpoint": "第2页表1", "basis": "表中直接给出该结果"}]},
    {"start": 13, "end": 13, "old": "", "location": "正文第1段第2句",
     "citations": [{"id": "item-b", "pinpoint": "第3节", "basis": "第3节报告该结论"}]}
  ]
}
```

From the installed skill directory, run the helper with Python 3.9 or newer. It uses only the standard library and requires no network access.

```bash
python3 scripts/apply_citations.py draft.md plan.json output
```

The illustrative `output/manuscript.md` begins with `结果见原文[1]。补充结论[2]。` and ends with entries `[1]` and `[2]` in that order. `output/references.md` contains the same entries. `output/citation-audit.json` records original spans, replacements, source pointers, support rationales, resolved IDs, alias decisions and uncited reference IDs. Include the applicable results in the case's `result.json`.

## Plan conventions

- Offsets are zero-based, start-inclusive and end-exclusive, counted in Unicode code points after decoding UTF-8 (optional BOM) and converting line endings to LF. Read with Python `Path.read_text(encoding='utf-8-sig')` to obtain the exact string used by the CLI. Keep `old` as an exact guard against draft drift. A zero-width edit inserts a citation. An empty citation list with nonempty `old` and a `reason` deletes a marker. Optional `prefix` and `suffix` add whitespace or punctuation around a new marker.
- Put all in-scope numeric citation markers in the plan. For reviewed bracketed numbers that belong to equations, tables or other content, use `non_citation_offsets` with stringified offsets and reasons. If an exceptional draft requires `require_full_numeric_coverage: false`, audit citation coverage yourself. This scan recognizes ASCII bracketed numbers, comma or semicolon lists and hyphen or dash ranges. Review superscripts, other delimiters and captions separately.
- Format `entry` as one line of target-style text without its number. The helper assigns numbers in first-appearance order and emits simple bracketed comma-separated lists. Confirm target punctuation and style, including compression or superscripts when required. Aliases require explicit decisions. Bibliographic identity and claim support are reviewed before calling the script.
- Invalid offsets, stale text, unresolved IDs and unreviewed bracketed markers stop the run with exit code 2. Correct the plan against the actual working copy. Compare with the original before accepting the output and confirm the bibliography and audit refer to the same numbered sources.
