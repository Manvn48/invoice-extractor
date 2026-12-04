# Invoice Extractor — fine-tuned small LLM for structured extraction

## Goal
Portfolio project: fine-tune a ~3B model (Qwen 2.5 3B / Llama 3.2 3B) to extract
invoice data (incl. Indian GST invoices) from OCR text into a fixed JSON schema.
Benchmark vs base model and a large Groq model on accuracy, latency, cost.

## Phases (master plan)
0 Setup · 1 Explore datasets · 2 JSON schema · 3 Synthetic GST data ·
4 Train/val/test splits · 5 Baselines + eval harness · 6 QLoRA fine-tune (Kaggle) ·
7 GGUF + Ollama · 8 Quantization benchmark · 9 Gradio demo + agent integration ·
10 README/portfolio polish

## Pipeline
1. Data: public datasets (high-quality-invoice-images-for-ocr, SROIE for test)
   + synthetic Indian GST invoices (Faker en_IN labels first -> Groq writes messy text)
2. Fine-tune: QLoRA with Unsloth on Kaggle/Colab free T4 (NOT local)
3. Export GGUF -> run locally in Ollama
4. Eval harness: field-level accuracy, JSON validity, latency
5. Gradio demo; later plug into my multi-agent system as a worker model

## Folder layout
data/raw (gitignored) · data/synthetic · data/processed · src/schema.py ·
src/generate/ · src/eval/ · notebooks/ · demo/ · results/ · notes/

## Environment
- Windows, PowerShell, Python venv (.venv)
- Laptop: i7-10610U, 24 GB RAM, Intel UHD only — no CUDA. No GPU training locally.
- Free tools only; Groq free API for generation
- Secrets live in .env — never read, print or commit it

## How to work with me
- You write the code; explain what each file does and why, in short
- Go one phase at a time; stop at each checkpoint so I can verify
- Ask before installing packages or deleting anything



## Progress
- [x] Phase 0: venv, packages, git init
- [x] Phase 1: explored datasets (src/explore.py); findings in notes/data.md.
  Winuim OCR text = style reference only; train mainly on synthetic data.
- [x] Phase 2: src/schema.py — structural Pydantic models + check_consistency()
  (GST/arithmetic rules) + to_prompt_schema(); tests in tests/test_schema.py.

## Current step
Phase 3: synthetic GST invoices in src/generate/ —
1 labels.py (Faker, no LLM) · 2 render.py (Groq writes messy text) ·
3 validate.py (every label value appears in text) · 4 run.py (pipeline, pilot n=20).