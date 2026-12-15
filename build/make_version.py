# -*- coding: utf-8 -*-
"""EXE 파일 속성(자세히 탭)에 제작자·버전을 넣는 파일 생성. GitHub Actions에서 실행."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import credits as c  # noqa: E402

v = [int(x) for x in c.VERSION.split(".")] + [0] * (4 - len(c.VERSION.split(".")))
text = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={tuple(v)}, prodvers={tuple(v)}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('041204B0', [
      StringStruct('CompanyName', 'TRL Racing (TorqueLINE Racing)'),
      StringStruct('FileDescription', '{c.APP_NAME}'),
      StringStruct('FileVersion', '{c.VERSION}'),
      StringStruct('InternalName', '{c.EXE_NAME}'),
      StringStruct('LegalCopyright', '{c.COPYRIGHT} / Discord {c.DISCORD} / iRacing {c.IRACING_NAME}'),
      StringStruct('OriginalFilename', '{c.EXE_NAME}.exe'),
      StringStruct('ProductName', '{c.APP_NAME}'),
      StringStruct('ProductVersion', '{c.VERSION}')])]),
    VarFileInfo([VarStruct('Translation', [0x0412, 1200])])
  ]
)
"""
out = Path(__file__).resolve().parent / "version_info.txt"
out.write_text(text, encoding="utf-8")
print(f"version file: {out} ({c.VERSION})")
