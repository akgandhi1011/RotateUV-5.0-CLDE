# V4.0.4 - the two outstanding defects

The rounded-box seam layout is untouched: 33 of the 35 corpus meshes produce
byte-identical results to V4.0.3.

    src/autoseam_worker.cpp              new relieveClosedBags() pass
    tests/fixtures.py                    chamfer_box() was not a closed mesh
    tests/quality_gate.py                per-mesh min_charts guard
    tests/quality_baseline.json          three entries re-recorded
    tests/worker_version.py        NEW   single source of truth for the version
    tests/run_regression.py              stale chamfer_box/sphere expectations
    tests/test_surface_recognition.py    stale CHAMFERED_BOX expectation
    tests/test_v40_windows_smoke.py      stale chamfer_box seam count
    tests/test_consolidated_symmetry.py  version read from source
    tests/test_stage3_seams.py           version read from source
    .github/workflows/build-windows.yml  version bump, stages V404_FIXES.md
    .gitignore                     NEW   restored; V4.0 had dropped it

----------------------------------------------------------------------

## Issue 1 - prim_chamfer_box: a broken test fixture, not an engine defect

`chamfer_box()` in `tests/fixtures.py` built 6 face quads and 12 edge strips.
Its own comment promised "8 corner tris" as well, and they were never written.
The fixture was therefore an open mesh:

    before:  verts=24 faces=36 edges=66 boundary=24 chi=-6   OPEN, 8 holes
    after:   verts=24 faces=44 edges=66 boundary=0  chi=2    closed solid

Two defects, both now fixed:

1. The eight corner triangles were missing.
2. The twelve edge strips were wound inward while the six face quads faced
   outward - 48 edges with inconsistent orientation. The corner holes had been
   masking this, because a hole is a cheaper explanation than a fold.

The repaired mesh is exactly the convex hull of its own 24 vertices: 44 faces
and volume 922.8160 computed both from the mesh and from the hull, all 24
vertices on the hull, all 44 faces outward.

The engine had been right to decline it. Given a real chamfer box it recognises
it immediately, as a rounded box with one fillet segment:

                    seams  charts  non-disk  stretch  folds  overlaps
    before (open)     7      1         0      1.0000    0      173
    after  (closed)  20      6         0      1.2916    0        0

20 seams is `8N + 12` at N=1, matching the fillet sweep exactly, and 6 charts
matches every other rounded box. The 173 overlaps were a fixture artifact
throughout.

`tests/quality_gate.py` gains a per-mesh `min_charts` guard so this cannot
regress silently: the `primitive` family has no chart floor, so a recognition
fallback here would otherwise only show up indirectly.

----------------------------------------------------------------------

## Issue 2 - asset_production: a real engine defect, now mostly fixed

The 144 boundary edges on the production asset are NOT the cause. Measured by
hop distance from the mesh's own boundary:

  - chart 43: 0 of 416 triangles touch a boundary; nearest is 17 hops away;
    the four folded triangles are 23-24 hops away
  - charts 15 and 1 sit on components that have no boundary at all

### What chart 43 actually was

A bag with a small mouth. `relieveInteriorCurvature()` could not see it: that
pass needs one vertex with angle defect >= 0.30 rad, and chart 43's worst was
0.170, spread thinly over about 51 vertices.

Total curvature is not the criterion either, and a threshold on it would have
made things worse. Across all 225 disk charts in the corpus, the two carrying
the MOST interior curvature both flatten cleanly:

    prim_sphere   chart 0   |K| = 1.884 x 2pi   0 folds   0 overlaps
    asset         chart 3   |K| = 1.928 x 2pi   0 folds   0 overlaps
    asset         chart 43  |K| = 1.390 x 2pi   4 folds  56 overlaps

Curvature above 2pi is not a defect. What separates them is shape - the
isoperimetric ratio `L^2 / A` of the region:

    chart 43                1.02     <- lowest of all 225, by 3x
    asset chart 3           3.16
    prim_sphere chart 0     3.18
    flat disk               12.57 (4pi)

The threshold is 2.0, roughly a factor of two of headroom on both sides, so it
is not fitted to a single measurement. The slit runs from the deepest interior
vertex - the bottom of the bag - out to the mouth, which is what opens it.
Every safety check from the curvature pass is kept: the region must stay one
region and must stay a disk, or the slit is rejected.

### Result

                     seams  charts  stretch   folds  overlaps
    V4.0.3             592    45     13.286     4      115
    V4.0.4             615    45      3.815     0       59

All four foldovers are gone, 56 of the 115 overlaps are gone, and max stretch
drops 71%.

### What changed elsewhere

Exactly one other mesh: `prim_sphere`, 12 -> 24 seams, stretch 6.415 -> 2.246,
still one chart, still zero overlaps. A sphere cut by a single meridian is a bag
by the same measure, so this is the same fix doing the same thing - the asset's
own 960-face sphere component takes the identical path and also improves.

The trade-off, stated plainly: the sphere's second cut is a branch off the
first meridian rather than a second clean meridian, so the seam layout is less
symmetric than before while the distortion is much lower. `--no-bag-relief`
restores V4.0.3 seam planning exactly, on the sphere and the asset both, if the
symmetry matters more than the distortion for your work.

The pass never fires on any rounded box, posed box, perturbed box or the
chamfer box - verified across the whole corpus.

----------------------------------------------------------------------

## What is still open: 59 overlaps on two charts

Both are faceted shells unrolled as a single flat net that folds back over
itself in the plane:

    chart 15   50 tris    6 distinct face planes    53 overlaps
    chart 1   180 tris   20 distinct face planes     6 overlaps

Both have zero interior curvature, zero foldovers, and chart 15 flattens at
stretch exactly 1.0000. The parameterisation is perfect; the net simply
overlaps itself globally.

`L^2 / A` does not catch these. Two asset charts at 650 - far more ribbon-like
than chart 15 at 143 - are completely clean. There is no cheap shape criterion
here, and inventing a threshold would cut charts that are already fine.

Detecting this honestly requires laying the net out in 2D and testing it for
self-intersection, which means a parameteriser inside the seam planner. That is
a feature, not a tweak, and it is deliberately not attempted here.

`--strict` still fails on these 59 overlaps. They are carried in the baseline as
a known defect, not waived.

----------------------------------------------------------------------

## Verification

  - 33 of 35 meshes byte-identical to V4.0.3
  - fillet sweep N = 1,2,3,4,5,6,8,10,16,32 unchanged: seams = 8N + 12,
    6 charts, 0 non-disk, 0 folds, 0 overlaps at every resolution
  - mirror symmetry 0.0000 and intrinsic X/Y/Z reflection drift 0.0000 on all
    ten rounded boxes; seam-path drift unchanged
  - all 15 detector self-tests pass
  - results bit-identical under GCC and clang, and across repeated runs
  - `--no-bag-relief` reproduces V4.0.3 output exactly
  - sources are ASCII-only, no tabs, no trailing whitespace
  - `dist/` holds a Linux build for local checking only; CI builds the EXE

----------------------------------------------------------------------

## Version drift - the CI failure this release caused, and the root cause

Bumping 4.0.3 -> 4.0.4 broke CI, in `tests/run_regression.py`:

    AssertionError: Bad worker version: 'RotateUV_AutoSeam 4.0.4-optionA-rc1'

Five separate files hardcoded the expected version string, and one of them
held it as a regex with escaped dots:

    re.fullmatch(r"RotateUV_AutoSeam 4\.0\.3-optionA-rc1\s*", ...)

An audit that greps for the plain `4.0.3` does not see `4\.0\.3`. That is why
the bump looked complete and was not, and why the failure only appeared after
the push rather than before it.

Fixed at the root rather than by patching the fifth copy. `tests/worker_version.py`
reads `RUV_AUTOSEAM_VERSION` straight out of `src/autoseam_worker.cpp`, and all
five call sites now use it. Nothing hardcodes the version any more, so the next
release is a one-line edit in the .cpp and cannot drift. The helper resolves
`../src/` relative to itself, which holds both in the repository and in the CI
staging tree, since both put `src/` and `tests/` side by side.

Two more stale expectations in `run_regression.py` would have failed the same
step straight afterwards, both consequences of the real fixes above:

    chamfer_box   7 seams, 1 chart   ->  20 seams, 6 charts   (fixture repaired)
    sphere       12 seams            ->  24 seams             (bag relief)

## The whole workflow is now replayed locally before shipping

Both jobs, every step, in the order the YAML runs them: Linux compile, version
assertion, `fixtures.py`, all nine test scripts, `quality_gate.py`, the staging
step, the rebuild from staged sources, and the Windows smoke test against that
rebuild. All pass. The previous package was checked with the quality gate and
the staging step only, which is exactly why `run_regression.py` slipped through.
