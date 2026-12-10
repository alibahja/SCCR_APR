import json, os, subprocess, re, shutil, csv

# Load the CSV to get the exact trigger test for each bug
trigger_tests = {}
with open("data/subset_candidates.csv", "r") as f:
    reader = csv.DictReader(f)
    for row in reader:
        trigger_tests[f"{row['project']}-{row['bug_id']}"] = row["trigger_test"]

def extract_java_method(text):
    # Find the start of the method (looser regex to catch static/return types)
    start_match = re.search(r'(?:public|protected|private|static|\w+)\s+.*?\s+\w+\s*\(', text)
    if start_match:
        text = text[start_match.start():]
    else:
        return ""
        
    # Find the matching closing brace
    brace_count = 0
    in_method = False
    end_idx = -1
    
    for i, char in enumerate(text):
        if char == '{':
            brace_count += 1
            in_method = True
        elif char == '}':
            brace_count -= 1
            if in_method and brace_count == 0:
                end_idx = i + 1
                break
                
    if end_idx != -1:
        return text[:end_idx].strip()
    return ""

def replace_method(file_path, method_name, new_code):
    with open(file_path, "r") as f: source = f.read()
    pattern = rf'(public|protected|private)?\s*(static\s+)?[\w<>\[\]]+\s+{method_name}\s*\([^)]*\)\s*(throws [\w,\s]+)?\{{'
    match = re.search(pattern, source)
    if not match: return False
    start_idx = match.start()
    brace_count, end_idx, in_method = 0, -1, False
    for i in range(start_idx, len(source)):
        if source[i] == '{': brace_count += 1; in_method = True
        elif source[i] == '}':
            brace_count -= 1
            if in_method and brace_count == 0:
                end_idx = i + 1; break
    if end_idx == -1: return False
    new_source = source[:start_idx] + new_code + source[end_idx:]
    with open(file_path, "w") as f: f.write(new_source)
    return True

if __name__ == "__main__":
    with open("data/hard_trained_results.json", "r") as f: test_cases = json.load(f)
    final_results = []

    for case in test_cases:
        bug_id, cond = case["bug_id"], case["condition"]
        patches, method_name, class_fqn = case["generated_patches"], case["method_name"], case["class_fqn"]
        
        print(f"\nValidating {bug_id} [{cond}]...")
        orig_dir = os.path.expanduser(f"~/sccr/work/{bug_id}")
        test_dir = os.path.expanduser(f"~/sccr/work/{bug_id}_{cond}")
        rel_path = f"src/main/java/{class_fqn.replace('.', '/')}.java"
        
        # Get the specific trigger test (e.g., "org.apache...::TestLang747")
        trigger = trigger_tests.get(bug_id, "")
        
        if not os.path.exists(os.path.join(orig_dir, rel_path)):
            print(f"  [ERROR] Could not find {rel_path} in {orig_dir}")
            final_results.append({"bug_id": bug_id, "condition": cond, "plausible": False})
            continue

        with open(os.path.join(orig_dir, rel_path), "r") as f: pristine = f.read()

        plausible = False
        for p_idx, gen_code in enumerate(patches):
            if os.path.exists(test_dir): shutil.rmtree(test_dir)
            shutil.copytree(orig_dir, test_dir)
            
            test_file = os.path.join(test_dir, rel_path)
            with open(test_file, "w") as f: f.write(pristine)
            
            clean_code = extract_java_method(gen_code)
            if not replace_method(test_file, method_name, clean_code): 
                print("  [WARN] Splicing failed (regex didn't find method).")
                continue
                
            # Compile
            comp = subprocess.run(["defects4j", "compile"], cwd=test_dir, capture_output=True)
            if comp.returncode != 0:
                print("  [WARN] Compilation failed.")
                continue
                
            # Run ONLY the trigger test (huge time save)
            res = subprocess.run(["defects4j", "test", "-t", trigger], cwd=test_dir, capture_output=True, text=True)
            
            if res.returncode == 0:
                print(f"  --> PASS!")
                plausible = True
                break
        
        if not plausible: print(f"  --> FAIL")
        final_results.append({"bug_id": bug_id, "condition": cond, "plausible": plausible})

    with open("data/hard_validated.json", "w") as f: json.dump(final_results, f, indent=2)
   
    print("\n=== PILOT SUMMARY ===")
    for cond in ["method_only", "sccr", "whole", "random"]:
        res = [r for r in final_results if r["condition"] == cond]
        passes = sum(1 for r in res if r["plausible"])
        if len(res) > 0: print(f"{cond}: {passes}/{len(res)} ({(passes/len(res))*100:.1f}%)")
