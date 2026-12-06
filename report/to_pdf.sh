#!/bin/bash
# Convert the final .docx and .pptx to PDF with Microsoft Word / PowerPoint (macOS).
set -e
TOP="$(cd "$(dirname "$0")/../.." && pwd)"
WD="$HOME/Library/Containers/com.microsoft.Word/Data"
PD="$HOME/Library/Containers/com.microsoft.Powerpoint/Data"
osascript -e "tell application \"Microsoft Word\"
  open POSIX file \"$TOP/CSE881_Final_Report.docx\"
  delay 2
  set d to active document
  save as d file name \"$WD/report.pdf\" file format format PDF
  close d saving no
end tell"
cp "$WD/report.pdf" "$TOP/CSE881_Final_Report.pdf"
osascript -e "tell application \"Microsoft PowerPoint\"
  open POSIX file \"$TOP/CSE881_Final_Presentation.pptx\"
  delay 3
  set p to active presentation
  save p in POSIX file \"$PD/slides.pdf\" as save as PDF
  close p saving no
end tell"
cp "$PD/slides.pdf" "$TOP/CSE881_Final_Presentation.pdf"
echo converted
