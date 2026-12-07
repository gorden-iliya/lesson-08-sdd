# NovaOps Knowledge Base RAG

A retrieval pipeline over NovaOps' employee handbook and manager playbook that narrows search by chunk metadata, reranks what survives, and is measured against a baseline with no Subject/date filter and no rerank (access by Reader role is always applied).

## Language

### Corpus

**Document**:
One markdown file in `data/` — a single handbook or playbook page, headed by its Frontmatter.
_Avoid_: File, page, article

**Frontmatter**:
The `---`-delimited block at the top of a Document (`last_updated`, `corpus`, `audience`); every field of it is copied onto each of the Document's Chunks.
_Avoid_: Header, doc metadata

**Corpus**:
Which collection a Document belongs to — `handbook` or `manager_playbook`.
_Avoid_: Source, collection

**Chunk**:
A fixed-size, overlapping word window of a Document; the unit that is embedded, tagged, stored, retrieved and reranked.
_Avoid_: Passage, section, segment

### Access

**Doc audience**:
Who a Document is written for — `all` (visible to every Reader role) or `manager` (visible to managers only).
_Avoid_: Visibility, permission, role

**Reader role**:
Who is asking a question — `employee` (sees only `all` Chunks) or `manager` (sees `all` and `manager` Chunks).
_Avoid_: Audience (reserved for Documents), user type

### Subjects

**Subject vocabulary**:
The closed list of nine Subjects: `pay_and_benefits`, `time_off_and_leave`, `severance_and_termination`, `hiring_and_onboarding`, `careers_titles_and_promotions`, `performance_and_feedback`, `managing_people`, `devices_security_and_systems`, `company_culture_and_norms`.
_Avoid_: Taxonomy, categories, tags list

**Subject**:
One topic label from the Subject vocabulary, assigned to a whole Document and carried on each of its Chunks.
_Avoid_: Tag, topic, category, label

### Retrieval

**Query**:
A question plus its caller-given scope: a required Reader role and an optional Last-updated cutoff. Subjects are never caller-given.
_Avoid_: Request, search, prompt

**Planner**:
The step that reads a Query's question and chooses which Subjects to search within. Choosing none means "don't narrow by Subject", not "out of scope".
_Avoid_: Router, classifier, query analyzer

**Last updated**:
The date a Document was last revised, carried on each of its Chunks so a Query can be limited to content updated on or after a given date.
_Avoid_: Modified date, timestamp

**Candidate pool**:
The Chunks returned by the first-stage vector search, before reranking (10 of them).
_Avoid_: Shortlist, hits

**Rerank**:
A single pass that scores each Chunk in the Candidate pool 0.0–1.0 for semantic fit to the question and keeps the best (up to 3, at most 2 from any one Document) as the final context. No retries, no query rewriting.
_Avoid_: Re-sort, re-retrieve

### Evaluation

**Eval arm**:
One pipeline configuration scored over the question set: Baseline, Filter, Rerank, or Filter + Rerank.
_Avoid_: Variant, mode, experiment

**Baseline**:
The Eval arm with no Subject or date filter and no Rerank — plain vector top-k at the question's own Reader role (access is applied in every arm).
_Avoid_: Control, vanilla

**Refusal**:
An answer stating the Documents don't contain what the Query asks; reported as `refused = true` with a fixed "not found in the docs" notice.
_Avoid_: Fallback, no-answer, error
