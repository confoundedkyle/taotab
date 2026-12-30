"""Regenerate the standalone Lite HTML's embedded recovery helper and UI."""
import json
from pathlib import Path
root=Path(__file__).resolve().parent
html=root.parent/"index.html"
source=html.read_text()
start=source.index("const ATS_CONNECTOR_SOURCE=")
end=source.rindex("login();\n\n</script>")
def js_string(p):
    return json.dumps(p.read_text(),ensure_ascii=True).replace("<","\\u003c")
html.write_text(source[:start]+f"const ATS_CONNECTOR_SOURCE={js_string(root/'recover.py')};\nconst ATS_PACKAGE_README={js_string(root/'README.txt')};\n"+(root/"ui.js").read_text()+"\n"+source[end:])
print("Embedded ATS recovery assets synchronized.")
