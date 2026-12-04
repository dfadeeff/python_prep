from pathlib import Path
from datetime import datetime


def list_documents(file_type=None, name_contains=None, limit=20):
    folder = Path.home() / "Downloads"
    matches = []

    for p in folder.iterdir():
        if not p.is_file() or p.name.startswith("."):
            continue
        if file_type and file_type != "any" and p.suffix.lower() != f".{file_type}":
            continue
        if name_contains and name_contains.lower() not in p.name.lower():
            continue
        matches.append(p)
    matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    files = []
    for p in matches[:limit]:
        st = p.stat()
        files.append({
            "name": p.name,
            "size_kb": round(st.st_size / 1024, 1),
            "modified": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d"),
        })
    return {"total_matches": len(matches), "files": files}


TOOL_FUNCTIONS = {"list_documents": list_documents}
