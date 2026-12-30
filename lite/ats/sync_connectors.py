"""Synchronize additional adapter implementations into the standalone standard-library helper."""
from pathlib import Path
root=Path(__file__).resolve().parent
p=root/"recover.py";s=p.read_text();a=s.index("# BEGIN EXPANDED ADAPTERS");b=s.index("# END EXPANDED ADAPTERS")
p.write_text(s[:a]+"# BEGIN EXPANDED ADAPTERS\n"+(root/"expanded.py").read_text()+"\n"+s[b:])
