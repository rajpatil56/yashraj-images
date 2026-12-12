import re

with open(r'C:\Users\RAJ PATIL\Downloads\research\app.js', 'r', encoding='utf-8', errors='ignore') as f:
    content = f.read()

# Search for getOptions or getProcessParams
matches = re.finditer(r'\.prototype\.(getOptions|getProcessParams|process|setOptions|getDefaultOptions)\s*=\s*function', content)
print("Matches found:")
for m in matches:
    start = max(0, m.start() - 50)
    end = min(len(content), m.end() + 300)
    print(content[start:end])
    print("-" * 60)
