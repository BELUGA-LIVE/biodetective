# BioDetective AI

**Evidence-grounded causal intelligence for biological claims.**

## Public service

The public BioDetective service runs from Oregon at https://biodetective-west.onrender.com. Page requests sent to the former Singapore URL redirect to Oregon, and API requests from already-open Singapore tabs are proxied server-to-server to Oregon; `/api/health` remains local for Render monitoring. Reload an older tab to continue directly on Oregon. The Singapore service's outbound network location is rejected by Google Gemini, so Oregon handles public AI queries.

BioDetective is a Python web application for asking biology questions and investigating biological claims in a clean, ChatGPT-inspired research workspace. Gemini handles language generation and voice transcription. Chat and claim searches retrieve candidate papers from Europe PMC / PubMed, OpenAlex, and Crossref.

The claim workflow is:

> Claim → entities and relationships → competing hypotheses → literature retrieval → evidence cards → pilot BES → weakest link → next validation

## Run the web app

Use Python 3.10 or newer. Create a Gemini API key in [Google AI Studio](https://aistudio.google.com/app/apikey), then store it in the ignored `.env.local` file. The server keeps the key private and never sends it to the browser.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

`python` must point to Python 3.10 or newer. Starting the app opens [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser. The server listens on the local computer by default. Internet access is required for AI responses, speech transcription, scholarly search, and literature retrieval. A saved key does not guarantee quota or model access; the app displays Gemini usage-limit and access errors from the project.

Add the following to `.env.local` and replace the blank key value with the key from AI Studio:

```dotenv
GEMINI_API_KEY=your-key-here
GEMINI_MODEL=gemini-3.8-flash
```

Keep `.env.local` private and out of source control. BioDetective now defaults to Gemini 3.8 Flash; supported alternatives are available in Settings. Google applies changing rate and usage quotas to each model; a configured key does not guarantee capacity. Google AI Studio's free tier may use prompts, files, and audio sent to the model to improve products. Do not submit confidential or unpublished material on that tier. Paid projects can incur model charges. Check the current [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing) and [API terms](https://ai.google.dev/gemini-api/terms) before selecting a project. The app settings let you select Gemini 3.8 Flash, Gemini 3.6 Flash, Gemini 3.5 Flash-Lite, or Gemini 3.1 Flash-Lite, choose reasoning depth and chat response style, enable or disable scholarly source search in chat, and save personal instructions. These preferences stay in browser storage. The optional `GEMINI_MODEL` environment setting controls the default model.

## Drug discovery workspace

The sidebar opens BioDetective's integrated DrugForge workspace. It proxies compound lookups to the existing [DrugForge](https://drugforge.onrender.com/) service, which retrieves public records from PubChem and ChEMBL and may return basic RDKit molecular descriptors and a generated conformer. ChEMBL assay records can be loaded by an explicit click. A separate button drafts a literature question in BioDetective; it never sends that question automatically. Advanced DrugForge tools remain available in the full service.

Compound search terms and ChEMBL record identifiers are sent from the BioDetective server to DrugForge and the public databases it contacts. Compound lookup and assay retrieval do not call Gemini or Groq. The optional Deep-PK ADMET workflow is not triggered by this integrated page; it remains an explicit action in the full DrugForge service. Set `DRUGFORGE_URL` only when deploying against a different HTTPS DrugForge service; the public service URL is the default.

## What it does

- Chat about biology with scholarly literature retrieval and source links.
- Investigate causal claims by decomposing the claim and proposing competing hypotheses.
- Retrieve candidate publications across Europe PMC / PubMed, OpenAlex, and Crossref.
- Extract source-linked support, contradiction, study design, model, intervention, and limitations from available abstracts.
- Show relationship-level evidence, a weakest link, uncertainty, and a suggested next validation.
- Calculate a transparent, uncalibrated pilot Biological Evidence Score (BES).
- Attach PDF, DOCX, TXT, Markdown, and CSV files for text review.
- Record a voice question in a supported browser, transcribe it online, and place the text in the composer for review.
- Switch between light and dark appearance. Chat history is stored in this browser.

## Privacy and scientific limits

Messages, extracted text from attached documents, and microphone recordings selected for transcription are sent to Gemini for processing. On Google's no-cost API tier, submitted content may be used to improve Google products; avoid confidential or unpublished material. File contents and audio recordings are not stored by BioDetective. Public literature search terms are sent to the named scholarly services. Conversation history stays in browser local storage. The API limiter briefly keeps a process-random keyed digest derived from the client IP in memory to enforce its published limits; it expires with the hourly window or process restart.

Search coverage is not exhaustive. Retrieved records are candidates, not proof. Automated classifications can misread abstracts and require expert review. BES is an uncalibrated weighted share among retrieved classified records; it is not a truth probability or a validated scientific measure. BioDetective does not replace expert judgment or provide clinical advice. See the [scientific specification](docs/BIODETECTIVE_SCIENTIFIC_SPEC.md).

## Operations and resource transparency

`GET /api/health` includes process-local successful request counts by provider, average response latency, and token counts only when the provider reports them. These aggregate counters do not store prompts, API keys, visitor identities, or individual request histories. They reset when a service process restarts and remain separate for each Render service instance.

Anonymous POST requests have per-IP limits: `/api/chat` allows 12 per minute and 60 per hour; `/api/investigate` 6 per minute and 30 per hour; `/api/transcribe` 3 per minute and 30 per hour; `/api/drugforge/search` 20 per minute and 200 per hour; and `/api/drugforge/activities` 10 per minute and 100 per hour. A rejected request returns HTTP 429 with `Retry-After`; BioDetective explains when its own request limit blocked a call before the AI provider was reached. People sharing a public IP share these limits. The limiter holds a process-random keyed digest of the IP in memory for up to one hour; it does not log raw IPs. Counters reset on process restart and are separate across workers and Render regions, so this is burst and accidental-abuse protection rather than distributed enforcement. A shared store such as Redis is needed before scaling across multiple processes or regions. If Gemini returns `User location is not supported for the API use`, Google has rejected the request under a regional access check; changing models will not resolve it. Continue with the Oregon instance at https://biodetective-west.onrender.com while the primary service's outbound location is reviewed.

Infrastructure energy and water estimates are intentionally unavailable until the hosting and model providers supply documented, attributable data; BioDetective does not infer those figures from token counts.

The `/conference-demo` page is a prepared, source-linked evidence snapshot. It makes no AI call and does not represent a live literature search or generated scientific verdict; use its Download offline copy button to save a standalone page. Investigation cards show abstract passages that were text-matched, but do not claim semantic support verification. See [measurement, benchmarking, and conference readiness](docs/BIODetective_2.0_CLAIMS_AND_EVALUATION.md) and the [benchmark annotation template](docs/benchmark/README.md) for evaluation limits and next steps.

## Architecture

- Python 3 + FastAPI serves the application and keeps the API key server-side.
- Google Gemini API powers biology chat, structured claim analysis, evidence extraction, and voice transcription.
- Europe PMC / PubMed, OpenAlex, and Crossref provide biomedical publication records and abstracts.
- Browser JavaScript handles chat history, theme switching, attachments, and microphone capture.

BioDetective is an application and research workflow built around hosted AI models; it does not claim to train a foundation model from scratch. The old Windows desktop entry point is no longer used by `main.py`.


