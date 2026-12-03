from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle
from reportlab.lib.units import mm
def build_report(c):
 p=Path("reports")/f"candidate_{c.id}_report.pdf"; s=getSampleStyleSheet()
 story=[Paragraph("TalentMatch ATS – Candidate Report",s["Title"]),Spacer(1,8*mm),
 Paragraph(f"<b>Candidate:</b> {c.name}",s["BodyText"]),Paragraph(f"<b>Email:</b> {c.email}",s["BodyText"]),
 Paragraph(f"<b>Match score:</b> {c.score}%",s["Heading2"])]
 t=Table([["Matched skills",c.matched or "None"],["Missing skills",c.missing or "None"]],colWidths=[42*mm,125*mm])
 t.setStyle(TableStyle([("BACKGROUND",(0,0),(0,-1),colors.HexColor("#EAF0FA")),
 ("GRID",(0,0),(-1,-1),.5,colors.HexColor("#CCD5E2")),("PADDING",(0,0),(-1,-1),8)]))
 story += [t,Spacer(1,8*mm),Paragraph("Decision-support only. Not a validated measure of candidate quality or a sole hiring criterion.",s["Italic"])]
 SimpleDocTemplate(str(p),pagesize=A4).build(story);return str(p)
