$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

python -m pytest
researchos-pdf doctor
New-Item -ItemType Directory -Force -Path .smoke\papers | Out-Null
New-Item -ItemType Directory -Force -Path .smoke\output | Out-Null

@'
from pathlib import Path
import pymupdf
path = Path('.smoke/papers/demo.pdf')
doc = pymupdf.open()
for number, title in enumerate(['Introduction', 'Methods'], start=1):
    page = doc.new_page()
    page.insert_text((72, 72), title, fontsize=18)
    page.insert_textbox(
        pymupdf.Rect(72, 100, 520, 500),
        (f'This is page {number} of a born-digital smoke-test PDF. ' * 20),
        fontsize=11,
    )
doc.save(path)
doc.close()
print(path)
'@ | python

researchos-pdf extract .smoke\papers --output .smoke\output --fallback never --no-resume
researchos-pdf validate .smoke\output
