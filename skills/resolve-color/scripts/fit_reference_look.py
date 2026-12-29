"""Fit a 33-point cube LUT to paired source and approved stills."""
import argparse, os
from pathlib import Path
import numpy as np
from PIL import Image
def load(p,s=4):
    im=Image.open(p).convert('RGB'); im=im.resize((im.width//s,im.height//s),Image.LANCZOS)
    return np.asarray(im,dtype=np.float64).reshape(-1,3)/255.0
def ycc(x):
    Y=0.2126*x[:,0]+0.7152*x[:,1]+0.0722*x[:,2]; return Y,(x[:,2]-Y)/1.8556,(x[:,0]-Y)/1.5748
def rgb(Y,cb,cr):
    R=Y+1.5748*cr; B=Y+1.8556*cb; G=(Y-0.2126*R-0.0722*B)/0.7152; return np.stack([R,G,B],1)
def smooth(a,k=9):
    p=np.pad(a,k//2,mode='edge'); return np.convolve(p,np.ones(k)/k,mode='valid')
def fit(inp,tgt):
    Yi,cbi,cri=ycc(inp); Yt,cbt,crt=ycc(tgt)
    q=np.linspace(0,1,257); qi=np.quantile(Yi,q); qt=np.quantile(Yt,q)
    qt=np.maximum.accumulate(smooth(qt,5)); qi=np.maximum.accumulate(qi+np.arange(257)*1e-9)
    nb=14; edges=np.linspace(0,1,nb+1); c=(edges[:-1]+edges[1:])/2
    def stats(Y,cb,cr):
        mu=np.zeros((nb,2)); sd=np.ones(nb); w=np.zeros(nb)
        for b in range(nb):
            m=(Y>=edges[b])&(Y<edges[b+1])
            if m.sum()>200:
                mu[b]=[cb[m].mean(),cr[m].mean()]; sd[b]=np.sqrt(cb[m].var()+cr[m].var())+1e-4; w[b]=np.sqrt(m.sum())
        return mu,sd,w
    mi,si,wi=stats(Yi,cbi,cri); mo,so,wo=stats(Yt,cbt,crt)
    def pf(v,w):
        ok=w>0; return np.polyfit(c[ok],v[ok],3,w=w[ok]) if ok.sum()>=4 else np.zeros(4)
    return dict(qi=qi,qt=qt,mi=[pf(mi[:,k],wi) for k in range(2)],mo=[pf(mo[:,k],wo) for k in range(2)],
                gain=pf(np.clip(so/si,0.5,2.0),np.minimum(wi,wo)))
def apply(P,x,strength=1.0):
    Y,cb,cr=ycc(x); Yn=np.interp(Y,P['qi'],P['qt'])
    ev=lambda p,v: np.polyval(p,np.clip(v,0,1))
    g=np.clip(ev(P['gain'],Y),0.6,1.8)
    cb2=g*(cb-ev(P['mi'][0],Y))+ev(P['mo'][0],Yn); cr2=g*(cr-ev(P['mi'][1],Y))+ev(P['mo'][1],Yn)
    o=np.clip(rgb(Yn,cb2,cr2),0,1); return x+(o-x)*strength
def write_cube(P,path,n=33):
    g=np.linspace(0,1,n)
    pts=np.array([[g[i],g[j],g[k]] for k in range(n) for j in range(n) for i in range(n)])
    o=apply(P,pts)
    with open(path,'w', encoding='utf-8') as f:
        f.write('TITLE "%s"\nLUT_3D_SIZE %d\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n'%(os.path.basename(path)[:-5],n))
        for v in o: f.write('%.6f %.6f %.6f\n'%tuple(v))
if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pair', nargs=2, type=Path, action='append', required=True, metavar=('SOURCE', 'TARGET'))
    parser.add_argument('--out', type=Path, required=True, help='New output directory')
    args = parser.parse_args()
    inp = np.concatenate([load(src) for src, target in args.pair])
    tgt = np.concatenate([load(target) for src, target in args.pair])
    P = fit(inp, tgt)
    args.out.mkdir(parents=True, exist_ok=False)
    write_cube(P, args.out / 'look.cube')
    for i, (src, target) in enumerate(args.pair):
        with Image.open(src) as img:
            w, h = img.width // 2, img.height // 2
        y = apply(P, load(src, 2))
        Image.fromarray((y.reshape(h,w,3)*255+.5).astype(np.uint8)).save(args.out / f'check-{i:02d}.png')
    print(args.out / 'look.cube')
