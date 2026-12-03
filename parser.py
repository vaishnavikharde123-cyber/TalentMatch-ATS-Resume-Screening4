from pathlib import Path
import fitz
from docx import Document
def extract_resume_text(path):
 p=Path(path); ext=p.suffix.lower()
 if ext==".pdf":
  with fitz.open(p) as pdf:return "\n".join(page.get_text("text") for page in pdf)
 if ext==".docx":
  d=Document(p); parts=[x.text for x in d.paragraphs]
  for table in d.tables:
   for row in table.rows:parts.append(" ".join(cell.text for cell in row.cells))
  return "\n".join(parts)
 if ext==".txt":return p.read_text(encoding="utf-8",errors="ignore")
 raise ValueError("Unsupported file type")
