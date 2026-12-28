#!/usr/bin/env python3
"""Test the skill progressive loading mechanism"""
import sys
sys.path.insert(0, '/Users/xg/Downloads/mediaclaw/backend')

from services.skill_loader import skill_loader

print("=== L1 Layer: Skill Directory ===")
skills = skill_loader.list_skills()
for s in skills:
    print(f"  [{s.name}] ({s.token_estimate} tokens)")
total = skill_loader.get_total_l1_token_estimate()
print(f"Total L1 tokens: ~{total}")
print()

print("=== L2 Layer: Activate pharma-compliance-reviewer ===")
content = skill_loader.activate_skill("pharma-compliance-reviewer")
if content:
    print(f"  Body lines: {content.total_lines}")
    print(f"  References available: {content.references_available}")
    print(f"  First 80 chars of body: {content.body[:80]}...")
print()

print("=== L3 Layer: Load reference resource ===")
resource = skill_loader.load_resource("pharma-compliance-reviewer", "references/banned-words.md")
if resource:
    print(f"  Size: {resource.size_bytes} bytes, {resource.lines} lines")
    print(f"  First 80 chars: {resource.content[:80]}...")
print()

print("=== Skill Info: medical-content-creator ===")
info = skill_loader.get_skill_info("medical-content-creator")
print(f"  Directory: {info.get('directory')}")
print(f"  References: {len(info.get('references', []))} files")
print(f"  Assets: {len(info.get('assets', []))} files")
print()

print("=== Cache Check ===")
content2 = skill_loader.activate_skill("pharma-compliance-reviewer")
print(f"  Cache reuse: {content is content2}")
print()

print("=== Verification Summary ===")
l1_count = len(skills)
print(f"L1 skills discovered: {l1_count}")
print(f"L1 token estimate: ~{total} tokens")
print(f"L2 activation cache hits: {len(skill_loader._content_cache)}")
print(f"L3 resource cache hits: {len(skill_loader._resource_cache)}")

if l1_count == 10:
    print("\n✅ All 10 skills loaded successfully!")
else:
    print(f"\n⚠️ Expected 10 skills, got {l1_count}")
