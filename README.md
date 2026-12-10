# SCCR: Selective Class-Context Retrieval for LLM-Based APR

This repository contains the source code, experimental data, and results
for the paper:

**"Selective Class-Context Retrieval for LLM-Based Automated Program
Repair"**

## Overview

The SCCR pipeline extracts class members (fields, constructors, and
methods) from a buggy Java class, scores them based on their relevance
to the buggy method (data flow, call graph, and text similarity), and
selects the top-*K* members to inject into an LLM prompt.

We evaluate this approach using Qwen2.5-Coder-7B (fine-tuned with QLoRA)
on the Defects4J benchmark.

## Repository Contents

-   `extract.py`: Parses Java files into an AST using `javalang` and
    extracts class members.
-   `score.py`: Implements the SCCR relevance-scoring function.
-   `context_selector.py`: Ranks members and selects the top-*K* based
    on their scores.
-   `prompts.py`: Constructs the final LLM prompts (Method-Only, SCCR,
    Whole-Class, and Random).
-   `run_pilot.py` / `run_hard_bugs.py`: Scripts to run the pilot (Lang)
    and main evaluation (Math) bug extraction and prompt generation.
-   `validate.py`: The evaluation harness that splices the LLM-generated
    patch into the source code, compiles it, and runs Defects4J tests.
-   `analyze.py`: Computes McNemar's test and bootstrap confidence
    intervals.
-   `data/`: Contains the raw AST JSON files, generated LLM patches,
    validation results, and the final CSV used in the paper.

## Setup and Requirements

To run this pipeline, you need:

1.  **Python 3.10 or later**

2.  **Defects4J:** Installed and configured on your machine (version
    3.0).

3.  **Python dependencies:** Install the required packages:

    ``` bash
    pip install javalang scipy statsmodels numpy requests
    ```

4.  **LLM environment:** For patch generation, the model was run through
    Google Colab using `unsloth` and `transformers` with a T4 GPU (QLoRA
    4-bit). The prompt JSON files are provided in `data/`, so you can
    skip generation and proceed directly to validation.

## How to Run the Pipeline

To reproduce the results from scratch, follow these steps.

### 1. Extract and Score Context

Run the extraction and scoring scripts for the target project. These
scripts generate the prompts.

``` bash
python3 run_pilot.py      # For Lang bugs
python3 run_hard_bugs.py  # For Math bugs
```

### 2. Generate Patches with the LLM

Upload the generated `pilot_prompts.json` or `hard_prompts.json` to the
Colab environment to generate patches using the fine-tuned Qwen2.5-Coder
model.

Save the generated output as `*_trained_results.json`.

### 3. Validate Patches with Defects4J

Once the patches have been downloaded, run the validation harness to
compile the patched code and execute the trigger tests:

``` bash
python3 validate.py
```

**Note:** Defects4J must be initialized, and the required work
directories must be checked out before running this step.

### 4. Run Statistical Analysis

Run the analysis script to generate the pass rates, McNemar p-values,
and bootstrap confidence intervals reported in the paper:

``` bash
python3 analyze.py
```

## Data Availability

The `data/` folder contains pre-computed results (such as
`hard_validated.json`). These allow the statistical analysis to be
reproduced immediately by running `analyze.py`, without executing the
full patch-generation pipeline.
