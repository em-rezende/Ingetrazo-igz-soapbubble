# Soap Bubble (`igz_soapbubble`)

- **Author:** Ezequiel M. Rezende
- **Date:** 2026-11-21
- **Version:** 1.0.0
- **License:** [GPL-3.0-or-later](https://www.gnu.org/licenses/gpl-3.0.html)
  (same as IngeTrazo — see [LICENSE](https://github.com/ingelibre/ingetrazo/blob/main/LICENSE))

---

**Soap Bubble** is a specialized procedural modeling and form-finding plugin for **IngeTrazo**. It enables architects, structural engineers, and 3D designers to generate realistic soap bubble surfaces, minimal skin membranes, and parametric tensile structures directly within the active Viewport. 

The plugin also features a real-time **Bubble Pressure** tool that inflates or depresses existing 3D meshes along vertex normals with live interactive viewport feedback, non-destructive undo/redo history tracking, and localized multi-language support.


---

![Overview of IGZ Soap Bubble dialogs and generated 3D surfaces in IngeTrazo](screenshots/igz_soapbubble.png)

*Overview of the **Soap Bubble** interface in **IngeTrazo**, showing the **Create Surface**, **Apply Bubble Pressure**, and **Completed** dialogs alongside generated membrane and bubble surfaces in the 3D scene.*

---

## Key Features

- **Procedural Form-Finding**:
  - **From 3D Selection**: Extracts closed, 3D spatial boundary loops formed by selected edges, vertices, or geometric contours in the Viewport, generating a boundary-fitted minimal surface.
  - **Parametric Presets**: Generate pneumatic domes, hyperbolic paraboloids ($z = h \cdot u \cdot v$), and saddle surfaces ($z = \frac{h}{2}(u^2 - v^2)$) on demand.
- **Interactive Live Preview**:
  - Real-time Viewport feedback while dragging the zero-centered pressure slider.
  - Custom UI **Rubber Band** indicator showing visual magnitude and direction (blue for inflation, orange for depression).
- **Physical Relaxation & Smoothing**:
  - Iterative 3D Laplacian mesh relaxation routines to balance surface tension and remove geometric artifacts.
- **Non-Destructive Viewport History**:
  - Surface creation goes through IngeTrazo's native `SnapshotImport` system.
  - Bubble pressure is a dedicated `Command` (`BubblePressureCommand`) that stores the old and new position of every moved vertex and restores them in `do` / `undo`, so a single `Ctrl+Z` brings the shape back — on loose geometry and inside groups alike.
- **Dynamic Orientation & Grouping**:
  - Automatic face normal orientation (ensuring front faces point outward/upward).
  - Optional containerization into dedicated `Group` entities or direct loose mesh integration.
- **Theme Awareness & i18n**:
  - Theme-adaptive SVG icon rendering for light and dark UI palettes.
  - Native integration with IngeTrazo's runtime language system (`core.i18n.current_language()`).

---

## Directory & Package Structure

```
igz_soapbubble/
├── __init__.py                # Plugin entry point and setup registration
├── core/
│   ├── igz_soapbubble.py      # Core computational logic, Viewport integration, history sync
│   └── dialogs.py             # Qt dialogs (SoapBubbleDialog, BubblePressureDialog, ResultDialog)
├── icons/
│   ├── igz-soapbubble.svg               # Surface creation icon (Dark Theme)
│   ├── igz-soapbubble_light.svg         # Surface creation icon (Light Theme)
│   ├── igz-soapbubble_pressure.svg      # Pressure application icon (Dark Theme)
│   └── igz-soapbubble_pressure_light.svg# Pressure application icon (Light Theme)
└── i18n/
    ├── de.json                # German translations
    ├── es.json                # Spanish translations
    ├── en.json                # English translations
    ├── fr.json                # French translations
    ├── it.json                # Italian translations
    ├── pt-BR.json             # Brazilian Portuguese translations
    └── zh.json                # Chinese translations
```

---

## Detailed Feature Breakdown

### 1. Surface Generation Modes (`_generate_surface_grid`)

The plugin generates structured UV quad grids of dimensions $(n + 1) \times (n + 1)$, where $n$ represents the requested subdivision level.

#### A. From Selected 3D Contour (`from_selection`)
1. **Contour Extraction**: Analyzes the active scene selection to extract connected line segments or point sequences.
2. **Loop Ordering & Resampling**: Reconstructs a continuous 3D loop and resamples it into $4 \times n$ equidistant boundary sample points.
3. **Coons Patch Mapping**: Maps the boundary points onto the perimeter of an $(n+1) \times (n+1)$ grid and calculates initial interior positions using bilinear Coons patch interpolation:
   $$P(u, v) = (1-v)C_{top}(u) + v C_{bot}(u) + (1-u)C_{left}(v) + u C_{right}(v) - \text{Bilinear}(u, v)$$
4. **Laplacian Relaxation**: Iteratively smooths internal nodes across $N$ relaxation steps:
   $$P_{i,j}^{(k+1)} = \frac{1}{4} \left( P_{i-1,j}^{(k)} + P_{i+1,j}^{(k)} + P_{i,j-1}^{(k)} + P_{i,j+1}^{(k)} \right)$$

#### B. Pneumatic / Circular Bubble (`pneumatic`)
Generates a circular membrane over a square boundary with parabolic radial height decay:
$$z = h \cdot \max\left(0, 1 - \frac{x^2 + y^2}{r^2}\right)$$

#### C. Hyperbolic Paraboloid (`hyper_paraboloid`)
Creates a classic architectural saddle shell governed by:
$$z = h \cdot u \cdot v \quad \text{where } u, v \in [-1, 1]$$

#### D. Saddle Surface (`saddle`)
Generates a harmonic wave surface with fixed perimeter boundary conditions:
$$z = \frac{h}{2} (u^2 - v^2)$$

---

### 2. Interactive Bubble Pressure & Live Deformation

The **Apply Pressure** feature allows users to inflate or deflate existing 3D surface meshes:

- **Selected Geometry Only**: The stroke is applied to what the tool is allowed to touch — the groups in the selection (whole mesh), the faces/edges in the selection (just those faces) and the group being edited. Because every loose surface shares a single `scene.loose_mesh`, using the face selection keeps one loose bubble from dragging the rest of the scene along; with nothing selected (and no group open) the tool asks for a selection instead of guessing.
- **Boundary Detection**: Scans edge face counts. Edges referenced by $\le 1$ face are identified as open borders and permanently fixed in space to act as structural anchor cables.
- **Normal Accumulation**: Computes unweighted unit face normals and sums them at vertex junctions to determine smooth normal displacement vectors $\vec{N}_v$.
- **Distance-Weighted Falloff**: Internal free vertices receive bell-curve weighted displacement proportional to their distance $d$ from the mesh centroid:
  $$w(d) = \max\left(0.25, 1.0 - 0.75 \cdot \left(\frac{d}{d_{max}}\right)^2\right)$$
  $$\vec{\Delta P}_v = p \cdot w(d) \cdot \vec{N}_v$$
  where $p$ is the applied pressure magnitude in meters.
- **Zero-Centered Slider & Visual Rubber Band**:
  - Range: $-1000$ to $+1000$ slider units (mapping to $-10.000\text{ m}$ to $+10.000\text{ m}$).
  - Features an instant `0` button to reset pressure to neutral.
  - A custom `QRubberBand` track dynamically grows from center zero:
    - **Blue bar (`#3b82f6`)**: Positive outward inflation.
    - **Orange bar (`#f97316`)**: Negative inward depression.
- **Live Preview System**: Computes temporary coordinate deltas during slider drag, applying non-destructive preview transforms directly in the Viewport. Canceling the dialog restores the exact base geometry; clicking **OK** commits the operation as a single undo step.

---

### 3. History Synchronization & Undo/Redo

To ensure complete compatibility with IngeTrazo's viewport undo history:

1. Surface creation is wrapped inside `SnapshotImport(mutate)`.
2. Bubble pressure runs as its own `Command` (`BubblePressureCommand`): it keeps `(mesh, vertex, old_xyz, new_xyz)` for every vertex it moves and assigns those positions in `do(scene)` / `undo(scene)`.
3. The command is registered with `viewport.history.execute(...)`, so `Ctrl+Z` / `Ctrl+Y` handled by IngeTrazo itself undo and redo the stroke — no hook on the Undo/Redo actions, and no second move on loose geometry (where `SnapshotImport` already restores `scene.mesh`) or on group meshes (which `SnapshotImport` does not record).
4. Positions are written absolutely (`Mesh.place_vertex`), because undoing with inverse deltas accumulated float32 drift.

---

### 4. Internationalization (i18n)

The plugin features dynamic multi-language localization:

- Language codes are dynamically queried at runtime from `core.i18n.current_language()`.
- Locales are resolved via alias mappings (e.g., `pt_br` $\to$ `pt-BR.json`, `es` $\to$ `es.json`, `it` $\to$ `it.json`).
- If a string key is missing from a translation file, the system cleanly falls back to English defaults defined in `DEFAULT_DIALOG_STRINGS`.

---

## Dialog Reference

### `SoapBubbleDialog` (Surface Creation)

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| **Surface Type** | Dropdown | Auto | Selects generation mode (`From Selected 3D Contour`, `Pneumatic`, `Hyperbolic Paraboloid`, `Saddle`). |
| **Radius / Half-width** | Double SpinBox | $5.000\text{ m}$ | Half-span width for parametric modes ($0.05\text{ m}$ to $10,000\text{ m}$). |
| **Height / Bulge** | Double SpinBox | $1.500\text{ m}$ | Maximum central displacement ($0\text{ m}$ for flat contours). |
| **Subdivisions** | SpinBox | $20$ | Grid resolution along U and V axes ($4$ to $128$). |
| **Relaxation Steps** | SpinBox | $45$ | Iterations of 3D Laplacian membrane smoothing ($0$ to $300$). |
| **Create as Group** | Checkbox | Checked | Wraps generated mesh in a named `Group` entity. |
| **Flip Normals** | Checkbox | Checked | Reverses polygon winding order so front faces point upward. |

> **Density Warning**: Setting subdivisions $> 48$ generates over $2,304$ quad faces ($4,608$ triangles). A confirmation prompt appears to prevent unintentional performance bottlenecks.

---

### `BubblePressureDialog` (Pressure Application)

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| **Pressure Slider** | Horizontal Slider | $0.000\text{ m}$ | Zero-centered displacement control ($-10.000\text{ m}$ to $+10.000\text{ m}$). |
| **Zero Reset Button** | Push Button | `0` | Resets slider immediately to $0.000\text{ m}$. |
| **Relaxation Steps** | SpinBox | $25$ | Post-inflation membrane relaxation steps. |
| **Rubber Band** | Visual Bar | Dynamic | Color-coded visual indicator anchored at center $0$. |

---

## Installation & Setup

1. Copy the `igz_soapbubble` directory to your IngeTrazo plugins folder:
   ```
   - **Windows:** `%APPDATA%\ingetrazo\plugins\igz_soapbubble`
   - **Linux / macOS:** `~/.local/share/ingetrazo/plugins/igz_soapbubble`
   ```
   
2. Launch or restart **IngeTrazo**.
3. The toolbar **Soap Bubble** will automatically load with two primary actions:
   - **Create Soap Bubble Surface…**
   - **Apply Bubble Pressure…**

---

## License

This plugin is released under the **GNU General Public License v3.0 or later** (GPL-3.0-or-later). Feel free to inspect, modify, and distribute it in compliance with open-source standards.