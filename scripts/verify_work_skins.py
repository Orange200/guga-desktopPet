"""Regression checks for the encoded clips. No app launch or input hooks."""
import json
import numpy as np
from build_work_skins_v6 import NAMES, SKINS, frames, grip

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

def reach_and_return(sid,meta,hands):
    # Test *encoded* poses independently from the generator and the Qt clock.
    path=meta['typing_return']
    assert len(path)==len(hands) and path[0]==0
    steps=[0]
    for i,j in enumerate(path[1:],1):
        assert 0<=j<i
        steps.append(1+steps[j])
        # No more than 15 pixels per hand between consecutive return poses.
        assert np.linalg.norm((hands[i]-hands[j]).reshape(2,2),axis=1).max()<=15
    assert max(steps)<=16
    a=next(frames(sid,'idle'))
    b=next(frames(sid,'mouse'))
    bridge=list(frames(sid,'reach'))
    assert len(bridge)==8
    for i,f in enumerate(bridge):
        assert f.shape==a.shape==b.shape
        assert np.array_equal(f[383:415,140:260],b[383:415,140:260]),(sid,i,'moving keys')
        # No ghost gap between shoulder and forearm in mid-reach.
        assert f[290:314,249:355,3].min()>=240,(sid,i,'detached sleeve')
        assert f[390:408,381:415,3].min()>=240,(sid,i,'missing mouse')
    return len(bridge)

def cuff_pixels(frame,wrists):
    # The suit and plaid cuff have no white trim. Sample the moving
    # wrist arc, counting bright, near-neutral flecks from the bear outfit.
    count=0
    for x,y in wrists.reshape(2,2):
        dx=np.arange(-27,28)
        cols=np.rint(x+dx).astype(int)
        rows=np.rint(y+.016*dx**2).astype(int)+np.arange(-5,6)[:,None]
        rgb=frame[rows,cols,:3].astype(int)
        count+=np.count_nonzero((rgb.min(2)>165)&(rgb[:,:,0]-rgb[:,:,2]<35))
    return count

def check():
    count=0
    hands=np.float32([grip(a)[1] for a in frames("bear","typing")])
    for sid in NAMES:
        meta=json.loads((SKINS/sid/'meta.json').read_text(encoding='utf-8'))
        assert meta['source']=='bear-layered-v6' and meta['slam_impact_frame']==38
        assert meta['frame_counts']==dict(idle=6,mouse=97,typing=97,slam=51,reach=8)
        count+=reach_and_return(sid,meta,hands)
    for action in ('slam','typing','mouse','idle'):
        original=list(frames('bear',action))
        if action!='slam':
            wrists=hands if action=='typing' else np.float32([grip(a)[1] for a in original])
        for sid in list(NAMES)+(['bear'] if action=='slam' else []):
            n=0
            last=None
            for i,b in enumerate(frames(sid,'slam_repaired' if sid=='bear' else action)):
                a=original[i]
                assert b.shape==(440,440,4)
                # Original eyes and facial expression, including on the way up.
                assert np.array_equal(a[85:174,160:270],b[85:174,160:270]),(sid,action,i,'face')
                if action=='slam':
                    keyboard(b,i,a)
                else:
                    assert np.array_equal(b[383:415,106:295],a[383:415,106:295])
                    if sid in ('wed_plaid','mon_suit'):
                        assert cuff_pixels(b,wrists[i])<=2,(sid,action,i,'white cuff residue')
                if action=='mouse':
                    # The torso and inner arm must meet throughout the elbow,
                    # while the outer seam may still move with the mouse.
                    assert b[280:321,255:360,3].min()>=236,(sid,i,'open armpit')
                    silhouette=b[276:330,260:430,3].astype(float)/255
                    if last is not None:
                        assert abs(last-silhouette).sum()<70,(sid,i,'unstable elbow')
                    last=silhouette
                n+=1
            assert n==len(original),(sid,action,n)
            print(sid,action,n,flush=True)
            count+=n
    assert count==1346
    print('PASS: 1295 office frames and 51 bear frames. All 306 keyboard strips opaque.')
if __name__=='__main__':check()
