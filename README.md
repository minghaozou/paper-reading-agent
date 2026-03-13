# Paper Reading Agent

This repository implements a simple research assistant that:

1. Finds one new paper per day from specified topics
2. Reads papers placed manually in `inbox/pdfs/`
3. Generates structured summaries for each paper

The summaries are organized into four files:

- 01_big_picture.md
- 02_section_by_section.md
- 03_key_results.md
- 04_intuition.md

The system is designed to run automatically on a worker machine (ThinkPad).

GitHub acts as the synchronization layer so that results can be viewed on another machine (MacBook).

---

# Repository Structure
inbox/
└── pdfs/                  # Manual papers to read

topics/
└── current_topics.txt     # Research topics for daily paper discovery

outputs/
├── daily_reads/           # Summaries of automatically discovered papers
└── manual_reads/          # Summaries of manually uploaded papers

library/
└── pdfs/                  # Archived paper PDFs

state/                     # System memory (seen papers, reading state)

scripts/                   # Automation scripts

---

# Workflow

## Manual paper reading

1. Add a PDF to:

`inbox/pdfs/`

2. Commit and push

3. The ThinkPad worker will automatically:

- detect the new paper
- analyze it
- generate summaries

---

## Daily paper discovery

Each day the system:

1. reads topics in `topics/current_topics.txt`
2. finds a relevant new paper
3. analyzes the paper
4. saves results in `outputs/daily_reads/`

---

# Running the system

Run the main script:

`bash scripts/git_sync.sh`


This will:

- pull latest changes
- process inbox papers
- discover a daily paper
- push results back to GitHub

---

# Dependencies

Install Python packages:
`pip install -r requirements.txt`