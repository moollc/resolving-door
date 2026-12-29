#!/usr/bin/env python3
"""Modify one explicitly located parameter in a saved DRX, retaining all other bytes."""
import re, struct, subprocess
from pathlib import Path
def body(path):
    xml=Path(path).read_text(encoding='utf-8')
    m=re.search(r'<Body>([0-9a-fA-F]+)</Body>',xml)
    b=bytes.fromhex(m[1])
    assert b[1:5]==bytes.fromhex('28b52ffd')
    return xml,m,b[:1],subprocess.check_output(['zstd','-dq','-c'],input=b[1:])
def write(path, data, output):
    xml,m,header,old=body(path)
    assert data!=old
    b=header+subprocess.check_output(['zstd','-q','-c','--no-check',f'--stream-size={len(data)}'],input=data)
    Path(output).write_text(xml[:m.start(1)]+b.hex()+xml[m.end(1):], encoding='utf-8')
    assert body(output)[3]==data
def relocate(src,dst,x,y):
    d=body(src)[3]
    key=b'lightPosXYZ\x12\x11\x3a\x0f\x0d'
    assert d.count(key)==1
    n=d.index(key)+len(key)
    assert d[n+4]==0x15 and d[n+9]==0x1d
    print('old position',struct.unpack('<f',d[n:n+4]),struct.unpack('<f',d[n+5:n+9]))
    d=d[:n]+struct.pack('<f',x)+d[n+4:n+5]+struct.pack('<f',y)+d[n+9:]
    write(src,d,dst)
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description='Move the Relight point in a saved DRX. Usage: drx_relight_position.py INPUT.drx OUTPUT.drx X Y (normalized, Y from bottom).')
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('x',type=float)
    parser.add_argument('y',type=float)
    args=parser.parse_args()
    if not 0<=args.x<=1 or not 0<=args.y<=1:
        parser.error('coordinates must lie within 0 to 1')
    if args.output.exists():
        parser.error('output already exists')
    relocate(args.source,args.output,args.x,args.y)
