import json
import score
import context_selector as select

def build_prompt(buggy_method_code, selected_context_str, condition="sccr"):
    """
    Builds the final prompt based on the experimental condition.
    """
    if condition == "method_only":
        context_header = "### Class Context\n(None provided. Fix the method based on standard Java semantics.)"
    else:
        context_header = "### Class Context\n```java\n" + selected_context_str + "\n```"
        
    prompt = "### Buggy Method\n"
    prompt += "```java\n" + buggy_method_code + "\n```\n\n"
    prompt += context_header + "\n\n"
    prompt += "### Instruction\n"
    prompt += "Return ONLY the corrected Java method.\n"
    prompt += "Do not include the class declaration.\n"
    prompt += "Do not include markdown formatting (like ```java).\n"
    prompt += "Do not include any explanation. Just the method.\n"
    
    return prompt

def get_buggy_method_code(members_json, buggy_method_name):
    for method in members_json["methods"]:
        if method["name"] == buggy_method_name:
            return method["code"]
    return ""

if __name__ == "__main__":
    # Test on Lang-1
    with open("data/Lang-1_members.json", "r") as f:
        members = json.load(f)
        
    buggy_method_name = "createNumber"
    buggy_code = get_buggy_method_code(members, buggy_method_name)
    
    # Get scored and selected context
    scored_results = score.score_all_members(members, buggy_method_name)
    selected = select.select_context(scored_results, k=5, threshold=0.2, mode="sccr")
    context_str = select.format_selected_context(selected)
    
    # ---------------------------------------------------------
    # Condition 1: Method-Only (Baseline)
    # ---------------------------------------------------------
    print("==================================================")
    print("CONDITION 1: METHOD-ONLY")
    print("==================================================")
    method_only_prompt = build_prompt(buggy_code, "", condition="method_only")
    print(method_only_prompt)
    
    # ---------------------------------------------------------
    # Condition 2: SCCR (Your Proposed Method)
    # ---------------------------------------------------------
    print("\n==================================================")
    print("CONDITION 2: SCCR (Selective Context)")
    print("==================================================")
    sccr_prompt = build_prompt(buggy_code, context_str, condition="sccr")
    print(sccr_prompt)
