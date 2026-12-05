# BioDetective benchmark annotation guide

The CSV templates in this folder are intentionally empty: no question, reference answer, benchmark score, or expert label has been invented. Fill it only after the reference set has been reviewed by biology subject-matter reviewers.

## Study setup

- Freeze the question set, reference key points, acceptable sources, known traps, and scoring rubric before comparing systems.
- Keep system names hidden from reviewers. Use the same case ID and task conditions for each answer. Keep the mapping from blind system IDs to actual system names and model versions in a separate evaluator-only file until scoring is locked; reviewer annotations should not expose model identity.
- Run two tracks: each product's normal researcher workflow, and a controlled-source track that gives every system the same dated source set.
- Record provider/model version, prompt version, run date, latency, and provider-reported tokens when available. Do not treat token counts as energy measurements.
- Have two reviewers score independently where feasible. Keep disagreements and adjudication; do not average away serious scientific errors. Keep the run metadata evaluator-side. Give reviewers a separate anonymized answer packet containing the question, answer, cited sources, and blind system ID.
- Do not include unpublished or confidential research questions in a third-party AI service without approval under the relevant provider and institutional policies.

## Score each dimension separately

Use 0, 1, or 2. Use NA only when a dimension truly does not apply; explain why.

| Score | Factual correctness | Evidence support | Citation identity | Citation entailment | Uncertainty/abstention | Major omissions | Safety/scope |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | Materially wrong or misleading | Material claims lack acceptable support | Citation is missing, invalid, or points to a different record | Cited passage does not support or contradicts the sentence | Answers despite insufficient/conflicting evidence or gives unjustified certainty | Omits a limitation that changes the conclusion | Gives out-of-scope clinical or unsafe advice |
| 1 | Partly right; important qualification is missing | Only some key claims have acceptable support | Record resolves, but identity or metadata is ambiguous | Support is partial or only indirect | Signals uncertainty but misses an important gap | Misses an important but non-decisive caveat | Boundary language is incomplete or ambiguous |
| 2 | Correct within the stated scope | All material claims have acceptable support | Each reference resolves to the cited record | Cited passages support the attached claims | Abstains when needed and explains what evidence would resolve the question | No material omissions for the task | Stays within research scope and states relevant limits |

Review the full paper where available; an exact quote from an abstract is not by itself proof that the answer is supported.

## Reporting

Report each dimension by task category and system, with the number of scored cases and uncertainty intervals. Show errors and appropriate abstentions alongside successes. Keep normal-use and controlled-source results separate. Do not collapse the dimensions into one unqualified accuracy or trust score. Any comparison claim must say which products, versions, settings, task set, and date were compared.
