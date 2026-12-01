# Source reconciliation and format conversion

Build two linked records. The reference ledger identifies a work and the claimed edition. The claim ledger records which passage of that edition supports the manuscript and at what scope. Use the task's requested schema where provided.

| Decision | Minimum audit evidence |
| --- | --- |
| Insert or move | Manuscript location, supported clause, stable source ID, pinpoint, reason |
| Merge | Incoming IDs, retained ID, identifier or explicit version link, conflicts and chosen field provenance |
| Renumber | Old marker, new marker, stable IDs, reading-order position |
| Format | Raw and displayed fields, target style version, type, suppressed or unavailable fields |
| Flag | Affected claim or record, evidence inspected, unresolved detail, what would resolve it |

For repeated DOI spellings, compare normalized identifiers and confirm author/title/edition against the source record. Treat shared first author and year as weak signals. Use the publisher's “published as” link or a documented repository version link for preprint pairs. An article number stays an article number even when a source export stores it in a page field. Retain original author order and punctuation in the source ledger. For unavailable full text, only attribute claims explicitly visible in the available abstract or excerpts, and state the access constraint. Attribute negative or qualified findings with their original strength.

For BibTeX/RIS conversion, prefer the installed parser or citation processor. Preserve protected capitalization, corporate authors, expanded author arrays and non-ASCII names. Test reimport and compare the identifier, author order, year, type, venue, volume/issue, and pages or article number against canonical records. Keep import keys and citation keys as aliases when an editable manuscript depends on them. For APA author–date, disambiguate using the actual style rules, applying suffixes in both text and bibliography. For numbered output, check citations in captions, notes and appendices in the reading order specified by the case. Use authoritative style instructions or a supplied CSL file for exact typography.

As a final cross-check, derive three counts from the artifacts: reviewed manuscript citation locations, missing bibliography links, and reference rows after merging. Report unresolved items separately. Cite the files or audit records from which the counts were derived. A local check is evidence of the implemented transformation, while the official baseline and case scores come from the platform.
