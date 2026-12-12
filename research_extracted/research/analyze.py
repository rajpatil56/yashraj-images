import re
import json

with open(r'C:\Users\RAJ PATIL\Downloads\research\app.js', 'r', encoding='utf-8', errors='ignore') as f:
    content = f.read()

# Check for task / tool / server / worker patterns
print(f"File size: {len(content)} chars")

# Search for tool names / tasks
task_matches = re.findall(r'task["\']?\s*:\s*["\']([a-zA-Z0-9_\-]+)["\']', content)
print(f"Task matches: {set(task_matches)}")

# Search for endpoints like /v1/ or server URLs
endpoints = re.findall(r'https?://[a-zA-Z0-9.\-_/]+', content)
filtered_endpoints = [e for e in set(endpoints) if 'ilovepdf' in e]
print("\niLovePDF Endpoints/URLs:")
for e in sorted(filtered_endpoints)[:40]:
    print(" ", e)

# Search for file upload parameters or formData appends
form_appends = re.findall(r'append\(["\']([a-zA-Z0-9_\-]+)["\']', content)
print(f"\nFormData append keys ({len(set(form_appends))}): {sorted(list(set(form_appends)))}")

# Look for tool configuration objects or function names
tool_configs = re.findall(r'tool["\']?\s*:\s*["\']([a-zA-Z0-9_\-]+)["\']', content)
print(f"\nTool config names ({len(set(tool_configs))}): {sorted(list(set(tool_configs)))}")
