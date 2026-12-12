import re

with open(r'C:\Users\RAJ PATIL\Downloads\research\app.js', 'r', encoding='utf-8', errors='ignore') as f:
    content = f.read()

pos = content.find('.prototype.getSubdomain')
start = max(0, pos - 4000)
end = min(len(content), pos + 4000)

with open(r'C:\Users\RAJ PATIL\Downloads\research\api_class_dump.js', 'w', encoding='utf-8') as f_out:
    f_out.write(content[start:end])

print(f"Dumped {end - start} characters around API class to api_class_dump.js")
