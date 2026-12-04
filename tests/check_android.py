import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import re, glob, os
root = os.path.join(ROOT, "android", "app", "src", "main", "java", "app", "tapedeck", "player")
def scan(code):
    out, i, n = [], 0, len(code)
    while i < n:
        c = code[i]
        if code.startswith("//", i):
            j = code.find("\n", i); i = n if j < 0 else j
        elif code.startswith("/*", i):
            i = code.index("*/", i) + 2
        elif c == '"':
            j = i + 1
            while code[j] != '"':
                if code[j] == "\\": j += 2; continue
                if code.startswith("${", j):
                    depth, k = 1, j + 2
                    while depth:
                        depth += {"{": 1, "}": -1}.get(code[k], 0); k += 1
                    out.append(" " + code[j + 2:k - 1] + " "); j = k; continue
                j += 1
            out.append('""'); i = j + 1
        elif c == "'":
            j = code.index("'", i + (3 if code[i + 1] == "\\" else 2) - 1); out.append("' '"); i = j + 1
        else:
            out.append(c); i += 1
    return "".join(out)
files = {os.path.basename(f): open(f).read() for f in sorted(glob.glob(root + "/*.kt"))}
if len(files) < 8:  # a wrong folder would otherwise "pass" with nothing checked
    print(f"Found only {len(files)} Kotlin files in {root}"); raise SystemExit(1)
declared = set()
for code in files.values():
    declared |= set(re.findall(r"\b(?:class|object|interface|fun|val|var|typealias)\s+(?:[A-Za-z_.]+\.)?([A-Za-z_]\w*)", code))
builtin = set("""String Int Long Boolean Float Double Char Byte Unit Any Nothing Array ByteArray List MutableList Map
MutableMap Set HashSet HashMap ArrayList Pair Triple Exception RuntimeException IllegalArgumentException
IllegalStateException Regex Charsets System Result Comparable Iterable Sequence Throwable OptIn Synchronized
Number Thread
Volatile Suppress JvmStatic R Collection MutableSet MutableCollection Iterator ArrayDeque RegexOption Runtime""".split())
problems = 0
for name, code in files.items():
    clean = scan(code)
    stack, nested = [], True
    for ch in clean:
        if ch in "({[": stack.append(ch)
        elif ch in ")}]":
            if not stack or "({["[")}]".index(ch)] != stack.pop(): nested = False; break
    nested = nested and not stack
    imports = re.findall(r"^import\s+([\w.]+)", code, re.M)
    aliases = dict(re.findall(r"^import\s+([\w.]+)\s+as\s+(\w+)", code, re.M))
    imported = {aliases.get(i, i.rsplit(".", 1)[-1]) for i in imports}
    body = re.sub(r"^(package|import)\s.*$", "", clean, flags=re.M)
    used = set(re.findall(r"(?<![\w.])([A-Z]\w*)\b", body)) - set(re.findall(r"\.\s*([A-Z]\w*)", body))
    missing = sorted(u for u in used if u not in imported | declared | builtin and not u.isupper())
    unused = sorted(i for i in imported if not re.search(r"\b%s\b" % re.escape(i), body) and i not in ("getValue", "setValue"))
    dupes = sorted({i for i in imports if imports.count(i) > 1})
    ok = nested and not missing and not dupes
    problems += not ok
    print(f"{name:20} {len(imports):3} imports  {'nested ok' if nested else 'BRACKETS'}  missing: {missing or '-'}  unused: {unused or '-'}  duplicates: {dupes or '-'}")
print("PROBLEMS:", problems)
