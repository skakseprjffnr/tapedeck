"""Static checks for windows/build.ps1 and windows/tapedeck.iss (no PowerShell here)."""
import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import re, sys
src = open(os.path.join(ROOT, "windows", "build.ps1"), encoding="utf-8").read()

# Strip comments and strings so the structure can be checked
code, i, n, problems = [], 0, len(src), []
while i < n:
    c = src[i]
    if src.startswith("<#", i):
        j = src.index("#>", i) + 2; i = j; continue
    if c == "#":
        j = src.find("\n", i); i = n if j < 0 else j; continue
    if src.startswith('@"', i) and src[i + 2] in "\r\n":
        j = src.index('\n"@', i) + 3; code.append('""'); i = j; continue
    if c == "'":
        j = i + 1
        while True:
            j = src.index("'", j)
            if src.startswith("''", j): j += 2; continue
            break
        code.append("''"); i = j + 1; continue
    if c == '"':
        j = i + 1
        while src[j] != '"' or src[j - 1] == "`":
            j += 1
        code.append('""'); i = j + 1; continue
    code.append(c); i += 1
bare = "".join(code)

for open_, close in ("{}", "()", "[]"):
    depth = 0
    for ch in bare:
        depth += (ch == open_) - (ch == close)
        if depth < 0: problems.append(f"unbalanced {open_}{close}"); break
    if depth: problems.append(f"{open_}{close} off by {depth}")
for token, why in ((r"\?\?", "?? needs PowerShell 7"), (r"\?\.", "?. needs PowerShell 7"),
                   (r"&&|\|\|", "&& and || need PowerShell 7"), (r"\s\?\s.*\s:\s", "ternary needs PowerShell 7"),
                   (r"-Parallel", "-Parallel needs PowerShell 7")):
    if re.search(token, bare): problems.append(why)
defined = set(re.findall(r"^function ([\w-]+)", src, re.M))
used = set(re.findall(r"^\s*(Step|Invoke-Native|Get-File)\b", src, re.M)) | set(re.findall(r"\b(Invoke-Native|Get-File)\b", bare))
for name in used - defined: problems.append(f"{name} used but not defined")
for call in re.findall(r"Invoke-Native\s+([^\n]+)", bare):
    if "@(" not in call and not call.rstrip().endswith("@("):
        problems.append(f"Invoke-Native call without an argument array: {call[:60]}")
if not re.search(r'^\$ErrorActionPreference = "Stop"', src, re.M): problems.append("no Stop on errors")
for step in ("PyInstaller", "yt-dlp.exe", "deno-x86_64-pc-windows-msvc.zip", "mpv-winbuild-cmake",
             "Compress-Archive", "ISCC.exe", "tapedeck.iss", "--windowed", "--icon"):
    if step not in src: problems.append(f"missing step: {step}")
print("build.ps1:", "OK" if not problems else problems,
      f"({len(src.splitlines())} lines, functions: {', '.join(sorted(defined))})")

iss = open(os.path.join(ROOT, "windows", "tapedeck.iss"), encoding="utf-8").read()
sections = re.findall(r"^\[(\w+)\]", iss, re.M)
issues = [s for s in ("Setup", "Tasks", "Files", "Icons", "Run") if s not in sections]
for key in ("AppId={{", "PrivilegesRequired=lowest", "DefaultDirName={autopf}\\Tapedeck",
            "OutputBaseFilename=Tapedeck-{#AppVersion}-windows-setup", "SetupIconFile=tapedeck.ico",
            'Source: "{#SourceDir}\\*"', "recursesubdirs", '{autoprograms}\\Tapedeck', "#ifndef AppVersion"):
    if key not in iss: issues.append(f"missing {key}")
if iss.count("#ifndef") != iss.count("#endif"): issues.append("#ifndef/#endif mismatch")
print("tapedeck.iss:", "OK" if not issues else issues, "sections:", sections)
sys.exit(1 if problems or issues else 0)
