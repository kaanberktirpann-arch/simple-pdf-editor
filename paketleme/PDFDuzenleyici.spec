# -*- mode: python ; coding: utf-8 -*-
# PDF Düzenleyici - exe paketleme ayarı (PyInstaller)
# Geliştiren: Kaan Tırpan
# Kullanım: NASIL.txt
# Yollar bu dosyanın yerine göre bulunur (proje klasörü = paketleme'nin bir üstü),
# başka bilgisayarda yol düzeltmek gerekmez.
import os
from PyInstaller.utils.hooks import collect_all, collect_dynamic_libs, collect_submodules

PROJE = os.path.dirname(SPECPATH)

# logo isteğe bağlı (v4.0): klasörde varsa pakete girer (logolu sürüm), yoksa logosuz paket
datas = [(os.path.join(PROJE, f), '.') for f in ('ikon.ico', 'logo.png', 'logo_2x.png')
         if os.path.exists(os.path.join(PROJE, f))]
binaries = []
hiddenimports = ['PIL.Image',           # kaşe çevirme (resim döndürme) için
                 'dil_en']              # İngilizce yazılar (v3.9)
tmp_ret = collect_all('tkinterdnd2')    # pencereye sürükle-bırak için
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
# taranmış PDF'te arama: Windows yazı tanıma (OCR)
binaries += collect_dynamic_libs('winrt')
hiddenimports += collect_submodules('winrt')


a = Analysis(
    [os.path.join(PROJE, 'pdf_duzenleyici.py')],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='PDFDuzenleyici',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[os.path.join(PROJE, 'ikon.ico')],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='PDFDuzenleyici',
)
