import re

with open(r'C:\Users\RAJ PATIL\Downloads\research\app.js', 'r', encoding='utf-8', errors='ignore') as f:
    content = f.read()

for match in re.finditer(r'/upload', content):
    start = max(0, match.start() - 300)
    end = min(len(content), match.end() + 300)
    print("--- /upload context ---")
    print(content[start:end])
    print("=" * 60)
