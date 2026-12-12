import re

with open(r'C:\Users\RAJ PATIL\Downloads\research\app.js', 'r', encoding='utf-8', errors='ignore') as f:
    content = f.read()

# Let's search for occurrences of service.ilovepdf.com
for match in re.finditer(r'service\.ilovepdf\.com', content):
    start = max(0, match.start() - 200)
    end = min(len(content), match.end() + 300)
    print("--- service.ilovepdf.com context ---")
    print(content[start:end])
    print()

# Let's search for "v1/"
for match in re.finditer(r'/v1/[a-zA-Z0-9_\-]+', content):
    start = max(0, match.start() - 100)
    end = min(len(content), match.end() + 100)
    print("--- /v1/ context ---")
    print(content[start:end])
    print()
