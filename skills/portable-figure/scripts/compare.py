"""Measure *registered* source and redraw PNGs. Optional: Pillow, NumPy, SciPy. No registration, resampling or score=identity claim."""
from pathlib import Path
import argparse,json,math,hashlib
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt

def rgb(path):
    with Image.open(path) as im:
        if im.width*im.height>35_000_000:
            raise ValueError('make a comparison-sized proof first')
        im=im.convert('RGBA')
        bg=Image.new('RGBA',im.size,'white')
        return np.array(Image.alpha_composite(bg,im).convert('RGB'),dtype=np.float32)/255

def mask_extent(mask):
    h,w=mask.shape
    if not mask.any():raise ValueError('no visible foreground')
    ys,xs=np.where(mask)
    return [float(xs.min()/w),float(ys.min()/h),float((w-1-xs.max())/w),float((h-1-ys.max())/h)]

def evaluate(ref,redraw):
    if ref.shape!=redraw.shape or len(ref.shape)!=3 or ref.shape[2]!=3:
        raise ValueError('requires two aligned RGB images at *identical* size')
    h,w,_=ref.shape
    # Use dark line work separately from full-page mean; white area is not evidence of agreement.
    masks=[(im@np.array([.2126,.7152,.0722],np.float32))<.60 for im in (ref,redraw)]
    if not all(m.any() for m in masks):raise ValueError('no dark ink; use manual review for light art')
    tol=max(1,round(.0015*w))
    a,b=masks
    recall=(distance_transform_edt(~b)[a]<=tol).mean()
    precision=(distance_transform_edt(~a)[b]<=tol).mean()
    f=2*precision*recall/(precision+recall) if precision+recall else 0.
    diff=np.abs(ref-redraw)
    mae=float(diff.mean())
    # Exclude near-white even if no dark lines are present at a margin.
    m1,m2=[mask_extent(im.min(axis=2)<.87) for im in (ref,redraw)]
    err=float(np.mean(np.abs(np.array(m1)-np.array(m2))))
    # Relative score is a fixed screen, not perceptual equivalence and not a model ranking.
    geometry=100*(.65*f+.20*(1-mae)+.15*max(0,1-err/.02))
    return dict(registeredPixels=[w,h],RGB_MAE=round(mae,7),darkTolerancePx=tol,
                darkPrecision=round(float(precision),6),darkRecall=round(float(recall),6),darkF1=round(float(f),6),
                sourceMarginsLTRB=[round(v,6)for v in m1],redrawMarginsLTRB=[round(v,6)for v in m2],
                meanMarginError=round(err,6),layoutProxy100=round(geometry,2))
def compare(ref,redraw):
    result=evaluate(rgb(ref),rgb(redraw))
    result['sourceSHA256']=hashlib.sha256(Path(ref).read_bytes()).hexdigest()
    result['redrawSHA256']=hashlib.sha256(Path(redraw).read_bytes()).hexdigest()
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference')
    p.add_argument('redraw')
    z=p.parse_args()
    print(json.dumps(compare(z.reference,z.redraw),indent=2))
