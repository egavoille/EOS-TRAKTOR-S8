import sys, numpy as np
from PIL import Image
def runs(v,minlen=20,gap=15):
    idx=np.flatnonzero(v); out=[]
    if not len(idx): return out
    s=p=idx[0]
    for i in idx[1:]:
        if i-p>gap: out.append((s,p)); s=i
        p=i
    out.append((s,p)); return [r for r in out if r[1]-r[0]>=minlen]
def frames_of(path):
    im=Image.open(path).convert('RGBA'); a=np.array(im)[...,3]>40
    out=[]
    for (y0,y1) in runs(a.any(1)):
        for (x0,x1) in runs(a[y0:y1+1].any(0),gap=25):
            sub=a[y0:y1+1,x0:x1+1]; ys=np.flatnonzero(sub.any(1))
            out.append(im.crop((x0,y0+ys[0],x1+1,y0+ys[-1]+1)))
    return im, out

def frames_2rows(path, cols_gap=25):
    im=Image.open(path).convert('RGBA'); a=np.array(im)[...,3]>40
    H=a.shape[0]; dens=a.sum(1)
    lo,hi=int(H*0.40),int(H*0.60); cut=lo+int(np.argmin(dens[lo:hi]))
    out=[]
    for (ya,yb) in ((0,cut),(cut,H)):
        band=a[ya:yb]
        for (x0,x1) in runs(band.any(0),gap=cols_gap):
            sub=band[:,x0:x1+1]; ys=np.flatnonzero(sub.any(1))
            # ignore les miettes : garde la plus grande composante verticale
            out.append(im.crop((x0,ya+ys[0],x1+1,ya+ys[-1]+1)))
    return im, out, cut, dens[cut]
