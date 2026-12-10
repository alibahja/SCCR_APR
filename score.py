import json
import re
import os

# ---------------------------------------------------------------------------
# Signal weights (tune these for ablation experiments in evaluate_selector.py)
# ---------------------------------------------------------------------------
W_DATAFLOW    = 0.50  # member name appears in the buggy method's body
W_CALL_STRONG = 0.30  # buggy method calls this member
W_CALL_WEAK   = 0.10  # this member calls the buggy method
W_TEXT        = 0.20  # shared camelCase token with the buggy method name

GENERIC_WORDS = {
    "get", "set", "is", "int", "string", "void", "this", "return",
    "the", "a", "an", "long", "double", "float", "byte", "short",
    "boolean", "char", "object", "number",
}


def get_buggy_method_code(members_json, buggy_method_name):
    """Return the source of the buggy method."""
    for method in members_json["methods"]:
        if method["name"] == buggy_method_name:
            return method["code"]
    return ""


def normalize_text(text):
    """Lowercase and split camelCase into space-separated tokens."""
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    text = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", text)  # URLGenerator -> URL Generator
    return text.lower()


def tokenize(text):
    return set(normalize_text(text).split())


def _is_called(code, name):
    """True if 'name(' appears as a call (not just a mention)."""
    return re.search(r"\b" + re.escape(name) + r"\s*\(", code) is not None


def _is_field_accessed(code, name):
    """True if field is accessed via 'this.name' OR as a bare identifier
    (e.g. 'lookupMap.get(...)'), but NOT as part of a method call."""
    if re.search(r"\bthis\s*\.\s*" + re.escape(name) + r"\b", code):
        return True
    # bare identifier, not preceded by '.' or word-char, not followed by '('
    pat = r"(?<![\w.])" + re.escape(name) + r"\b(?!\s*\()"
    return re.search(pat, code) is not None

def score_member(member, buggy_method_name, buggy_method_code):
    """
    Score a single class member (field / method / constructor) against the
    buggy method. Returns (score in [0,1], reasons list).
    """
    score = 0.0
    reasons = []

    member_name = member["name"]
    member_code = member["code"]
    # A field dict has key 'type'; methods/constructors do not.
    member_type = "field" if "type" in member else "method"

    # --- Signal 1: Data Flow (name used in buggy method body) ---------------
    if member_type == "field":
        if _is_field_accessed(buggy_method_code, member_name):
            score += W_DATAFLOW
            reasons.append(f"field '{member_name}' accessed via this. in buggy body (dataflow)")
    else:
        # For methods: dataflow = the buggy method CALLS this method
        if _is_called(buggy_method_code, member_name):
            score += W_DATAFLOW
            reasons.append(f"method '{member_name}' called in buggy body (dataflow)")

    # --- Signal 2: Call-Graph Proximity -------------------------------------
    if member_type == "method":
        # Note: 'buggy method calls this member' is now handled by Dataflow above.
        # Here we only capture the REVERSE direction (weak signal).
        if not _is_called(buggy_method_code, member_name):
            if re.search(r"\b" + re.escape(buggy_method_name) + r"\s*\(", member_code):
                score += W_CALL_WEAK
                reasons.append("calls buggy method (call-graph weak)")


    # --- Signal 3: Text Similarity ------------------------------------------
    buggy_tokens = tokenize(buggy_method_name) - GENERIC_WORDS
    member_tokens = tokenize(member_name) - GENERIC_WORDS
    shared = buggy_tokens & member_tokens
    # Require at least TWO shared tokens, OR a shared token that's not the verb prefix
    verb_prefixes = {"create", "get", "set", "is", "to", "make", "build", "from"}
    meaningful = shared - verb_prefixes
    if meaningful or len(shared) >= 2:
        score += W_TEXT
        reasons.append(f"shared tokens {sorted(shared)} (text)")

    return min(score, 1.0), reasons


def score_all_members(members_json, buggy_method_name):
    """Score every field, constructor, and method (except the buggy method)."""
    buggy_method_code = get_buggy_method_code(members_json, buggy_method_name)
    if not buggy_method_code:
        print(f"[warn] buggy method '{buggy_method_name}' not found in members JSON")
        return []

    results = []

    for field in members_json["fields"]:
        s, r = score_member(field, buggy_method_name, buggy_method_code)
        results.append({
            "type": "field", "name": field["name"],
            "signature": field["name"], "score": s,
            "reasons": r, "code": field["code"],
        })

    for m_type in ("methods", "constructors"):
        for member in members_json[m_type]:
            if m_type == "methods" and member["name"] == buggy_method_name:
                continue  # never score the buggy method against itself
            s, r = score_member(member, buggy_method_name, buggy_method_code)
            results.append({
                "type": "method" if m_type == "methods" else "constructor",
                "name": member["name"], "signature": member["signature"],
                "score": s, "reasons": r, "code": member["code"],
            })

    def _tiebreak_key(m):
        r = m["reasons"]
        dataflow = any("dataflow" in x for x in r)
        call_strong = any("call-graph strong" in x for x in r)
        return (m["score"], dataflow, call_strong)
    results.sort(key=_tiebreak_key, reverse=True)
    return results


if __name__ == "__main__":
    # Quick demo on Lang-1
    path = "data/Lang-1_members.json"
    if not os.path.exists(path):
        print(f"[error] {path} not found. Run extract.py first.")
        raise SystemExit(1)

    with open(path) as f:
        members = json.load(f)

    buggy = "createNumber"
    results = score_all_members(members, buggy)

    print(f"=== Ranked members for {buggy}() (Lang-1) ===\n")
    for res in results:
        if res["score"] <= 0:
            continue
        print(f"[{res['score']:.2f}] {res['type']:11s} {res['signature']}")
        for reason in res["reasons"]:
            print(f"          - {reason}")
        print()

    print("=== Gold context from manual labelling ===")
    print("createInteger, createLong, createBigInteger, isAllZeros, isDigits")
