import json
import random
import argparse
import os

import score  # local module


def select_context(scored_members, k=5, threshold=0.2, mode="sccr", seed=42):
    """
    Modes:
      - "sccr":   top-k members whose score >= threshold (your method)
      - "whole":  ALL members (score-agnostic; simulates whole-class context)
      - "random": k random members from those with score > 0 (control)
    """
    selected = []

    if mode == "random":
        random.seed(seed)  # reproducible baseline
        valid = [m for m in scored_members if m["score"] > 0]
        selected = random.sample(valid, k) if len(valid) > k else valid

    elif mode == "whole":
        # Include everything, including zero-scored members
        selected = list(scored_members)

    else:  # "sccr"
        ordered = sorted(scored_members, key=lambda x: x["score"], reverse=True)
        for m in ordered:
            if len(selected) >= k:
                break
            if m["score"] >= threshold:
                selected.append(m)

    return selected


def format_selected_context(selected_members):
    if not selected_members:
        return "(No class context selected)"

    fields       = [m for m in selected_members if m["type"] == "field"]
    constructors = [m for m in selected_members if m["type"] == "constructor"]
    methods      = [m for m in selected_members if m["type"] == "method"]

    blocks = []
    if fields:
        blocks.append("// Class Fields")
        blocks.extend(f["code"] for f in fields)
        blocks.append("")
    if constructors:
        blocks.append("// Constructors")
        blocks.extend(c["code"] for c in constructors)
        blocks.append("")
    if methods:
        blocks.append("// Related Methods")
        blocks.extend(m["code"] for m in methods)
    return "\n".join(blocks)


def run_selection(members_json_path, buggy_method, k, threshold, mode, seed=42,
                  print_dropped=False):
    with open(members_json_path) as f:
        members = json.load(f)

    scored = score.score_all_members(members, buggy_method)
    selected = select_context(scored, k=k, threshold=threshold,
                              mode=mode, seed=seed)

    selected_sigs = {m["signature"] for m in selected}
    dropped = [m for m in scored
               if m["score"] >= threshold and m["signature"] not in selected_sigs
               and m["score"] > 0]

    if print_dropped and dropped:
        print("\n[info] Members above threshold that did NOT fit in top-k:")
        for m in dropped[:10]:
            print(f"        - {m['signature']} (score={m['score']:.2f})")

    return selected, scored


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--members", default="data/Lang-1_members.json")
    ap.add_argument("--buggy-method", default="createNumber")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--threshold", type=float, default=0.2)
    ap.add_argument("--mode", choices=["sccr", "whole", "random"], default="sccr")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    selected, scored = run_selection(
        args.members, args.buggy_method,
        k=args.k, threshold=args.threshold, mode=args.mode,
        seed=args.seed, print_dropped=(args.mode == "sccr"),
    )

    print(f"=== Selected ({args.mode}, k={args.k}, thresh={args.threshold}) "
          f"for {args.buggy_method}() ===")
    for m in selected:
        print(f" - {m['type']:11s} {m['signature']:45s} score={m['score']:.2f}")

    print("\n=== Formatted Context Block ===\n")
    print(format_selected_context(selected))

    # Save both for prompts.py
    tag = f"{args.mode}_k{args.k}_t{args.threshold}"
    out_json = f"data/Lang-1_selected_{tag}.json"
    out_ctx  = f"data/Lang-1_context_{tag}.java"
    with open(out_json, "w") as f:
        json.dump(selected, f, indent=2)
    with open(out_ctx, "w") as f:
        f.write(format_selected_context(selected))
    print(f"\n[saved] {out_json}")
    print(f"[saved] {out_ctx}")
