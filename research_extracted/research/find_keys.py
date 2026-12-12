import re

with open(r'C:\Users\RAJ PATIL\Downloads\research\app.js', 'r', encoding='utf-8', errors='ignore') as f:
    content = f.read()

# Let's search for .setOption or this.options[
matches = re.finditer(r'this\.options\[["\']?([a-zA-Z0-9_\-]+)["\']?\]\s*=', content)
keys = set()
for m in matches:
    keys.add(m.group(1))

print("Tool option property keys found in app.js:")
for k in sorted(keys):
    print(" ", k)

matches2 = re.finditer(r'setOption\(["\']([a-zA-Z0-9_\-]+)["\']\s*,\s*([^)]+)\)', content)
keys2 = set()
for m in matches2:
    keys2.add((m.group(1), m.group(2)[:40]))

print("\nsetOption calls found:")
for k, v in sorted(keys2):
    print(f"  {k} -> {v}")
