# PyInstaller spec: freezes the server into dist/carrel-server/, which the
# desktop app ships in its resources. A folder rather than one file, so it
# starts without unpacking itself each time. Build with `npm run server:freeze`
# from app/.
from PyInstaller.utils.hooks import collect_submodules

a = Analysis(
    ["entry.py"],
    # uvicorn loads the app ("carrel.app:create_app") and its own protocol and
    # loop modules by name, which static analysis can't see.
    hiddenimports=collect_submodules("carrel") + collect_submodules("uvicorn"),
    excludes=["tkinter"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="carrel-server",
    console=True,
)
coll = COLLECT(exe, a.binaries, a.datas, name="carrel-server")
