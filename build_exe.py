#!/usr/bin/env python3
"""
Build standalone .exe for STL to STEP Converter using PyInstaller.

Usage:
    python build_exe.py

Output:
    dist/STL to STEP Converter.exe  (~120-150 MB, self-contained)
"""

import os
import sys
import shutil
import subprocess
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent
APP_NAME = 'STL to STEP Converter'
GUI_SCRIPT = 'stl_to_step_gui.py'
CONVERTER_SCRIPT = 'stl_to_step.py'
ICON = None  # TODO: add .ico path if available


def find_ocp_dll_dir() -> Path | None:
    """Find the cadquery_ocp.libs directory with OpenCASCADE DLLs."""
    import site
    for sp in site.getsitepackages():
        d = Path(sp) / 'cadquery_ocp.libs'
        if d.is_dir():
            return d
    return None


def find_ocp_package() -> Path | None:
    """Find the OCP Python package directory."""
    import site
    for sp in site.getsitepackages():
        d = Path(sp) / 'OCP'
        if d.is_dir() and (d / '__init__.py').is_file():
            return d
    return None


def build() -> None:
    os.chdir(PROJECT_DIR)
    print(f'Building in: {PROJECT_DIR}')

    # ── Clean ───────────────────────────────────────────────────────────
    for d in ['build', 'dist', '__pycache__']:
        p = PROJECT_DIR / d
        if p.exists():
            print(f'Cleaning: {p}')
            shutil.rmtree(p)

    # Remove old .spec
    spec = PROJECT_DIR / f'{APP_NAME}.spec'
    if spec.exists():
        spec.unlink()

    # ── Dependency checks ───────────────────────────────────────────────
    print('\nChecking dependencies...')

    # PyInstaller
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print('Installing PyInstaller...')
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'pyinstaller'])

    # OCP DLL directory
    dll_dir = find_ocp_dll_dir()
    if not dll_dir:
        print('ERROR: cadquery_ocp.libs not found. Install with: pip install cadquery')
        sys.exit(1)
    print(f'OCP DLL dir: {dll_dir}')

    # OCP package
    ocp_pkg = find_ocp_package()
    if not ocp_pkg:
        print('ERROR: OCP package not found.')
        sys.exit(1)
    print(f'OCP package: {ocp_pkg}')

    # Converter script
    conv = PROJECT_DIR / CONVERTER_SCRIPT
    if not conv.is_file():
        print(f'ERROR: {CONVERTER_SCRIPT} not found in {PROJECT_DIR}')
        sys.exit(1)

    # GUI script
    gui = PROJECT_DIR / GUI_SCRIPT
    if not gui.is_file():
        print(f'ERROR: {GUI_SCRIPT} not found in {PROJECT_DIR}')
        sys.exit(1)

    # ── Build PyInstaller command ────────────────────────────────────────
    cmd = [
        sys.executable, '-m', 'PyInstaller',
        '--onefile',
        '--windowed',
        '--name', APP_NAME,
        '--clean',

        # Bundle the converter module
        '--add-data', f'{CONVERTER_SCRIPT};.',

        # Bundle ALL OpenCASCADE DLLs
        '--add-binary', f'{dll_dir}/*;cadquery_ocp.libs/',

        # Collect the entire OCP package (hundreds of Python sub-modules)
        '--collect-all', 'OCP',

        # Explicit hidden imports for modules that PyInstaller may miss
        '--hidden-import', 'OCP.StlAPI',
        '--hidden-import', 'OCP.STEPControl',
        '--hidden-import', 'OCP.TopoDS',
        '--hidden-import', 'OCP.IFSelect',
        '--hidden-import', 'OCP.BRepMesh',
        '--hidden-import', 'OCP.BRepBuilderAPI',
        '--hidden-import', 'OCP.BRepLib',
        '--hidden-import', 'OCP.ShapeUpgrade',
        '--hidden-import', 'OCP.TopAbs',
        '--hidden-import', 'OCP.TopExp',
        '--hidden-import', 'OCP.TopTools',
        '--hidden-import', 'OCP.TColgp',
        '--hidden-import', 'OCP.gp',
        '--hidden-import', 'OCP.BRep',
        '--hidden-import', 'OCP.Poly',
        '--hidden-import', 'OCP.TCollection',
        '--hidden-import', 'OCP.NCollection',
        '--hidden-import', 'OCP.Standard',

        # GUI deps
        '--hidden-import', 'customtkinter',
        '--hidden-import', 'PIL._tkinter_finder',

        # Exclude heavy optional modules to reduce size
        '--exclude-module', 'matplotlib',
        '--exclude-module', 'numpy',
        '--exclude-module', 'scipy',
        '--exclude-module', 'pandas',
        '--exclude-module', 'vtk',
        '--exclude-module', 'trame',
        '--exclude-module', 'wslink',
    ]

    if ICON:
        cmd += ['--icon', ICON]

    cmd.append(GUI_SCRIPT)

    print(f'\nRunning PyInstaller...')
    print(' '.join(cmd))
    print()

    result = subprocess.run(cmd, cwd=str(PROJECT_DIR))
    if result.returncode != 0:
        print(f'\nPyInstaller failed with exit code {result.returncode}')
        sys.exit(result.returncode)

    # ── Verify ───────────────────────────────────────────────────────────
    exe = PROJECT_DIR / 'dist' / f'{APP_NAME}.exe'
    if exe.is_file():
        size_mb = exe.stat().st_size / (1024 * 1024)
        print(f'\n{"=" * 60}')
        print(f'BUILD SUCCESSFUL')
        print(f'{"=" * 60}')
        print(f'  {exe}')
        print(f'  Size: {size_mb:.1f} MB')
        print(f'  Double-click to run — no Python or dependencies needed.')
        print(f'{"=" * 60}')
    else:
        print(f'\nERROR: .exe not found at {exe}')
        sys.exit(1)


if __name__ == '__main__':
    build()
