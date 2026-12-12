from bs4 import BeautifulSoup
import re
import json

with open(r'C:\Users\RAJ PATIL\Downloads\research\merge_pdf.html', 'r', encoding='utf-8', errors='ignore') as f:
    html = f.read()

soup = BeautifulSoup(html, 'html.parser')

print("--- SCRIPT TAGS ---")
for i, s in enumerate(soup.find_all('script')):
    if s.get('src'):
        print(f"[{i}] SRC: {s['src']}")
    else:
        text = s.string or ""
        print(f"[{i}] INLINE ({len(text)} chars):")
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        for line in lines[:10]:
            print("   ", line[:100])
