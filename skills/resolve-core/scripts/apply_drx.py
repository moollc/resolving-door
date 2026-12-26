#!/usr/bin/env python3
"""Apply a saved grade (DRX) to the clip under the playhead as a NEW grade version.

Never touches existing versions: it adds a version, loads it, applies the DRX through
Graph.ApplyGradeFromDRX, reads the nodes back and (default) loads the previous version again.

Usage:
  apply_drx.py <file.drx> --version NAME [--clip CLIPNAME] [--keep] [--verify-dir DIR] [--dry-run]

  --version     name of the new version (must not exist yet)
  --clip        refuse to run unless the item under the playhead has this name
  --keep        stay on the new version afterwards (default: go back to the previous version)
  --verify-dir  export stills of the result and with each OFX node switched off in turn, then restore
  --dry-run     check everything, change nothing
Color page must be open. Needs resolve_util in the same folder.
"""
import argparse, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import resolve_util as ru


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('drx'); ap.add_argument('--version', required=True)
    ap.add_argument('--clip'); ap.add_argument('--keep', action='store_true')
    ap.add_argument('--verify-dir'); ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    drx = os.path.abspath(os.path.expanduser(a.drx))
    if not os.path.isfile(drx):
        sys.exit('STOP: no such file ' + drx)
    r, pm, p = ru.connect()
    tl = p.GetCurrentTimeline(); it = tl.GetCurrentVideoItem()
    if not it: sys.exit('STOP: no video item under the playhead')
    if a.clip and it.GetName() != a.clip: sys.exit('STOP: item is %s, expected %s' % (it.GetName(), a.clip))
    if r.GetCurrentPage() != 'color': sys.exit('STOP: open the Color page first')
    prev = it.GetCurrentVersion()['versionName']; names = it.GetVersionNameList(0)
    if a.version in names: sys.exit('STOP: version %s already exists on this clip' % a.version)
    tc, marks = tl.GetCurrentTimecode(), tl.GetMarkInOut()
    print('clip %s | timeline %s | current version %s | versions %s' % (it.GetName(), tl.GetName(), prev, names))
    if a.dry_run:
        print('dry run OK: would add version %s and apply %s' % (a.version, drx)); return
    ok = False
    try:
        print('AddVersion', it.AddVersion(a.version, 0)); print('Load', it.LoadVersionByName(a.version, 0))
        g = it.GetNodeGraph(); print('ResetAllGrades (new version only)', g.ResetAllGrades())
        ok = g.ApplyGradeFromDRX(drx, 0); print('ApplyGradeFromDRX', ok)
        time.sleep(1.5); g = it.GetNodeGraph(); n = g.GetNumNodes()
        print('nodes', n)
        for i in range(1, n + 1):
            print('  node %d enabled=%s tools=%s' % (i, g.GetNodeEnabled(i), g.GetToolsInNode(i)))
        if a.verify_dir:
            os.makedirs(a.verify_dir, exist_ok=True)
            print('export applied', p.ExportCurrentFrameAsStill(os.path.join(a.verify_dir, 'applied.png')))
            for i in range(1, n + 1):
                if g.GetToolsInNode(i):
                    g.SetNodeEnabled(i, False); time.sleep(1.2)
                    print('export node %d off' % i, p.ExportCurrentFrameAsStill(os.path.join(a.verify_dir, 'applied_node%d_off.png' % i)))
                    g.SetNodeEnabled(i, True); time.sleep(0.5)
    finally:
        if not a.keep:
            print('back to', prev, it.LoadVersionByName(prev, 0), it.GetCurrentVersion()['versionName'])
        print('playhead unchanged', tl.GetCurrentTimecode() == tc, '| marks unchanged', tl.GetMarkInOut() == marks)
    if not ok: sys.exit(1)


if __name__ == '__main__':
    main()
