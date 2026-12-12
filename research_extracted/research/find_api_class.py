import re

with open(r'C:\Users\RAJ PATIL\Downloads\research\app.js', 'r', encoding='utf-8', errors='ignore') as f:
    content = f.read()

# Search for the definition of c.prototype.getSubdomain or c.prototype.query
pos = content.find('.prototype.getSubdomain')
if pos != -1:
    start = max(0, pos - 1500)
    end = min(len(content), pos + 1500)
    print("Found API class:")
    print(content[start:end])
else:
    print("Not found")
