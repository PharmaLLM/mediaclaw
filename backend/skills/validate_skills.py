#!/usr/bin/env python3
import os, re, sys

skills_dir = "/Users/xg/Downloads/mediaclaw/backend/skills"
passed = 0
failed = 0

for skill_name in sorted(os.listdir(skills_dir)):
    skill_path = os.path.join(skills_dir, skill_name)
    if not os.path.isdir(skill_path):
        continue
    
    skill_file = os.path.join(skill_path, "SKILL.md")
    if not os.path.exists(skill_file):
        print(f"FAIL {skill_name}: SKILL.md not found")
        failed += 1
        continue
    
    with open(skill_file, 'r') as f:
        content = f.read()
    
    match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
    if not match:
        print(f"FAIL {skill_name}: no valid YAML frontmatter")
        failed += 1
        continue
    
    yaml_block = match.group(1)
    body = content[match.end():]
    
    name_match = re.search(r'^name:\s*(.+)$', yaml_block, re.MULTILINE)
    desc_match = re.search(r'^description:\s*(.+)$', yaml_block, re.MULTILINE)
    
    name = name_match.group(1).strip() if name_match else None
    desc = desc_match.group(1).strip() if desc_match else None
    
    issues = []
    if name != skill_name:
        issues.append(f"name mismatch: {name} != {skill_name}")
    if not desc:
        issues.append("missing description")
    elif len(desc) > 300:
        issues.append(f"description too long ({len(desc)} chars)")
    
    total_lines = content.count('\n') + 1
    body_lines = body.count('\n') + 1 if body else 0
    if total_lines > 500:
        issues.append(f"too many lines ({total_lines} > 500)")
    
    refs_dir = os.path.join(skill_path, "references")
    refs_count = 0
    if os.path.exists(refs_dir):
        refs_count = len([f for f in os.listdir(refs_dir) if os.path.isfile(os.path.join(refs_dir, f))])
    
    if issues:
        print(f"WARN {skill_name} ({total_lines} lines, {refs_count} refs): {'; '.join(issues)}")
        failed += 1
    else:
        print(f"OK   {skill_name} ({total_lines} lines, {refs_count} refs): name={name}, desc_len={len(desc)}")
        passed += 1

print(f"\nSummary: {passed} OK, {failed} WARN/FAIL, {passed+failed} total")
sys.exit(0 if failed == 0 else 1)
