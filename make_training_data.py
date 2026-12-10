import json

with open("data/pilot_prompts.json", "r") as f:
    prompts = json.load(f)
    
with open("data/pilot_generated_patches.json", "r") as f:
    patches = json.load(f)

training_data = []

# Only train on SCCR and Method-Only
for p in prompts:
    if p["condition"] not in ["method_only", "sccr"]:
        continue
        
    bug_id = p["bug_id"]
    
    # Find the generated patch for this bug
    patch = next((x for x in patches if x["bug_id"] == bug_id and x["condition"] == p["condition"]), None)
    if not patch:
        continue
        
    generated_code = patch["generated_patches"][0]
    
    # Skip if the LLM output was empty or garbage
    if len(generated_code) < 50:
        continue

    # Format for Unsloth/LLaMA-Factory
    training_data.append({
        "instruction": "You are an expert Java developer. Fix the bug in the following method.",
        "input": p["prompt"],
        "output": generated_code
    })

with open("data/train_data.json", "w") as f:
    json.dump(training_data, f, indent=2)

print(f"Created {len(training_data)} training examples.")
