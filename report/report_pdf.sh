#!/bin/bash
# Convert the final report to PDF with Microsoft Word (macOS); closes only this document.
TOP="$(cd "$(dirname "$0")/../.." && pwd)"
osascript -e "tell application \"Microsoft Word\"
open POSIX file \"$TOP/CSE881_Final_Report.docx\"
delay 3
save as active document file name \"$TOP/CSE881_Final_Report.pdf\" file format format PDF
close active document saving no
end tell"
