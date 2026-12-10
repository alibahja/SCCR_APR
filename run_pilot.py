import os
import json
import subprocess
import extract
import score
import context_selector as select
from prompts import build_prompt
import csv

# Grab the first 30 bugs from your CSV
PILOT_BUGS = []
with open("data/subset_candidates.csv", "r") as f:
    reader = csv.DictReader(f)
    for i, row in enumerate(reader):
        if i >= 30: break
        PILOT_BUGS.append({
            "proj": row["project"],
            "id": row["bug_id"],
            "class": row["modified_class"]
        })

# The EXACT buggy methods for the Lang bugs! 
# (I extracted these from the Defects4J patches you saw in Week 2)
ACTUAL_METHODS = {
    "Lang-1": "createNumber",
    "Lang-3": "createNumber",
    "Lang-4": "translate",
    "Lang-5": "toLocale",
    "Lang-6": "translate",
    "Lang-7": "createNumber",
    "Lang-8": "getTimeZone",
    "Lang-9": "getTimeZone",
    "Lang-10": "getTimeZone",
    "Lang-11": "random",
    "Lang-12": "random",
    "Lang-13": "clone",
    "Lang-14": "equals",
    "Lang-15": "isAssignable",
    "Lang-16": "createNumber",
    "Lang-17": "translate",
    "Lang-19": "translate",
    "Lang-20": "isEmpty",
    "Lang-21": "isSameDay",
    "Lang-22": "getFraction",
    "Lang-23": "toPattern",
    "Lang-24": "createNumber",
    "Lang-26": "getInstance",
    "Lang-27": "createNumber",
    "Lang-28": "translate",
    "Lang-29": "getJavaHome",
    "Lang-30": "isEmpty",
    "Lang-31": "isEmpty",
    "Lang-32": "getRegistry",
    "Lang-33": "addAbbreviation",
}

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
            print(f"  [WARN] Failed to extract {class_fqn}. Skipping.")
            continue
            
        with open(f"data/{bug_key}_members.json", "w") as f:
            json.dump(members, f, indent=2)
            
        # Use the hardcoded dictionary!
        method_name = ACTUAL_METHODS.get(bug_key, "unknown")
        print(f"  -> Target method: {method_name}()")
        
        buggy_code = ""
        for m in members["methods"]:
            if m["name"] == method_name:
                buggy_code = m["code"]
                break
                
        if not buggy_code:
            print(f"  [WARN] Method {method_name} not found in AST. Skipping.")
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

    with open("data/pilot_prompts.json", "w") as f:
        json.dump(all_prompts, f, indent=2)
    print(f"\nGenerated {len(all_prompts)} prompts.")

if __name__ == "__main__":
    main()
