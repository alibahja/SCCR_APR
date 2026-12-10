import os
import json
import subprocess
import extract
import score
import context_selector as select
from prompts import build_prompt
import csv
import re

# Grab bugs from Math and Closure (they use src/main/java)
PILOT_BUGS = []
with open("data/subset_candidates.csv", "r") as f:
    reader = csv.DictReader(f)
    for row in reader:
        if row["project"] in ["Math", "Closure"]:
            PILOT_BUGS.append({
                "proj": row["project"],
                "id": row["bug_id"],
                "class": row["modified_class"]
            })
            if len(PILOT_BUGS) >= 30:
                break

def get_method_name(proj, bug_id, class_fqn, work_dir):
    res = subprocess.run(["defects4j", "info", "-p", proj, "-b", bug_id], capture_output=True, text=True)
    match = re.search(r'@@.*@@\s+(?:public|protected|private)?\s*(?:static\s+)?(?:[\w<>\[\]]+\s+)?(\w+)\s*\(', res.stdout)
    if match: return match.group(1)
    return None

def setup_bug(proj, bug_id):
    work_dir = os.path.expanduser(f"~/sccr/work/{proj}-{bug_id}")
    if not os.path.exists(work_dir):
        print(f"Checking out {proj}-{bug_id}...")
        subprocess.run(["defects4j", "checkout", "-p", proj, "-v", f"{bug_id}b", "-w", work_dir], check=True, capture_output=True)

def main():
    all_prompts = []
    
    for bug in PILOT_BUGS:
        proj, bug_id, class_fqn = bug["proj"], bug["id"], bug["class"]
        bug_key = f"{proj}-{bug_id}"
        
        print(f"\nProcessing {bug_key}...")
        setup_bug(proj, bug_id)
        
        members = extract.extract_for_bug(proj, bug_id, class_fqn)
        if not members:
            print(f"  [SKIP] Could not extract.")
            continue
            
        with open(f"data/{bug_key}_members.json", "w") as f:
            json.dump(members, f, indent=2)
            
        work_dir = os.path.expanduser(f"~/sccr/work/{proj}-{bug_id}")
        method_name = get_method_name(proj, bug_id, class_fqn, work_dir)
        
        if not method_name:
            method_name = members["methods"][0]["name"]
            
        print(f"  -> Target method: {method_name}()")
        
        buggy_code = ""
        for m in members["methods"]:
            if m["name"] == method_name:
                buggy_code = m["code"]
                break
                
        if not buggy_code:
            print(f"  [SKIP] Method not found in AST.")
            continue
        
        scored = score.score_all_members(members, method_name)
        
        p_method = build_prompt(buggy_code, "", condition="method_only")
        sccr_sel = select.select_context(scored, k=5, threshold=0.2, mode="sccr")
        p_sccr = build_prompt(buggy_code, select.format_selected_context(sccr_sel), condition="sccr")
        whole_sel = select.select_context(scored, k=100, threshold=0.0, mode="whole")
        p_whole = build_prompt(buggy_code, select.format_selected_context(whole_sel), condition="whole")
        rand_sel = select.select_context(scored, k=5, threshold=0.0, mode="random")
        p_random = build_prompt(buggy_code, select.format_selected_context(rand_sel), condition="random")
        
        for cond, prompt in [("method_only", p_method), ("sccr", p_sccr), ("whole", p_whole), ("random", p_random)]:
            all_prompts.append({
                "bug_id": bug_key,
                "condition": cond,
                "prompt": prompt,
                "method_name": method_name,
                "class_fqn": class_fqn
            })

    with open("data/hard_prompts.json", "w") as f:
        json.dump(all_prompts, f, indent=2)
    print(f"\nGenerated {len(all_prompts)} prompts for hard bugs.")

if __name__ == "__main__":
    main()
