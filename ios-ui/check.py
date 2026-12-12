"""Validate the presentation-only change against the pinned MAZEN-ST source."""
import difflib
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent.parent
APP = "ios/App/GarlicTransferApp.swift"
AR = "ios/App/Resources/ar.lproj/Localizable.strings"
OLD = 'Label(LocalizedStringKey(model.pairing ? "Pairing…" : "Pair PS5"),systemImage:"link").frame(maxWidth:.infinity)'
NEW = '''Label(
                                LocalizedStringKey(model.pairing ? "Pairing…" : (model.uploadConsolePaired ? "Re-Pair PS5" : "Pair PS5")),
                                systemImage: model.uploadConsolePaired && !model.pairing ? "arrow.clockwise" : "link"
                            ).frame(maxWidth: .infinity)'''
KEYS = {
    "Re-Pair PS5": "إعادة اقتران PS5",
    "Pairing…": "جارٍ الاقتران…",
    "Cancel pairing": "إلغاء الاقتران الجاري",
    "Pairing Status": "حالة الاقتران",
}
def require(condition, message):
    if not condition:
        raise SystemExit(message)
def extract_text(z, suffix):
    names = [n for n in z.namelist() if n.endswith("/" + suffix)]
    require(len(names) == 1, f"Unexpected archive member: {suffix}")
    return z.read(names[0]).decode("utf-8")

with tempfile.TemporaryDirectory(prefix="mazen-ui-") as temp:
    target = Path(temp)
    with zipfile.ZipFile(ROOT / "MAZEN-ST-Source.zip") as source:
        original = {f: extract_text(source, f) for f in (APP, AR)}
        identity = extract_text(source, "ios/project.yml")
    require("CFBundleDisplayName: MAZEN ST" in identity and "dev.mazenst.ios" in identity, "Unexpected app identity")
    require(original[APP].count(OLD) == 1, "Unexpected pairing label in source")
    expected = {APP: original[APP].replace(OLD, NEW), AR: original[AR].rstrip("\n") + "\n"}
    for key, value in KEYS.items():
        if not re.search(r"(?m)^\s*" + re.escape(f'"{key}"') + r"\s*=", original[AR]):
            expected[AR] += f'"{key}" = "{value}";\n'
    patch = ROOT / "ios-ui/mazen-ios-presentation.patch"
    if sys.argv[1:] == ["--generate"]:
        patch.write_text("".join("".join(difflib.unified_diff(
            original[p].splitlines(keepends=True), expected[p].splitlines(keepends=True), "a/"+p, "b/"+p
        )) for p in (APP, AR)), encoding="utf-8")
    for file,text in original.items():
        (target/file).parent.mkdir(parents=True, exist_ok=True)
        (target/file).write_bytes(text.encode("utf-8"))
    paths = sorted(re.findall(r"^\+\+\+ b/(.+)$", patch.read_text(encoding="utf-8"),re.M))
    require(paths == sorted([APP, AR]),"Patch touched non-presentation files")
    subprocess.run(["git","apply","--check",str(patch)],cwd=target,check=True)
    subprocess.run(["git","apply",str(patch)],cwd=target,check=True)
    for path,value in expected.items():
        require((target/path).read_bytes()==value.encode("utf-8"),f"Unexpected edits to {path}")
    require(expected[APP].count("Button { model.pairConsole() } label: {") ==
            original[APP].count("Button { model.pairConsole() } label: {") == 1,"Button action changed")
    print("PASS: the two-file UI overlay applies; Arabic labels, original action, and app identity verified.")
