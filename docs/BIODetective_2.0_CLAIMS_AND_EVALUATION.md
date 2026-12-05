# BioDetective 2.0: claims, evaluation, and conference readiness

**Status:** planning and implementation note, 5 December 2026. Proposed evaluation targets below are not benchmark results.

## What BioDetective can responsibly claim today

BioDetective is a biology-focused research workflow built around a general AI provider. It can decompose a claim, search literature indexes, organize retrieved records into source-linked evidence, and show selected catalog metadata. The value is the structured literature workflow and traceability around a model response; it is not a new biology foundation model.

The deployed work already includes deterministic checks that cited reference numbers exist in the retrieved list, evidence cards that stay attached to their linked record, source-indexed publication-type labels, and separate labeling for model-proposed study context. Evidence cards now also request a short passage from the abstract, verify that the text appears there, and downgrade the record to insufficient if the passage cannot be matched. The synthesis is withheld if any non-insufficient proposed classification lacks a matched passage. These safeguards reduce specific citation and quotation errors. They still do not prove that the passage supports the claim, that retrieval is complete, or that the scientific interpretation is correct.

**Do not claim that BioDetective never makes mistakes, produces perfect answers, or is more accurate than every general model.** Search coverage is incomplete, abstracts can omit methods and caveats, automated study classifications can be wrong, and the pilot BES is uncalibrated. BioDetective is a research aid, not a replacement for expert judgment or clinical advice.

## How to position it against general AI assistants

A defensible positioning is: **“BioDetective is designed for biology questions that need a traceable path from claim to scholarly evidence.”** General assistants can also answer biology questions and may have browsing, tools, or strong reasoning. BioDetective should compete on a focused workflow: source discovery, record-level evidence organization, publication-type context, citation hygiene, and explicit limits. Whether that workflow improves answer quality must be measured.

| Dimension | General-purpose assistant | BioDetective today | How to compare fairly |
| --- | --- | --- | --- |
| Biology breadth | Broad across many subjects | Focused biology research workflow | Use the same biology task set; report task categories separately |
| Literature retrieval | Depends on model, product tier, tools, and settings | Searches configured scholarly indexes and ranks/deduplicates records | Freeze access date and retrieval settings; record which sources each system can access |
| Evidence traceability | Varies by product and query | Source-linked records and evidence cards | Review whether each citation exists and supports the specific statement |
| Scientific interpretation | Can be strong, but can also overstate | AI-assisted interpretation with explicit review limits | Have blinded biology reviewers score claim accuracy, support, uncertainty, and omissions |
| Reliability and speed | Changes with model, service, and load | Uses provider fallback and per-route limits; availability still depends on upstream services and host | Run repeated calls; report latency distribution, timeouts, errors, and provider fallbacks |
| Energy and water | Provider and workload data are often not exposed per answer | Current app does not measure energy or water per answer | Compare with attributable infrastructure data; do not infer energy or water from token count alone |

We have **not** completed a head-to-head benchmark. Until one is reviewed, the accurate pitch is about BioDetective’s workflow and auditability, not a numerical accuracy advantage.

## Benchmark plan before claiming “better”

Create a frozen pilot set of 100 biology research tasks, with 20 tasks in each group: factual biology, mechanism, conflicting findings, study-design/method interpretation, and claim verification. These are proposed sample sizes, not completed results. Include questions where the scientifically correct answer is “uncertain” or “evidence is insufficient.”

For each task, save the question, expected key points, minimum acceptable sources, known traps, and an answer rubric before running any system. Use two independent biology reviewers for the pilot where feasible, hide system names during scoring, and adjudicate disagreements. Preserve anonymized outputs and the model/provider version, prompt, retrieval settings, date, and time/token budget.

Run two tracks:

1. **Normal-use track:** compare each product as a researcher would ordinarily use it, documenting its available tools and settings.
2. **Controlled-source track:** provide the same dated source set to each system, so source access is not mistaken for model reasoning quality.

Score at least: claim-level factual correctness; proportion of factual claims supported by the cited paper; citation identity and relevance; unsupported assertions; uncertainty/abstention quality; major omissions; and inappropriate clinical or safety conclusions. Report per-category counts and uncertainty intervals, not one unqualified “accuracy” number. Publish representative successes and failures. Re-run the frozen set after meaningful changes.

For any superiority claim, require a predeclared rubric, enough reviewed cases to show a stable difference, and results that hold across the intended biology task categories. If BioDetective is better at source traceability but not factual accuracy, state that exact result.

## Energy and water claims

The current service reports provider-supplied token counts and timing, and the roadmap adds aggregate request/provider attempt telemetry. Those are efficiency indicators, not energy or water measurements. Fewer tokens or faster answers do not by themselves establish lower electricity use or cooling-water consumption.

A supportable comparison needs a declared system boundary and the same frozen workload for BioDetective and its comparators. Measure the BioDetective host separately from hosted model inference. For each request, collect app-host energy where the platform exposes it, provider-side inference energy where the provider supplies attributable data, request latency, tokens, cache hits, and expert-reviewed answer quality. Compare energy per reviewed correct answer, not just per request. For water, use provider/host infrastructure data with the relevant facility’s water-use effectiveness and electricity boundary; if a provider cannot attribute water to this workload, report “not available.”

Run repeated trials across a representative load, disclose hardware/provider, model and date, include failed/retried attempts, and show uncertainty. Do not convert token counts or generic data-center averages into a BioDetective water-savings figure. At present, BioDetective has **no measured energy or water savings claim**.

## Conference reliability plan

A perfect answer or zero server/model errors cannot be promised. The system currently has model-family fallback, an optional Groq fallback where configured, API rate limits, a health endpoint, and a prepared source-linked conference example that does not make an AI call. The example can now be downloaded as a standalone HTML page for offline viewing; its PubMed links still need connectivity. It remains a fixed snapshot, not a live search or live scientific verdict.

Before presenting:

1. Check `/api/health` for app health and provider configuration. A configured key is not proof of current quota, provider capacity, or a successful answer.
2. Warm the selected hosted service shortly before the session and rehearse one low-cost live query with the same setup and network you will use. Do not repeatedly retry if the provider returns a quota or capacity error.
3. Keep the prepared `/conference-demo` snapshot open as the fallback and download the standalone HTML copy. The downloaded page opens without the app service or an AI call; its PubMed links require internet access.
4. If a live request fails, show the prepared evidence snapshot and say it is a prepared example. Do not imply it is the live result for the judge’s query.
5. If the provider fallback changes the model, disclose the fallback notice shown with the answer. A fallback can improve availability but does not certify answer quality.

The public BioDetective instances use Render Free services. Render documents that a Free web service can spin down after 15 minutes without traffic and takes about one minute to start again; therefore, rehearse and warm the exact region you plan to use. A health request can wake the app but cannot validate model quota or scientific output ([Render Free instance limits](https://render.com/docs/free)).

## Measurement status and limitations

The public health endpoint’s operational counters are process-local and reset when an instance restarts. The new aggregate fields cover provider attempts (including failed attempts), successful generations, provider-reported tokens, and status/latency counts for fixed API routes. They intentionally store no question text, response text, IP address, paper title, or error message. Separate instances do not share totals, and health polling is not a durable analytics system.

Google’s Gemini API response documents `usageMetadata` as output-only request token metadata; the API does not provide an attributable energy or water measurement through that field ([Gemini GenerateContent response](https://ai.google.dev/api/generate-content)). The app will keep energy and water estimates unset until host/provider data and an agreed measurement method exist.

## Benchmark preparation

A blank [case template](benchmark/case_template.csv), [run metadata template](benchmark/run_template.csv), [anonymized review packet](benchmark/review_packet_template.csv), and [reviewer annotation template](benchmark/annotation_template.csv) are included. The benchmark is not populated or scored: its questions, reference key points, acceptable sources, and known traps still need biology-expert review. The scoring guide explains how to keep reviewer labels separate from system identity and how to report each dimension independently.

## Remaining work

- Use the annotation template in docs/benchmark to build and biology-expert review the frozen benchmark; run both comparison tracks and publish the results with uncertainty and failure examples.
- Improve semantic citation support checks and abstention behavior; numeric citation validation is not entailment verification.
- Rehearse a live query on the event’s selected region and download the static conference snapshot to a local device.
- Decide whether to add persistent, cross-instance observability after the evaluation needs and hosting budget are clear.
- Measure energy and water only if the hosting/model providers expose attributable data or the workload can be measured end to end.
