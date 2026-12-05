# BioDetective 2.0 — Phase 1 audit and roadmap

**Audit date:** 4 December 2026  
**Projects reviewed:** [BioDetective](https://github.com/BELUGA-LIVE/biodetective), [DrugForge](https://github.com/BELUGA-LIVE/drugforge)  
**Public deployments:** [BioDetective](https://biodetective-west.onrender.com), [DrugForge](https://drugforge.onrender.com)

## Executive summary

The existing applications already provide a usable foundation. BioDetective is a FastAPI research assistant with Gemini/Groq routing, claim decomposition, literature retrieval from Europe PMC/PubMed, OpenAlex and Crossref, source-linked evidence cards, provisional verdict categories and an explicitly uncalibrated pilot BES. DrugForge is a separate Flask/RDKit compound workspace with PubChem and ChEMBL lookups and an optional Deep-PK ADMET request.

The projects are now connected through a BioDetective DrugForge workspace. Compound lookup, RDKit descriptors and user-triggered ChEMBL assay retrieval work through the BioDetective server. A conference page at /conference-demo presents a prepared, source-linked aspirin evidence example without calling an AI provider.

The work preserves the existing products. It does not claim that the full BioDetective 2.0 blueprint or every proposed drug-discovery workflow is finished.

## Existing architecture and reusable components

| Area | Current implementation | Reuse decision |
| --- | --- | --- |
| BioDetective web app | FastAPI routes in biodetective/webapp.py; browser UI in biodetective/templates and biodetective/static | Keep the working UI and public routes |
| AI providers | Gemini models with a Groq fallback in biodetective/cloud_ai.py and biodetective/groq_ai.py | Keep the provider boundary; Gemini model fallbacks now run before Groq |
| Claim research | Claim decomposition, evidence extraction, cautious verdicts and pilot BES in biodetective/cloud_pipeline.py | Keep as a screening workflow; do not present its verdict or score as scientific truth |
| Literature retrieval | Europe PMC/PubMed, OpenAlex and Crossref in biodetective/web_research.py; deterministic relevance ranking, deduplication and 10-minute in-memory cache | Extend the current retriever before adding a vector database |
| DrugForge service | Flask/RDKit app.py; PubChem and ChEMBL API calls; optional separate Deep-PK request | Preserve the standalone service; consume only supported endpoints through the BioDetective adapter |
| Integrated drug workspace | biodetective/drugforge_api.py and the DrugForge page/browser assets | Keep the focused lookup-and-evidence bridge; full-service ADMET stays a deliberate separate action |
| Client history | Chat history and compound shortlist live in each visitor's browser | No server-side account or shared research database exists |
| Hosting | Both applications are separate free Render web services linked to GitHub main | Keep the existing hosts for now; expect free-service cold starts |
| API request limits | BioDetective applies per-route, per-IP process-local limits to chat, investigation, transcription, and DrugForge proxy POST routes | Use a shared store if scaling across processes or regions |

The DrugForge repository has no test suite at the time of this audit. Its README documents an in-memory per-IP limiter, local-browser shortlists, optional Deep-PK submissions, and that its conformer is not a docking result. The repository exposes analyze, compound search, assay lookup, and ADMET routes; no docking endpoint was found.

## Changes merged during this work

1. Added more cautious claim verdict labels and made the pilot BES denominator visible.
2. Added short-lived literature caching and health counters.
3. Added the integrated BioDetective–DrugForge workspace, with PubChem/ChEMBL compound records, RDKit descriptors, a separate assay lookup action, and a draft-to-chat action that does not auto-send.
4. Fixed the integrated DrugForge proxy's upstream 403 and added one bounded retry for transient lookup failures.
5. Added the quota-free conference evidence snapshot at /conference-demo, with two linked PubMed primary research records and explicit study limitations.
6. Changed routing so Gemini fallback models are tried before Groq; safety refusals are not sent to a second provider. The response names the provider/model used.
7. Added process-local successful-call counts, average response latency and provider-reported token totals to /api/health. No prompt, key, IP, or request history is stored in these metrics.
8. Aligned the first-use browser model, server default and Render Blueprint on Gemini 3.5 Flash. Gemini 3.8 Flash remains selectable in Settings.
9. Added deterministic citation-number validation to `/api/investigate`: synthesis references must map to retrieved records, and per-record evidence text may cite only its own source. The response exposes a citation audit and the report states that number validation does not verify semantic support. Added regression tests.
10. Exposed source-indexed publication-type labels separately from model-proposed study context in evidence cards. The UI keeps generic source labels intact and shows when a type is not indexed; model-proposed design, model, intervention, directness, and limitations are in a verification-labeled expandable section.
11. Added per-IP limits to the five public API POST routes. Limits return HTTP 429 with `Retry-After`; process-local keyed digests expire within one hour, and the README documents shared-IP effects plus the need for a shared store when scaling.

## Live verification and test status

- The integrated aspirin lookup returned PubChem and ChEMBL records, RDKit descriptors and 20 ChEMBL assay records in the public browser.
- The literature-question button returned to BioDetective with a draft question; it did not send an AI request.
- The offline conference page loaded from the public site and clearly identifies itself as a prepared snapshot, not a live model verdict.
- Both BioDetective Render services deployed the latest GitHub main commit and expose /api/health.
- The API rate-limit change was deployed to both BioDetective regions; the 429 thresholds were not exercised in this deployment check.
- Baseline: nineteen BioDetective unit tests passed in the project Python environment. After the citation-reference change, ten focused scientific-verdict/citation tests pass in an isolated no-provider Python 3.14 run; the full project suite has not yet been rerun after this change.
- Three focused literature metadata tests pass, including explicit type-label cases and merged-record propagation; Node syntax check passes for the updated evidence-card renderer.
- No Gemini or Groq completion request was made for the current rollout check. Live health confirms Gemini is configured in both regions; Groq fallback is configured only on biodetective-west and not on biodetective-c8im. Configured keys do not verify quota or guarantee an answer. Model capacity still requires a user-initiated, low-cost rehearsal query.
- Render's free web services can sleep when idle. The first request after sleep can be slow. The two services have independent process-local cache and metrics.

## Known limits against the BioDetective 2.0 blueprint

| Blueprint item | Current state | Safe next step |
| --- | --- | --- |
| Semantic literature search / embeddings / FAISS | Not implemented; current retrieval is keyword and metadata based | Benchmark a small local embedding experiment against the existing ranker before adding dependencies or hosted vector infrastructure |
| Indian institutional sources | Not integrated | Add only sources with stable, documented search access and clear record identifiers; measure coverage before claiming local-context breadth |
| Publication-type separation | Source-indexed types are explicitly labeled as Preprint, Review, Clinical trial, or Research article only when the index says so; generic values and missing types remain explicit. Model-proposed study context is shown separately and must be checked against the paper | Continue evaluating model classifications on reviewed examples; do not infer study quality from publication type |
| Citation and evidence verification | Numeric citations are constrained to the retrieved source list and per-record evidence text cannot cite another record; semantic support is still unverified. Abstracts remain incomplete and classifications can be wrong | Add source-to-sentence support checks and expert review before any stronger verdict language |
| Green intelligence | Literature cache and provider-reported token/latency counters exist; metrics are in-memory and per process | Keep counts descriptive. Do not publish energy/water savings until providers supply attributable infrastructure data |
| Drug discovery | Integrated search, descriptors and optional assay records; Deep-PK stays in standalone DrugForge | Keep predictions visibly separate from measured assays; any future ADMET or docking integration needs its own validation |
| Conference reliability | Health endpoint, bounded upstream retry, provider fallback and prepared offline demo exist | Rehearse both public URLs before the event; record cold-start and live-key behavior without representing one query as a benchmark |
| Scientific benchmark | No expert-reviewed comparison dataset or ChatGPT/Gemini benchmark exists | Build a source-cited claim set, get domain-expert labels, freeze the rubric, then report measured results and uncertainty |

## Prioritized file-by-file plan

### Priority 1 — Evidence quality

- **biodetective/web_research.py:** retain current source adapters, ranking, deduplication and cache; source-indexed publication types are now normalized conservatively and displayed separately from model-proposed study design. Stable Indian institutional sources remain to be identified and measured.
- **biodetective/cloud_pipeline.py:** keep proposition-level support/contradiction/insufficient labels and context fields; tighten citations so each generated finding maps to an article record and relevant supplied abstract.
- **docs/BIODETECTIVE_SCIENTIFIC_SPEC.md:** version changes to the classification rubric and explicitly record what the system cannot infer from abstracts.
- **tests/:** add fixture-based cases for missing abstracts, wrong identifiers, review/preprint types, contradictory findings, and citations outside the returned record set.

### Priority 2 — Conference operations

- **biodetective/usage_metrics.py:** keep privacy-preserving process counters; later export aggregate snapshots only if a durable store and retention policy are intentionally selected.
- **biodetective/rate_limits.py:** current route limits are process-local and per IP; use a shared store before adding workers or regions.
- **biodetective/webapp.py:** keep health checks operational and avoid exposing provider secrets. Run a short user-approved provider rehearsal before the conference; no automatic quota-consuming preflight is possible.
- **DrugForge app.py:** add endpoint tests and monitor public-data service failures before changing the API contract.
- **Render services:** keep free hosting for the demo, disclose cold starts, and have the offline demo ready as the no-quota fallback.

### Priority 3 — Broader platform

- Add semantic retrieval only after measuring it against the current lexical ranker.
- Add India-focused research catalogs only after confirming stable public APIs and provenance.
- Build an expert-reviewed claim benchmark before comparing BioDetective with commercial assistants.
- Integrate Deep-PK only as an explicit, separately labeled external prediction. Do not describe RDKit descriptors or ChEMBL assay values as docking, safety, efficacy, or clinical evidence.

## Guardrails

- Accuracy before speed or presentation.
- A retrieved paper is a candidate until its study context and finding are checked.
- A BES is an uncalibrated share among retrieved classified records, not a probability.
- No claimed benchmark superiority, energy savings, water savings, or expert review without corresponding evidence.
- No AI request is made by the conference snapshot or by the DrugForge lookup workflow.
