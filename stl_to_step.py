#!/usr/bin/env python3
"""
STL to STEP Converter
Reads binary/ASCII STL files and writes STEP files (AP214).
Uses OpenCASCADE Technology via cadquery-ocp bindings.

Usage:
    python stl_to_step.py model.stl                    # outputs model.step
    python stl_to_step.py model.stl -o result.step     # custom output
    python stl_to_step.py *.stl -o ./step_output/      # batch mode
    python stl_to_step.py model.stl --info             # show STL info only

Licence: MIT
"""

import os
import sys
import argparse
from pathlib import Path

# =============================================================================
# DLL bootstrap — MUST run before any OCP import
# =============================================================================

def _bootstrap_ocp_dlls() -> None:
    """Add OpenCASCADE DLL directory to the DLL search path.

    Works in three environments:
    1. Development (pip install): cadquery_ocp.libs/ in site-packages
    2. PyInstaller onefile: extracted alongside the .exe in sys._MEIPASS
    3. PyInstaller onedir: same as dev but relative to the bundle
    """
    # Already bootstrapped?
    if getattr(_bootstrap_ocp_dlls, '_done', False):
        return

    # Try PyInstaller bundle first
    if getattr(sys, 'frozen', False):
        base = Path(sys._MEIPASS)  # type: ignore[attr-defined]
    else:
        import site
        base = Path(site.getsitepackages()[0])

    # Common locations for cadquery_ocp.libs
    candidates = [
        base / 'cadquery_ocp.libs',
        base / 'Lib' / 'site-packages' / 'cadquery_ocp.libs',
    ]

    # Also scan via cadquery_ocp package location
    try:
        import cadquery_ocp
        pkg_dir = Path(cadquery_ocp.__path__[0])
        candidates.insert(0, pkg_dir.parent / 'cadquery_ocp.libs')
    except ImportError:
        pass

    for dll_dir in candidates:
        if dll_dir.is_dir():
            os.add_dll_directory(str(dll_dir))
            # Also prepend to PATH for transitive DLL loading
            alt_path = os.pathsep.join([str(dll_dir), os.environ.get('PATH', '')])
            os.environ['PATH'] = alt_path
            break
    else:
        # Last resort: walk site-packages looking for cadquery_ocp.libs
        for root, dirs, _ in os.walk(str(base)):
            if 'cadquery_ocp.libs' in dirs:
                dll_dir = Path(root) / 'cadquery_ocp.libs'
                os.add_dll_directory(str(dll_dir))
                break

    _bootstrap_ocp_dlls._done = True  # type: ignore[attr-defined]


_bootstrap_ocp_dlls()

# Now safe to import OCP
from OCP.StlAPI import StlAPI_Reader  # noqa: E402
from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs  # noqa: E402
from OCP.TopoDS import TopoDS_Shape, TopoDS_Shell  # noqa: E402
from OCP.IFSelect import IFSelect_RetDone  # noqa: E402
from OCP.BRepMesh import BRepMesh_IncrementalMesh  # noqa: E402
from OCP.BRepBuilderAPI import (  # noqa: E402
    BRepBuilderAPI_Sewing,
    BRepBuilderAPI_MakeSolid,
)
from OCP.BRepLib import BRepLib  # noqa: E402
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain  # noqa: E402
from OCP.TopAbs import TopAbs_SHELL  # noqa: E402
from OCP.TopExp import TopExp_Explorer  # noqa: E402


# =============================================================================
# Conversion core
# =============================================================================

def convert_stl_to_step(
    stl_path: str | Path,
    step_path: str | Path | None = None,
    *,
    sew_shells: bool = True,
    sewing_tolerance: float = 1.0e-4,
    triangulation_deflection: float = 1.0,
) -> Path:
    """Convert an STL file to STEP format.

    Args:
        stl_path: Path to the input STL file (binary or ASCII).
        step_path: Path for the output STEP file. Defaults to stl_path
                   with .step/.stp extension.
        sew_shells: If True, attempt to sew adjacent faces into shells
                    or solids. Requires a reasonable tolerance.
        sewing_tolerance: Tolerance for vertex merging and face sewing
                          (default: 0.0001). Increase for noisy meshes.
        triangulation_deflection: Deflection for BRep mesh (lower = finer).

    Returns:
        Path to the created STEP file.

    Raises:
        FileNotFoundError: If stl_path does not exist.
        RuntimeError: If conversion fails.
    """
    stl_path = Path(stl_path).expanduser().resolve()

    if not stl_path.exists():
        raise FileNotFoundError(f"STL file not found: {stl_path}")

    if stl_path.suffix.lower() not in ('.stl',):
        raise ValueError(f"Expected .stl file, got: {stl_path.suffix}")

    # Auto-derive output path
    if step_path is None:
        step_path = stl_path.with_suffix('.step')
    else:
        step_path = Path(step_path).expanduser().resolve()

    # Ensure output directory exists
    step_path.parent.mkdir(parents=True, exist_ok=True)

    # ── Read STL ────────────────────────────────────────────────────────
    shape = TopoDS_Shape()
    reader = StlAPI_Reader()
    success = reader.Read(shape, str(stl_path))

    if not success or shape.IsNull():
        raise RuntimeError(
            f"Failed to read STL file: {stl_path}. "
            f"File may be corrupt or in an unsupported format."
        )

    # ── Optional: sew adjacent faces into shells / solids ────────────────
    if sew_shells:
        # Step 1: Unify same-domain faces (merge coplanar adjacent triangles)
        # This works better than raw Sewing for STL meshes.
        try:
            unify = ShapeUpgrade_UnifySameDomain(
                shape, True, True, True,  # edges=True, faces=True, unifyFaces=True
            )
            unify.SetAngularTolerance(0.01)   # ~0.5° — faces must be nearly coplanar
            unify.SetLinearTolerance(sewing_tolerance)
            unify.Build()
            unified = unify.Shape()
            if not unified.IsNull():
                shape = unified
        except Exception:
            pass  # UnifySameDomain can fail on non-manifold meshes

        # Step 2: Sew with appropriate tolerance for STL meshes
        sewer = BRepBuilderAPI_Sewing(sewing_tolerance)
        sewer.Add(shape)
        sewer.Perform()
        sewn = sewer.SewedShape()
        if not sewn.IsNull():
            shape = sewn

            # Step 3: Try to create a solid from closed shells
            try:
                explorer = TopExp_Explorer(sewn, TopAbs_SHELL)
                if explorer.More():
                    shell = TopoDS_Shell(explorer.Current())
                    solid_maker = BRepBuilderAPI_MakeSolid(shell)
                    if solid_maker.IsDone():
                        shape = solid_maker.Solid()
            except Exception:
                pass  # Solid creation is best-effort

    # ── Ensure triangulation data for STEP tessellation ─────────────────
    mesh = BRepMesh_IncrementalMesh(shape, triangulation_deflection)
    mesh.Perform()

    # ── Write STEP ──────────────────────────────────────────────────────
    writer = STEPControl_Writer()
    status = writer.Transfer(shape, STEPControl_AsIs)
    if status != IFSelect_RetDone:
        raise RuntimeError(f"STEP transfer failed with status: {status}")

    result = writer.Write(str(step_path))
    if result != IFSelect_RetDone:
        raise RuntimeError(f"STEP write failed with status: {result}")

    if not step_path.exists():
        raise RuntimeError(f"STEP file was not created: {step_path}")

    return step_path


def get_stl_info(stl_path: str | Path) -> dict:
    """Return basic info about an STL file without full conversion."""
    stl_path = Path(stl_path).expanduser().resolve()
    if not stl_path.exists():
        raise FileNotFoundError(f"STL file not found: {stl_path}")

    size = stl_path.stat().st_size

    # Quick peek at header to detect binary vs ASCII
    with open(stl_path, 'rb') as f:
        header = f.read(80)
        # Binary STL starts with 80-byte header, then 4-byte face count
        # ASCII STL starts with "solid "
        is_ascii = header[:6].lower() == b'solid '

        if not is_ascii:
            # Read triangle count from binary header
            f.seek(80)
            raw = f.read(4)
            if len(raw) == 4:
                triangle_count = int.from_bytes(raw, 'little')
            else:
                triangle_count = None
        else:
            triangle_count = None  # Need to parse ASCII fully

    return {
        'path': str(stl_path),
        'size_bytes': size,
        'size_mb': round(size / (1024 * 1024), 2),
        'format': 'ASCII' if is_ascii else 'Binary',
        'triangle_count': triangle_count,
    }


# =============================================================================
# CLI
# =============================================================================

def main() -> None:
    parser = argparse.ArgumentParser(
        description='Convert STL files to STEP format using OpenCASCADE.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python stl_to_step.py model.stl
  python stl_to_step.py model.stl -o result.step
  python stl_to_step.py *.stl -o ./output/
  python stl_to_step.py model.stl --no-sew
  python stl_to_step.py model.stl --deflection 0.5
  python stl_to_step.py model.stl --info
        """,
    )

    parser.add_argument(
        'files', nargs='+',
        help='One or more STL files to convert.',
    )
    parser.add_argument(
        '-o', '--output',
        help='Output file or directory. For single file: output path. '
             'For multiple files: output directory.',
    )
    parser.add_argument(
        '--no-sew', action='store_true',
        help='Disable face sewing (makes conversion faster but STEP may '
             'have disconnected faces).',
    )
    parser.add_argument(
        '--sewing-tolerance', type=float, default=1.0e-4,
        help='Tolerance for vertex merging and face sewing '
             '(default: 0.0001). Increase for noisy/coarse meshes.',
    )
    parser.add_argument(
        '--deflection', type=float, default=1.0,
        help='Triangulation deflection for BRep mesh (default: 1.0, '
             'lower = finer tessellation, larger STEP file).',
    )
    parser.add_argument(
        '--info', action='store_true',
        help='Show STL file info without converting.',
    )
    parser.add_argument(
        '-v', '--verbose', action='store_true',
        help='Verbose output.',
    )

    args = parser.parse_args()

    # ── Info mode ───────────────────────────────────────────────────────
    if args.info:
        for f in args.files:
            try:
                info = get_stl_info(f)
                print(f"{info['path']}")
                print(f"  Format:   {info['format']}")
                print(f"  Size:     {info['size_mb']} MB ({info['size_bytes']:,} bytes)")
                if info['triangle_count'] is not None:
                    print(f"  Triangles: {info['triangle_count']:,}")
            except FileNotFoundError as e:
                print(f"ERROR: {e}", file=sys.stderr)
        return

    # ── Conversion mode ─────────────────────────────────────────────────
    files = [Path(f).expanduser().resolve() for f in args.files]

    # Validate all files exist before starting
    missing = [f for f in files if not f.exists()]
    if missing:
        for f in missing:
            print(f"ERROR: File not found: {f}", file=sys.stderr)
        sys.exit(1)

    # Determine output mode
    if args.output:
        out = Path(args.output).expanduser().resolve()
        if len(files) == 1 and out.suffix.lower() in ('.step', '.stp'):
            # Single output file
            outputs = [out]
        else:
            # Output directory
            out.mkdir(parents=True, exist_ok=True)
            outputs = [out / f.with_suffix('.step').name for f in files]
    else:
        outputs = [f.with_suffix('.step') for f in files]

    # Process
    success_count = 0
    fail_count = 0

    for i, (stl, step) in enumerate(zip(files, outputs), 1):
        if args.verbose:
            print(f"[{i}/{len(files)}] {stl.name} → {step.name}")

        try:
            result = convert_stl_to_step(
                stl,
                step,
                sew_shells=not args.no_sew,
                sewing_tolerance=args.sewing_tolerance,
                triangulation_deflection=args.deflection,
            )
            size_mb = result.stat().st_size / (1024 * 1024)
            if args.verbose:
                print(f"  ✓ OK ({size_mb:.2f} MB)")
            else:
                print(f"✓ {result}")
            success_count += 1

        except Exception as e:
            print(f"✗ {stl.name}: {e}", file=sys.stderr)
            fail_count += 1

    # Summary
    total = len(files)
    if args.verbose or fail_count > 0:
        print(f"\nDone: {success_count}/{total} converted", end="")
        if fail_count > 0:
            print(f", {fail_count} failed")
        else:
            print()

    sys.exit(1 if fail_count > 0 else 0)


if __name__ == '__main__':
    main()
