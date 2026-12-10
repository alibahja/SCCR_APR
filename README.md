# SCCR: Selective Class-Context Retrieval for LLM-Based APR

This repository contains the source code and experimental data for the paper: "Selective Class-Context Retrieval for LLM-Based Automated Program Repair".

## Contents
- `extract.py`: Java AST extraction using javalang.
- `score.py`: Relevance scoring (Data Flow, Call Graph, Text Similarity).
- `context_selector.py`: Selection of top-K members.
- `prompts.py`: Prompt construction.
- `validate.py`: Defects4J validation harness.
- `analyze.py`: McNemar and Bootstrap CI statistics.
- `/data`: Contains the AST JSONs, generated patches, and validation results for the Lang and Math benchmarks.

## Usage
Ensure Defects4J is configured and Qwen2.5-Coder is installed via Unsloth.
Run `python3 validate.py` to validate patches against the Defects4J test suite.
