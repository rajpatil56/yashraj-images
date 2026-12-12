from bs4 import BeautifulSoup
import re
import json

with open(r"C:\Users\RAJ PATIL\Downloads\research\html_to_pdf.html", "r", encoding="utf-8", errors="ignore") as f:
    html = f.read()

# find htmlpdf script configs or inputs
soup = BeautifulSoup(html, "html.parser")
inputs = soup.find_all(["input", "select"])
print("Inputs in html_to_pdf:")
for inp in inputs:
    print(f"  name={inp.get('name')} id={inp.get('id')} value={inp.get('value')} type={inp.get('type')}")

# search for options in script
matches = re.findall(r'(\b(view_width|view_height|page_size|page_orientation|page_margin|delay|navigation_timeout|single_page|remove_popups)\b[^\n,;]*)', html)
print("\nHTML to PDF options matches:")
for m in matches:
    print(" ", m[0])
