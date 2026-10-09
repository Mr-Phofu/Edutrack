Compile the EduTrack meeting briefing (LaTeX)
==============================================

This folder is documentation only. It is not a Django template and is not
part of the running site.

File:
  edutrack-meeting-briefing.tex

Needs a standard TeX install (MiKTeX or TeX Live) with:
  article, geometry, hyperref, booktabs, listings, enumitem
  (all of these ship with a normal full install)

Option A — pdflatex (run twice so the table of contents resolves):

  cd "C:\Users\Excalibur\Desktop\CMPG FINAL WEB PROJECT\EduTrack-complete-DO-NOT-PUSH\docs"
  pdflatex edutrack-meeting-briefing.tex
  pdflatex edutrack-meeting-briefing.tex

Option B — latexmk:

  cd "C:\Users\Excalibur\Desktop\CMPG FINAL WEB PROJECT\EduTrack-complete-DO-NOT-PUSH\docs"
  latexmk -pdf edutrack-meeting-briefing.tex

Output:
  edutrack-meeting-briefing.pdf

On Windows with MiKTeX, if pdflatex is not on PATH, open the .tex file in
TeXworks / TeXstudio and click Typeset (pdfLaTeX).
