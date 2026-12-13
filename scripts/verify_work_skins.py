"""Regression checks for the encoded clips. No app launch or input hooks."""
import json
import numpy as np
from build_work_skins_v5 import NAMES, SKINS, frames

# Measured keybed centre and an interior strip at each phase (independent
# of the compositor's masks). A frame count alone will not catch a bad matte.
HEIGHTS=[393]*23+[388,378,360,338,315,294,268,255,244,241,241,245,263,292,345,393,391,393]+[393]*10

def keyboard(b,i,ref):
    h=HEIGHTS[i]
    strip=b[h-7:h+7,86:309]
    assert strip[:,:,3].min()>=250,(i,'missing board')
    assert float(strip[:,:,:3].mean())>135,(i,'dark or obscured board')
    if 27<=i<=36 or i<23 or i>40:
        assert np.array_equal(strip,ref[h-7:h+7,86:309]),(i,'original keys covered')

def check():
    count=0
    for sid in NAMES:
        meta=json.loads((SKINS/sid/'meta.json').read_text(encoding='utf-8'))
        assert meta['source']=='bear-layered-v5' and meta['slam_impact_frame']==38
        assert meta['frame_counts']==dict(idle=6,mouse=97,typing=97,slam=51)
    for action in ('slam','typing','mouse','idle'):
        original=list(frames('bear',action))
        for sid in list(NAMES)+(['bear'] if action=='slam' else []):
            n=0
            for i,b in enumerate(frames(sid,'slam_repaired' if sid=='bear' else action)):
                a=original[i]
                assert b.shape==(440,440,4)
                # Original eyes and facial expression, including on the way up.
                assert np.array_equal(a[85:174,160:270],b[85:174,160:270]),(sid,action,i,'face')
                if action=='slam':
                    keyboard(b,i,a)
                else:
                    assert np.array_equal(b[383:415,106:295],a[383:415,106:295])
                n+=1
            assert n==len(original),(sid,action,n)
            print(sid,action,n,flush=True)
            count+=n
    assert count==1306
    print('PASS: 1255 office frames and 51 bear frames. All 306 keyboard strips opaque.')
if __name__=='__main__':check()
