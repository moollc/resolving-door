#!/usr/bin/env python3
"""proxy_if_missing.py - "use the original where it exists, the proxy only where it does not" for a render.

Deliver's "Use proxy media" is either/or: every clip with a linked proxy renders from the proxy. This script makes it
conditional by UNLINKING the proxy on clips whose original file exists, so only clips with a missing original keep a
linked proxy. The proxy files are never touched; every link is saved in a manifest and `restore` relinks them.

  python3 proxy_if_missing.py status  "<timeline>"
  python3 proxy_if_missing.py apply   "<timeline>" /abs/manifest.json [--dry-run]
  python3 proxy_if_missing.py restore "<timeline>" /abs/manifest.json

status   Read-only. Counts clips by (original present?, proxy linked and on disk?) and lists clips that would fail
         (original missing AND no usable proxy).
apply    Needs the OPEN timeline. Writes the manifest FIRST, then unlinks, then reads back. Refuses to run if any clip has a
         missing original and no usable proxy (the render would still fail) unless --force.
restore  Relinks every proxy in the manifest, reads back.
Then tick Deliver > Video > Advanced Settings > "Use proxy media" (GUI only) and render. Run `restore` afterwards.
Proxy links are global to the media pool item, so other timelines using these clips lose their proxy until restored.
"""
import sys, os, json
RES = "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules"
sys.path.append(RES)


def clips(tl):
    seen = {}
    for t in range(1, tl.GetTrackCount('video') + 1):
        for it in tl.GetItemListInTrack('video', t) or []:
            mp = it.GetMediaPoolItem()
            if mp and mp.GetMediaId() not in seen:
                seen[mp.GetMediaId()] = mp
    return list(seen.values())


def classify(mp):
    full = mp.GetClipProperty('File Path') or ''
    prox = mp.GetClipProperty('Proxy Media Path') or ''
    linked = bool(prox) and mp.GetClipProperty('Proxy') not in (None, '', 'None')
    return dict(id=mp.GetMediaId(), name=mp.GetName(), full=full, proxy=prox, full_ok=os.path.exists(full),
                prox_ok=bool(prox) and os.path.exists(prox), linked=linked)


def main(a):
    if len(a) < 2 or a[0] not in ('status', 'apply', 'restore'):
        print(__doc__); sys.exit(1)
    import DaVinciResolveScript as d
    r = d.scriptapp('Resolve')
    if not r:
        sys.exit('STOP: Resolve not reachable')
    p = r.GetProjectManager().GetCurrentProject(); tl = p.GetCurrentTimeline()
    if not tl or tl.GetName() != a[1]:
        sys.exit('STOP: open timeline is %r, not %r' % (tl.GetName() if tl else None, a[1]))
    if p.IsRenderingInProgress():
        sys.exit('STOP: a render is running')
    cs = [classify(m) for m in clips(tl)]
    byid = {m.GetMediaId(): m for m in clips(tl)}
    both = [c for c in cs if c['full_ok'] and c['linked']]
    only_prox = [c for c in cs if not c['full_ok'] and c['linked'] and c['prox_ok']]
    doomed = [c for c in cs if not c['full_ok'] and not (c['linked'] and c['prox_ok'])]
    print('clips used on "%s": %d | original present + proxy linked: %d | original MISSING + usable proxy: %d | '
          'original present, no proxy: %d | original missing and NO usable proxy: %d' %
          (a[1], len(cs), len(both), len(only_prox), sum(1 for c in cs if c['full_ok'] and not c['linked']), len(doomed)))
    for c in doomed[:10]:
        print('  would still fail:', c['name'], c['full'][:70])
    if a[0] == 'status':
        return
    man = a[2]
    if a[0] == 'apply':
        if doomed and '--force' not in a:
            sys.exit('STOP: %d clips have no original and no usable proxy; the render would still fail' % len(doomed))
        json.dump([dict(id=c['id'], name=c['name'], full=c['full'], proxy=c['proxy']) for c in both], open(man, 'w', encoding="utf-8"), indent=1)
        print('manifest written FIRST: %d links -> %s' % (len(both), man))
        if '--dry-run' in a:
            print('dry run: nothing unlinked'); return
        bad = [c['name'] for c in both if not byid[c['id']].UnlinkProxyMedia()]
        after = [classify(m) for m in clips(tl)]
        still = [c for c in after if c['full_ok'] and c['linked']]
        kept = [c for c in after if not c['full_ok'] and c['linked'] and c['prox_ok']]
        print('readback: originals-present clips still linked: %d | missing-original clips still on proxy: %d (was %d) | refused: %d' %
              (len(still), len(kept), len(only_prox), len(bad)))
        sys.exit(0 if not still and len(kept) == len(only_prox) and not bad else 1)
    if a[0] == 'restore':
        ent = json.load(open(man, encoding="utf-8")); bad = 0
        for e in ent:
            m = byid.get(e['id'])
            if not m or not m.LinkProxyMedia(e['proxy']):
                bad += 1; print('FAILED to relink', e['name'])
        after = [classify(m) for m in clips(tl)]
        print('restored %d of %d; originals-present clips now linked: %d' % (len(ent) - bad, len(ent), sum(1 for c in after if c['full_ok'] and c['linked'])))
        sys.exit(0 if not bad else 1)


if __name__ == '__main__':
    main(sys.argv[1:])
