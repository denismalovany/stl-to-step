# STL to STEP Converter

Convert STL mesh files to STEP CAD format (AP214) using OpenCASCADE Technology.

> **Note:** STL is a triangular mesh format, STEP is a B-Rep CAD format. The output STEP contains a *tessellated* representation of the original mesh — it does **not** reconstruct parametric NURBS surfaces. However, the resulting file opens in Fusion 360, FreeCAD, SolidWorks, and other CAD programs that don't support STL directly.

## Features

- **STL → STEP conversion** (binary and ASCII STL)
- **GUI** — dark-themed, customtkinter, Ukrainian / English
- **CLI** for batch processing
- **Face sewing** — merge coplanar faces, sew into shells, create solids for watertight models
- **Standalone .exe** — ~90 MB, no Python required

## Screenshots

*(add screenshots here)*

## Installation

### Windows (.exe)

Download `STL to STEP Converter.exe` from the [Releases](https://github.com/denismalovany/stl-to-step/releases) page.

Just double-click — no Python or dependencies needed.

### From source

```bash
pip install customtkinter cadquery
git clone https://github.com/denismalovany/stl-to-step.git
cd stl-to-step
python stl_to_step_gui.py
```

## Usage

### GUI

1. Click **"＋ Add files"** (or Ctrl+O) to select STL files
2. Browse to an output folder via **"📂 Browse…"**
3. Adjust settings if needed (sewing, tolerance, mesh quality)
4. Click **"▶ Convert"** (or Ctrl+R)
5. Results appear in the output folder

Toggle language with the `EN` / `UA` button in the top-right corner.

### CLI

```bash
# Single file
python stl_to_step.py model.stl

# Custom output
python stl_to_step.py model.stl -o result.step

# Batch mode
python stl_to_step.py *.stl -o ./output/

# Without face sewing (faster)
python stl_to_step.py model.stl --no-sew

# Adjusted sewing tolerance
python stl_to_step.py model.stl --sewing-tolerance 0.001

# File info
python stl_to_step.py model.stl --info
```

## How it works

The converter reads STL via OpenCASCADE's `StlAPI_Reader`, optionally processes the geometry, and writes STEP via `STEPControl_Writer`.

### Face sewing pipeline

When enabled, the converter applies a three-step process:

1. **`ShapeUpgrade_UnifySameDomain`** — merges coplanar adjacent triangles (angular tolerance ~0.5°)
2. **`BRepBuilderAPI_Sewing`** — sews faces into shells with configurable linear tolerance
3. **`BRepBuilderAPI_MakeSolid`** — attempts to create a solid body from closed shells

This significantly reduces the number of entities in the STEP file and produces cleaner geometry for CAD import.

## Build .exe

```bash
python build_exe.py
```

Output: `dist/STL to STEP Converter.exe` (~90 MB, self-contained).

## License

MIT

## Author

Denis Malovany  
[github.com/denismalovany](https://github.com/denismalovany)
