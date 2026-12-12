import re

with open(r'C:\Users\RAJ PATIL\Downloads\research\app.js', 'r', encoding='utf-8', errors='ignore') as f:
    content = f.read()

for match in re.finditer(r'processManager', content):
    start = max(0, match.start() - 200)
    end = min(len(content), match.end() + 400)
    print("--- processManager context ---")
    print(content[start:end])
    print("=" * 60)
