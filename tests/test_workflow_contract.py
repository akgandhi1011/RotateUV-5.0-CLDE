#!/usr/bin/env python3
"""CI contract checks for worker version and native-polygon MAXScript export.

Offline only. Does not execute MAXScript or test the 3ds Max Unwrap modifier.
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from worker_version import expected_banner

ROOT = Path(__file__).resolve().parent.parent
YML = ROOT / '.github' / 'workflows' / 'build-windows.yml'
MS = ROOT / 'optional_maxscripts' / 'Unfold_UV_Consolidated_SINGLE_TEST.ms'
FINAL_MS = ROOT / 'optional_maxscripts' / 'Unfold_UV_V5.8.1_V404_FINAL.ms'


def undirected_edges(faces):
    return {(min(f[i], f[(i+1)%len(f)]), max(f[i], f[(i+1)%len(f)]))
            for f in faces for i in range(len(f))}


def triangle_edges(tris):
    return undirected_edges(tris)


def snapshot_contract(polygons, tris):
    if sum(len(f)-2 for f in polygons) != len(tris):
        return False
    return undirected_edges(polygons).issubset(triangle_edges(tris))


def box_faces():
    return [[1, 2, 3, 4], [5, 8, 7, 6], [1, 5, 6, 2],
            [2, 6, 7, 3], [3, 7, 8, 4], [4, 8, 5, 1]]


def triangulate(polys):
    out = []
    for i, f in enumerate(polys):
        if i % 2:
            out.extend([[f[0], f[1], f[3]], [f[1], f[2], f[3]]])
        else:
            out.extend([[f[0], f[1], f[2]], [f[0], f[2], f[3]]])
    return out


def main():
    yml = YML.read_text(encoding='utf-8')
    ms = MS.read_text(encoding='utf-8-sig')
    final_ms = FINAL_MS.read_text(encoding='utf-8-sig')
    icons = list((ROOT / 'optional_maxscripts').glob('UnfoldUV_*.png'))
    assert len(icons) == 18, f'Expected 18 UI icon/mask assets, got {len(icons)}'
    assert 'Unfold_UV_V5.8.1_V404_FINAL.ms' in yml, 'Latest integrated MAXScript missing from workflow'
    assert 'UnfoldUV_*.png' in yml, 'Final UI icons missing from workflow packaging'
    assert 'fn nativeAutoSeamExportOBJ' in final_ms
    assert 'fn UnfoldUV_V56_MultiStitch' in final_ms
    assert 'fn UnfoldUV_V56_Progressive' in final_ms
    assert 'fn UnfoldUV_V51_StitchDialog' in final_ms
    assert 'rollout rol_UnfoldUV_Stitch' in final_ms
    assert 'fn RotateUV_Open' in final_ms
    assert expected_banner().startswith('RotateUV_AutoSeam ')
    assert '$(python -I tests/worker_version.py)' in yml, 'Version check still hardcoded in workflow'
    assert expected_banner().split(' ', 1)[1] not in yml, 'Worker version leaked into workflow'
    assert 'tests/test_workflow_contract.py' in yml
    assert 'fn nativeAutoSeamSortedHasPair' in ms
    assert 'fanTris != nf' in ms
    assert 'snapshotEdges nativeAutoSeamComparePairs' in ms
    assert 'Unwrap/snapshot geometry-index mismatch' in ms
    polys = box_faces()
    tris = triangulate(polys)
    assert snapshot_contract(polys, tris), 'Valid cube failed contract'
    assert not snapshot_contract(polys, tris[:-1]), 'Missing snapshot triangle not detected'
    # A distinct, valid-in-range topology with reordered vertices must fail.
    shuffled = [[{1: 7, 7: 1}.get(v, v) for v in f] for f in polys]
    assert not snapshot_contract(shuffled, tris), 'Reindexed Unwrap vertices not detected'
    print('PASS: CI worker version is source-derived, polygon-edge contract rejects reindexing')


if __name__ == '__main__':
    main()
