from bs4 import BeautifulSoup

with open(r'C:\Users\RAJ PATIL\Downloads\research\merge_pdf.html', 'r', encoding='utf-8', errors='ignore') as f:
    html = f.read()

soup = BeautifulSoup(html, 'html.parser')

scripts = soup.find_all('script')
print(f"Total script tags: {len(scripts)}")
for i, s in enumerate(scripts):
    src = s.get('src')
    if src:
        print(f"[{i}] SRC: {src}")
    else:
        text = s.string or ""
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        first_few = " | ".join(lines[:3])
        print(f"[{i}] INLINE ({len(text)} chars): {first_few[:120].encode('ascii', 'replace').decode('ascii')}")
