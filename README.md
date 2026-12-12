<p align="center">
  <img src="assets/codex-job-search-icon.svg" alt="Codex Job Search Assistant" width="128">
</p>

# Codex Job Search Assistant

A Codex-native job application workspace for building a grounded candidate profile, finding and ranking jobs, producing tailored CVs and cover letters, compiling PDFs, checking ATS text extraction, and tracking application outcomes.

This version is built for OpenAI Codex with `AGENTS.md`, Codex skills, explicit validation tools, and clear fallback behavior.

## What It Does

- Builds a candidate profile from CVs, LinkedIn exports, diplomas, references, notes, and past applications.
- Keeps facts grounded in source documents and marks uncertainty instead of inventing.
- Searches supported job portals and stores normalized results.
- Ranks jobs against the profile with honest strengths, gaps, deal-breakers, and apply/maybe/skip recommendations.
- Generates tailored LaTeX CVs and cover letters for specific jobs.
- Compiles PDFs with LaTeX when available.
- Runs ATS text-layer checks with `pdftotext` when available.
- Tracks applications and outcomes in `job_search_tracker.csv`.
- Supports adding new portals and custom templates.

## Quick Start

Clone the repository and check the required tools:

```bash
git clone https://github.com/UJJWAL-SAXENA-09/codex-job-search-assistant.git
cd codex-job-search-assistant
python3 -m venv .venv
source .venv/bin/activate
python tools/setup_check.py
python tests/smoke/validate_repo.py
```

On Windows, create the environment with `python -m venv .venv` and activate it in PowerShell with `.\.venv\Scripts\Activate.ps1` before running the two checks. The environment keeps project packages separate and is excluded from Git. The setup check uses the active Python interpreter and its `pip` module, so separate `python` or `pip` aliases are not required when running it with `python3`.

The setup check reports missing tools; the smoke check validates the repository structure and tool entry points. Optional LaTeX compilation and portal checks are available with `--full`, as described under [Tools](#tools).

Open this directory in Codex so it can load `AGENTS.md` and the skills in `.agents/skills/`.

Then add your real career documents:

```text
documents/cv/
documents/linkedin/
documents/diplomas/
documents/references/
documents/applications/
```

In Codex, send this first prompt:

```text
Use the job-setup skill to build my profile from the documents folder. Do not invent anything. Ask only for important missing information.
```

After setup, send:

```text
Use the profile-expand skill to find source-traceable skills and competencies I may have missed. Add nothing unsupported.
```

## Exact Codex Prompts

Build or update the profile:

```text
Use the job-setup skill to build my profile from the documents folder. Do not invent anything. Ask only for important missing information.
```

Apply to a job:

```text
Use the job-apply skill for this job: <paste URL or job description>. Evaluate the fit first, then generate a tailored CV and cover letter.
```

Search for jobs:

```text
Use the job-scrape skill to search for <role> jobs in <location>. Save results and deduplicate against seen_jobs.json.
```

Rank saved jobs:

```text
Use the job-rank skill to rank the jobs in job_scraper/results against my profile.
```

Record an outcome:

```text
Use the record-outcome skill to record the outcome for <company> / <role>.
```

Find recurring skill gaps:

```text
Use the job-upskill skill to analyze my tracked jobs and produce a prioritized learning plan.
```

Add a portal:

```text
Use the add-job-portal skill to add support for <job board URL>. Respect access limits and do not bypass anti-bot protections.
```

Add a template:

```text
Use the add-template skill to register this CV template: <path>. Test compile it before activation.
```

## Repository Structure

```text
codex-job-search-assistant/
  AGENTS.md
  README.md
  SETUP.md
  assets/
  .agents/skills/
  profile/
  documents/
  cv/
  cover_letters/
  templates/
  job_scraper/
  tools/
  tests/smoke/
  job_search_tracker.csv
```

## Main Workflows

### Profile Setup

The `job-setup` skill has three modes:

- documents-folder import
- single-CV import
- interview mode

It reads existing `profile/` files before writing, cross-checks dates/titles/education, labels inferred information, and asks before resolving factual conflicts.

### Profile Expansion

The `profile-expand` skill searches your own documents and public profile links for source-traceable competencies that may be missing from the profile. It is additive only.

### Job Application

The `job-apply` skill runs a serious drafter-reviewer workflow:

1. parse and save the job posting
2. evaluate fit
3. draft CV and cover letter from profile evidence
4. review grounding, tone, fit, and keywords
5. revise
6. compile PDFs
7. run ATS extraction
8. update the tracker
9. report passed, failed, and skipped checks

### Job Search and Ranking

The `job-scrape` skill searches supported sources and saves results under `job_scraper/results/`.

The `job-rank` skill scores jobs from posting text and profile evidence only. Ranking is triage; `job-apply` re-evaluates any job before drafting.

### Outcomes

The `record-outcome` skill updates `job_search_tracker.csv`, archives submitted materials, and stores notes for future calibration.

## Tools

Required:

- Python 3.10+
- Git

Optional but recommended:

- `lualatex` and `xelatex` for PDF compilation
- Poppler `pdftotext` for ATS extraction
- Bun for portal CLI skills
- Node.js for some portal development workflows

Check local readiness:

```bash
python tools/setup_check.py
```

Read the readiness summary by capability. `READY for baseline Codex workflows` confirms that Python, its `pip` module, Git, and the required workspace files pass the baseline checks. PDF compilation, ATS extraction, and portal CLI support are reported separately. Install LaTeX, Poppler, or Bun for the capabilities you plan to use, then rerun the setup check to confirm availability.

Run repository smoke checks:

```bash
python tests/smoke/validate_repo.py
```

Run full local checks, including LaTeX and portal CLI smoke checks when tools are installed:

```bash
python tests/smoke/validate_repo.py --full
```

Run the Python regression tests:

```bash
python -m unittest discover -s tests -p 'test_*.py'
```

These cover setup-checker behavior, including missing command aliases and checking `pip` in the active Python environment, plus ATS extraction failures. Run them alongside the smoke check after changing local validation tools. If your interpreter is named `python3`, use that in place of `python`.

Compile examples manually:

```bash
python tools/compile_latex.py cv/main_example.tex --engine lualatex
python tools/compile_latex.py cover_letters/example_cover_letter.tex --engine xelatex
python tools/ats_check.py cv/main_example.pdf
```

Read the ATS command’s output along with its exit code. `OK:` means text extraction and the basic checks passed. `SKIP:` means `pdftotext` is missing and no ATS validation ran, even though the command exits with code 0. Install Poppler and rerun a skipped check before treating the PDF as verified. Warnings and extraction errors return a nonzero exit code.

To keep a CV's build files with one application, choose a separate output directory:

```bash
python tools/compile_latex.py cv/main_example.tex --engine lualatex --passes 2 --output-dir documents/applications/example
python tools/ats_check.py documents/applications/example/main_example.pdf
```

`--passes` must be a positive integer. `--output-dir` is created when needed and must name a directory, not an existing file. Compilation requires a usable LaTeX engine; the ATS check requires Poppler. Keep generated files in the ignored application directory.

## Privacy and Security

Private folders and generated outputs are ignored by git:

- `documents/cv/*`
- `documents/linkedin/*`
- `documents/diplomas/*`
- `documents/references/*`
- `documents/applications/**`
- generated PDFs
- scraper result batches
- `salary_data.json`
- `.env`

Do not commit CVs, diplomas, passports, references, private notes, generated applications, salary data, or secrets.

## Troubleshooting

- Missing LaTeX: `.tex` files can still be generated; PDFs cannot be claimed ready.
- A detected LaTeX engine cannot start: the compiler reports `ERROR: could not start` and exits nonzero. Check that the executable is usable in the current environment before retrying.
- Missing `pdftotext`: ATS extraction is skipped and reported.
- Poppler launch errors or timeouts: the ATS check reports an error and exits nonzero. Check the executable installation before retrying extraction.
- Missing Bun: portal CLIs are skipped; pasted postings and web search remain available.
- Dead job URL: paste the full job description into Codex.
- A setup check reports invalid or unreadable `job_scraper/seen_jobs.json`: confirm it is a UTF-8 JSON file and that the current user can read it. The check reports the problem and marks the workspace not ready.
- Missing salary data: salary benchmarking is optional and skipped.

See [SETUP.md](SETUP.md) for Windows, macOS, Linux, and Windows LTSC setup notes.

## License

MIT. This project preserves attribution to [MadsLorentzen/ai-job-search](https://github.com/MadsLorentzen/ai-job-search).
