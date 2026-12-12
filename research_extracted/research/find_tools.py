import re

with open(r'C:\Users\RAJ PATIL\Downloads\research\app.js', 'r', encoding='utf-8', errors='ignore') as f:
    content = f.read()

# Find occurrences of ==this.tool or ===this.tool
matches = re.finditer(r'["\']([a-zA-Z0-9_\-]+)["\']\s*===?\s*this\.tool|this\.tool\s*===?\s*["\']([a-zA-Z0-9_\-]+)["\']', content)
tools_found = set()
for m in matches:
    t = m.group(1) or m.group(2)
    tools_found.add(t)

print("Tools found via this.tool checks:")
for t in sorted(tools_found):
    print(" ", t)

# Also search for "getToolOptions" context
pos = content.find('getToolOptions')
if pos != -1:
    print("\n--- getToolOptions surrounding code ---")
    print(content[pos-500:pos+1500])
