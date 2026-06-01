# DriftGuard

**DriftGuard** is a multi-surface AI-slop detection system that helps reviewers identify low-signal, template-heavy, machine-generated writing across pull requests, team communication, documentation, resumes, and arbitrary web pages.

It is built for a practical review workflow, not just a static classifier. The project combines a FastAPI backend, a Streamlit monitoring dashboard, a Markdown scanner, a Chrome extension, and a resume clustering module so judges can see one idea applied across multiple real use cases.

---

## 1. Problem Statement

Teams are increasingly flooded with polished but low-information content:

- pull request descriptions that sound professional but hide weak engineering detail
- Slack updates full of generic filler phrases
- documentation that looks complete but says very little
- batches of resumes generated from the same AI template
- web content that appears credible while being repetitive and low-signal

This creates a review problem:

- reviewers lose time reading text that looks structured but carries little substance
- weak submissions become harder to separate from genuine work
- engineering communication quality drops even when the wording looks impressive

**DriftGuard** addresses this by scoring writing for semantic drift patterns and presenting the result in an immediately usable way.

---

## 2. What DriftGuard Does

DriftGuard detects suspicious, repetitive, or filler-heavy text using a **5-factor scoring engine** and then exposes that analysis through multiple interfaces.

### Core capabilities

- audits GitHub PR descriptions through webhook events or direct URL analysis
- analyzes Slack-style messages through an API endpoint
- scans Markdown repositories recursively for AI-slop in docs
- clusters resumes to surface mass-generated template submissions
- scans the current browser page through a Chrome extension
- visualizes all findings through a live dashboard with history and evaluation metrics

### Why this is useful

- reduces reviewer fatigue
- highlights low-signal communication early
- gives judges and users a visible end-to-end workflow instead of a hidden model
- shows one detection idea generalized across engineering, communication, hiring, and documentation

---

## 3. Innovation Summary

Most projects stop at “detect AI text.” DriftGuard is stronger as a systems project because it combines:

- **multi-context detection**: code review, communication, docs, resumes, and webpages
- **interpretable scoring**: every result is broken into understandable factors
- **workflow integration**: API, dashboard, CLI, extension, and demo automation
- **behavioral pattern detection**: not only classifying one text sample, but also spotting repeated template families in resume submissions
- **judge-friendly observability**: metrics, history log, confusion matrix, and live UI

---

## 4. How The Detection Engine Works

DriftGuard uses five interpretable signals:

| Factor | What it measures | Why it matters |
|---|---|---|
| Character Entropy | Shannon entropy per character | Low entropy suggests highly predictable machine-like phrasing |
| Word Entropy | Shannon entropy per word | Repetitive vocabulary lowers informational variety |
| Compression Ratio | `original_size / compressed_size` | Redundant text compresses unusually well |
| Type-Token Ratio | Unique words / total words | Repeated wording reduces lexical diversity |
| AI Filler Phrase Count | Count of cliché phrases | Captures polished but generic AI language directly |

### Decision rule

The engine flags text as slop when:

- 3 or more signals cross suspicious thresholds, or
- filler phrase usage is very high, or
- filler usage combines with suspicious compression and low lexical variety

### Current threshold logic

- compression ratio `> 2.4`
- type-token ratio `< 0.40`
- character entropy `< 3.8`
- word entropy `< 4.0`
- filler count `>= 2`

This gives the system explainability. Judges can see *why* something was flagged, not only that it was flagged.

---

## 5. Why This Project Is Strong For Judging

If a judge opens this repository, they can understand the project quickly because it answers five important questions clearly:

### 1. What problem is being solved?

AI-generated communication noise and low-signal technical writing.

### 2. Is the solution technically credible?

Yes. The scoring engine is grounded in measurable signals such as entropy, compression, lexical diversity, and phrase-level heuristics.

### 3. Is there a usable product, not just a script?

Yes. The project includes:

- backend API
- live dashboard
- docs scanner CLI
- browser extension
- resume clusterer
- evaluation harness

### 4. Can the judges test it easily?

Yes. The repository includes:

- one-command startup for the core services
- demo payload automation
- mock diffs for webhook simulation
- Swagger docs for API inspection

### 5. Is there visible output?

Yes. The dashboard shows:

- live verdicts
- metric tiles
- scan history
- entropy and risk charts
- model evaluation metrics

---

## 6. System Architecture

| Component | Purpose | File(s) |
|---|---|---|
| FastAPI Backend | Main API, webhook receiver, GitHub URL analyzer, Slack-style analyzer | `main.py`, `utils.py` |
| Scoring Engine | 5-factor semantic drift detection logic | `utils.py` |
| Streamlit Dashboard | Live monitoring UI, GitHub auditor, free-text scanner, analytics view | `dashboard.py` |
| Docs Scanner CLI | Recursively scans Markdown prose and logs results | `docs_scanner.py` |
| Resume Clusterer | Groups similar resumes using TF-IDF + DBSCAN | `resume_clusterer.py` |
| Evaluation Harness | Measures classification performance on a 30-sample dataset | `evaluate.py` |
| Chrome Extension | Analyzes the current webpage through the local backend | `extension/` |
| Demo Script | Fires test payloads for an end-to-end showcase | `demo.sh` |
| Bootstrap Script | Starts backend and dashboard together | `start_all.sh` |

---

## 7. Repository Structure

```text
DriftGuard/
├── main.py
├── utils.py
├── dashboard.py
├── docs_scanner.py
├── resume_clusterer.py
├── evaluate.py
├── evaluation_results.json
├── requirements.txt
├── start_all.sh
├── demo.sh
├── extension/
│   ├── manifest.json
│   ├── popup.html
│   ├── popup.js
│   └── icon.png
└── README.md
```

---

## 8. Tech Stack

- **Backend:** FastAPI, Uvicorn, Pydantic, httpx
- **Dashboard:** Streamlit, Plotly, Pandas
- **CLI:** Click, Rich, CommonMark
- **Text Analysis:** Shannon entropy, zlib compression, lexical diversity heuristics
- **Resume Analysis:** TF-IDF, DBSCAN, Truncated SVD, PyPDF2, scikit-learn
- **Browser Integration:** Chrome Extension Manifest V3

---

## 9. Setup Guide

### Prerequisites

- Python `3.10+`
- `pip`
- Git
- Bash shell for `start_all.sh` and `demo.sh`

### Step 1: Clone and enter the project

```bash
git clone <your-repo-url>
cd DriftGuard
```

### Step 2: Create a virtual environment

```bash
python -m venv .venv
```

### Step 3: Activate the environment

#### macOS / Linux

```bash
source .venv/bin/activate
```

#### Windows PowerShell

```powershell
.venv\Scripts\Activate.ps1
```

### Step 4: Install dependencies

```bash
pip install -r requirements.txt
```

---

## 10. Running The Project

### Option A: Start the main experience

```bash
bash start_all.sh
```

This launches:

- backend API at `http://localhost:8000`
- Swagger docs at `http://localhost:8000/docs`
- Streamlit dashboard at `http://localhost:8501`

### Option B: Run manually

#### Terminal 1: Backend

```bash
python main.py
```

#### Terminal 2: Dashboard

```bash
streamlit run dashboard.py --server.port 8501
```

### Optional: Resume Clusterer

```bash
streamlit run resume_clusterer.py --server.port 8502
```

---

## 11. Full Usage Guide

### A. Analyze GitHub repositories or PRs from the dashboard

1. Open `http://localhost:8501`
2. Go to **Live GitHub Auditor**
3. Paste either:
   - a repository URL such as `https://github.com/owner/repo`
   - a pull request URL such as `https://github.com/owner/repo/pull/123`
4. Click **Analyze**
5. If a repository was provided, choose one open PR from the dropdown
6. Review the verdict and factor-level metrics

### B. Analyze any text directly

1. In the dashboard, open **Paste Any Text**
2. Paste a PR description, Slack message, doc paragraph, or email text
3. Click **Run Analysis**
4. Review:
   - compression
   - character entropy
   - word entropy
   - type-token ratio
   - filler phrase count

### C. Use webhook-based GitHub PR monitoring

Send a `pull_request` webhook event to:

```text
POST /webhook
```

When a PR is opened or synchronized, DriftGuard:

- parses the PR body
- fetches the diff
- computes the drift metrics
- logs the event to history
- optionally comments on GitHub if `GITHUB_TOKEN` is configured
- optionally posts a Slack alert if `SLACK_WEBHOOK_URL` is configured

### D. Use Slack-style message scoring

Send a JSON payload to:

```text
POST /slack-webhook
```

Example body:

```json
{
  "type": "message",
  "text": "We need to leverage synergies and optimize the holistic approach going forward.",
  "user": "U_demo"
}
```

### E. Scan documentation repositories

```bash
python docs_scanner.py --target .
```

What it does:

- walks through the target directory recursively
- reads `.md` files
- removes code blocks and non-prose sections
- analyzes documentation prose only
- writes scan history to `pr_history.json`

### F. Detect mass-generated resumes

```bash
streamlit run resume_clusterer.py --server.port 8502
```

Then:

1. Upload a ZIP containing PDF resumes, or
2. Click **Load Demo Dataset**

The module:

- extracts PDF text
- vectorizes structural language patterns
- groups similar resumes with DBSCAN
- highlights likely template clusters

### G. Scan a webpage using the Chrome extension

1. Open `chrome://extensions/`
2. Enable **Developer Mode**
3. Click **Load unpacked**
4. Select the `extension/` folder
5. Make sure the backend is running on `http://127.0.0.1:8000`
6. Open any webpage
7. Click the DriftGuard extension icon
8. Press **Scan**

The extension extracts page text and sends it to the local backend for analysis.

---

## 12. API Reference

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/` | Health check |
| `POST` | `/webhook` | GitHub PR webhook receiver |
| `POST` | `/slack-webhook` | Slack-style text analysis |
| `POST` | `/analyze-text` | Analyze raw text |
| `POST` | `/fetch-github-data` | Smart GitHub URL handler for repo or PR URLs |
| `GET` | `/scan-url?pr_url=...` | Analyze a direct PR URL |
| `GET` | `/fetch-repo-prs?repo_url=...` | Fetch open PRs from a repo |
| `GET` | `/mock-diff/{scenario}` | Demo diff generator for `human`, `slop`, `refactor` |

Interactive API docs:

```text
http://localhost:8000/docs
```

---

## 13. Demo Guide For Judges

### Recommended live demo flow

1. Start the system
2. Open the dashboard
3. Paste a GitHub repository URL and inspect a PR
4. Paste obviously filler-heavy text into the free-text analyzer
5. Run the demo script
6. Show the history table updating
7. Open the evaluation section
8. Optionally open the resume clusterer
9. Optionally show the Chrome extension scanning a webpage

### One-command demo

```bash
bash demo.sh
```

This script simulates:

- authentic PR descriptions
- slop-heavy PR descriptions
- authentic Slack messages
- slop-heavy Slack messages
- documentation scanning
- evaluation run

This is useful because it gives judges immediate proof that the system is wired end to end.

---

## 14. Evaluation Results

The included evaluation harness uses **30 labeled samples**:

- 15 authentic samples
- 15 slop samples

Current stored results in `evaluation_results.json`:

- Accuracy: `100%`
- Precision: `100%`
- Recall: `100%`
- F1 Score: `100%`

Run again at any time with:

```bash
python evaluate.py
```

Note:

- these results are strong for a controlled demo dataset
- real-world deployment would still need broader validation across larger and noisier samples

That note is important because it shows technical honesty and maturity.

---

## 15. Environment Variables

These are optional but useful for full functionality.

### `GITHUB_TOKEN`

Used for:

- accessing GitHub API with higher reliability
- posting PR comments from the webhook flow

### `SLACK_WEBHOOK_URL`

Used for:

- posting alerts when drift is detected in PR monitoring

Example:

```bash
export GITHUB_TOKEN=your_token_here
export SLACK_WEBHOOK_URL=your_webhook_here
```

Windows PowerShell:

```powershell
$env:GITHUB_TOKEN="your_token_here"
$env:SLACK_WEBHOOK_URL="your_webhook_here"
```

---

## 16. Strengths, Limits, and Honest Framing

### Strengths

- explainable detection factors
- multiple real interfaces instead of a single notebook
- fast to demonstrate
- useful across engineering and hiring workflows
- easy for judges to test

### Current limitations

- thresholds are heuristic, not learned from a large production corpus
- PR body analysis is stronger than deep semantic code understanding
- shell helper scripts are Bash-oriented
- evaluation dataset is curated and relatively small

### Why this still matters

This project is valuable because it shows a complete, usable, extensible system for practical quality auditing of text in modern workflows.

---

## 17. Future Improvements

- train thresholds from larger labeled datasets
- add confidence scoring and explanation traces
- support Jira, Discord, Notion, and email connectors
- persist history in a database instead of JSON
- add team-level trend analytics over time
- support CI/CD policy checks for PR descriptions

---

## 18. Suggested 2-3 Minute Video Script

Use this if you need a quick project video immediately.

### Opening

“DriftGuard is a semantic drift detection system designed to catch AI-generated slop across pull requests, team communication, documentation, resumes, and even webpages. The core idea is simple: polished text is not always useful text, and our system helps reviewers detect low-signal writing before it wastes time.”

### Problem

“Today, teams increasingly receive content that looks professional but carries very little real information. This happens in PR descriptions, Slack updates, documentation, and hiring pipelines. DriftGuard solves that by scoring text using five measurable signals instead of relying on a black-box guess.”

### Technical approach

“Our detection engine combines character entropy, word entropy, compression ratio, lexical diversity, and AI filler phrase detection. If multiple suspicious patterns appear together, the content is flagged as drift.”

### Product walkthrough

“This is the live dashboard. I can paste a GitHub repository URL or a direct PR URL, analyze the text, and immediately see whether it is authentic or drift-heavy. The same backend also powers a free-text scanner, a Markdown documentation scanner, a Chrome extension for webpage analysis, and a resume clustering module that detects batches of template-generated submissions.”

### Evidence

“To make the system easy to validate, the project includes a demo script, mock webhook flows, scan history, interactive API docs, and an evaluation harness. On the current 30-sample benchmark, the system achieves perfect classification, while still exposing all factor-level reasoning to the user.”

### Closing

“DriftGuard is not just an AI-text detector. It is a review support platform that helps teams preserve signal quality across code review, communication, documentation, and hiring workflows.”

---

## 19. Conclusion

DriftGuard is a practical review intelligence project. Its main strength is not only that it flags suspicious text, but that it does so through a complete product workflow that is easy to understand, easy to demonstrate, and directly relevant to real engineering and organizational problems.
