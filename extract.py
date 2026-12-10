import javalang
import json
import os
import re

def parse_java_file(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        source = f.read()
    try:
        tree = javalang.parse.parse(source)
        return tree, source
    except Exception as e:
        print(f"Error parsing {file_path}: {e}")
        return None, None

def get_exact_source(source, node):
    """
    Extracts the exact string of a method or constructor using brace matching.
    """
    if not node.position:
        return ""
    
    lines = source.split('\n')
    start_line = node.position.line - 1
    
    chunk = []
    brace_count = 0
    started = False
    
    for i in range(start_line, len(lines)):
        line = lines[i]
        chunk.append(line)
        
        brace_count += line.count('{')
        brace_count -= line.count('}')
        
        if '{' in line:
            started = True
            
        if started and brace_count == 0:
            break
            
    return "\n".join(chunk)

def extract_class_members(tree, source, target_class_name):
    members = {"fields": [], "constructors": [], "methods": []}
    
    for path, node in tree.filter(javalang.tree.ClassDeclaration):
        if node.name == target_class_name:
            # Extract fields
            for field in node.fields:
                for declarator in field.declarators:
                    members["fields"].append({
                        "name": declarator.name,
                        "type": field.type.name,
                        "code": f"{field.type.name} {declarator.name};"
                    })
            
            # Extract constructors and methods
            for method in node.methods:
                # Extract parameter types safely
                params = []
                if method.parameters:
                    for p in method.parameters:
                        # Some types are complex (e.g., arrays), but this handles most cases
                        type_name = p.type.name if hasattr(p.type, 'name') else "Object"
                        params.append(f"{type_name} {p.name}")
                
                sig = f"{method.name}({', '.join(params)})"
                code = get_exact_source(source, method)
                
                if method.name == target_class_name:
                    members["constructors"].append({
                        "name": method.name,
                        "signature": sig,
                        "code": code
                    })
                else:
                    members["methods"].append({
                        "name": method.name,
                        "signature": sig,
                        "code": code
                    })
    return members

def extract_for_bug(project, bug_id, class_fqn):
    work_dir = os.path.expanduser(f"~/sccr/work/{project}-{bug_id}")
    src_dir = os.path.join(work_dir, "src/main/java")
    file_path = os.path.join(src_dir, class_fqn.replace(".", "/") + ".java")
    
    if not os.path.exists(file_path):
        print(f"File not found: {file_path}")
        return None

    target_class_name = class_fqn.split(".")[-1]
    tree, source = parse_java_file(file_path)
    
    if not tree:
        return None
        
    members = extract_class_members(tree, source, target_class_name)
    return members

if __name__ == "__main__":
    print("=== Extracting Lang-1 ===")
    members = extract_for_bug("Lang", "1", "org.apache.commons.lang3.math.NumberUtils")
    
    if members:
        print(f"Fields: {len(members['fields'])} | Constructors: {len(members['constructors'])} | Methods: {len(members['methods'])}")
        
        # Check the exact code of createInteger to verify it's not truncated
        for m in members["methods"]:
            if m["name"] == "createInteger":
                print("\n--- Verifying createInteger ---")
                print(m["code"])
                
        with open("data/Lang-1_members.json", "w") as f:
            json.dump(members, f, indent=2)
        print("\nSaved to data/Lang-1_members.json")
