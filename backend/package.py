"""Build a secret-free AWS CLI package without touching AWS."""
import hashlib
from pathlib import Path
import shutil
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
FILES = tuple("backend/" + module + ".py" for module in (
    "__init__", "core", "feeds", "planner", "ranker", "schedule", "server", "storage", "locations"
)) + ("fixtures/replay.json", "fixtures/schedule.csv")


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    archive = output / "campus-chalo.zip"
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as bundle:
        for name in FILES:
            source = ROOT / name
            if source.resolve() != source:
                raise ValueError("Refusing linked source")
            if name.endswith(".py"):
                compile(source.read_bytes(), name, "exec")
            bundle.write(source, name)
    with ZipFile(archive) as bundle:
        if bundle.testzip() or set(bundle.namelist()) != set(FILES):
            raise ValueError("Package integrity check failed")
    shutil.copyfile(ROOT / "backend/template.yaml", output / "template.yaml")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (output / "SHA256SUMS").write_text(digest + "  campus-chalo.zip\n", encoding="ascii")
    return archive


if __name__ == "__main__":
    print(build(ROOT / ".aws-sam" / "campus-chalo-dev"))
