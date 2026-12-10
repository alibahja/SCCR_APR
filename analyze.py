import json
import numpy as np
from statsmodels.stats.contingency_tables import mcnemar
from statsmodels.stats.multitest import multipletests

def load_results(filepath):
    with open(filepath, 'r') as f:
        data = json.load(f)
    
    # Organize as: results[bug_id][condition] = True/False
    organized = {}
    for row in data:
        bug = row['bug_id']
        cond = row['condition']
        if bug not in organized:
            organized[bug] = {}
        organized[bug][cond] = row['plausible']
    return organized

def bootstrap_ci(data, n_bootstraps=1000, ci=95):
    """Calculate bootstrap confidence intervals for a binary list."""
    if not data:
        return (0.0, 0.0)
    boots = []
    for _ in range(n_bootstraps):
        sample = np.random.choice(data, size=len(data), replace=True)
        boots.append(np.mean(sample))
    lower = np.percentile(boots, (100 - ci) / 2)
    upper = np.percentile(boots, 100 - (100 - ci) / 2)
    return lower, upper

def run_analysis(filepath):
    organized = load_results(filepath)
    
    # Ensure we only analyze bugs that have ALL 4 conditions
    valid_bugs = [b for b, conds in organized.items() if len(conds) == 4]
    print(f"Analyzing {len(valid_bugs)} bugs with complete results.\n")
    
    if len(valid_bugs) == 0:
        print("No complete bugs found. Check your JSON.")
        return

    # 1. Descriptives & Bootstrap CIs
    conditions = ["method_only", "sccr", "whole", "random"]
    print("=== CONDITION PASS RATES & 95% BOOTSTRAP CI ===")
    
    pass_rates = {}
    for cond in conditions:
        outcomes = [1 if organized[b][cond] else 0 for b in valid_bugs]
        pass_rates[cond] = outcomes
        mean = np.mean(outcomes) * 100
        lower, upper = bootstrap_ci(outcomes)
        print(f"{cond:12s}: {mean:5.1f}%  [95% CI: {lower*100:.1f}% - {upper*100:.1f}%]")
        
    print("\n=== MCNEMAR TESTS (SCCR vs. Baselines) ===")
    
    # 2. McNemar Tests (SCCR vs others)
    # McNemar compares paired binary outcomes (did A pass when B failed?)
    p_values = []
    comparisons = []
    
    for baseline in ["method_only", "whole", "random"]:
        sccr_out = pass_rates["sccr"]
        base_out = pass_rates[baseline]
        
        # Build 2x2 contingency table
        # [SCCR pass & Base pass, SCCR pass & Base fail]
        # [SCCR fail & Base pass, SCCR fail & Base fail]
        a = sum(1 for s, b in zip(sccr_out, base_out) if s == 1 and b == 1)
        b = sum(1 for s, b in zip(sccr_out, base_out) if s == 1 and b == 0)
        c = sum(1 for s, b in zip(sccr_out, base_out) if s == 0 and b == 1)
        d = sum(1 for s, b in zip(sccr_out, base_out) if s == 0 and b == 0)
        
        table = [[a, b], [c, d]]
        
        # If b + c is very small, the exact test is better, but we use standard for now
        if b + c > 0:
            res = mcnemar(table, exact=False, correction=True)
            p = res.pvalue
        else:
            p = 1.0 # No disagreement at all
            
        comparisons.append(f"SCCR vs {baseline}")
        p_values.append(p)
        print(f"SCCR vs {baseline:12s}: p-value = {p:.4f}")
        
    # 3. Holm-Bonferroni Correction
    print("\n=== HOLM CORRECTION ===")
    reject, pvals_corrected, _, _ = multipletests(p_values, alpha=0.05, method='holm')
    
    for i, comp in enumerate(comparisons):
        sig = "YES" if reject[i] else "NO"
        print(f"{comp:20s}: adjusted p = {pvals_corrected[i]:.4f} (Significant? {sig})")

if __name__ == "__main__":
    # Using the old results for now to test the script
    run_analysis("data/hard_validated.json")
