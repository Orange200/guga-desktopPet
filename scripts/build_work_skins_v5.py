"""Render the five office skins. Uses only the bundled bear clips and clothing stills.
All coordinates refer to the original 440 px frame. No per-frame segmentation
of clothing: the same three garment mattes follow the shoulders and wrists.
"""
import argparse
import json
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image, ImageSequence

ROOT = Path(__file__).resolve().parents[1]
SKINS = ROOT/'assets/skins'
NAMES = {'mon_suit':'周一·藏蓝西装','tue_shirt':'周二·干净白衬衫',
         'wed_plaid':'周三·细格衬衫','thu_knit':'周四·燕麦针织衫',
         'fri_hoodie':'周五·鼠尾草卫衣'}
N=440
Y,X=np.indices((N,N),np.float32)
cv.setNumThreads(2)

def frames(sid, action):
    with Image.open(SKINS/sid/(action+'.webp')) as im:
        for f in ImageSequence.Iterator(im):
            yield np.array(f.convert('RGBA'))

def smooth(a, sigma=1):
    return cv.GaussianBlur(a.astype(np.float32),(0,0),sigma)

def shape(points,sigma=0.8):
    mask=np.zeros((N,N),np.uint8)
    cv.fillPoly(mask,[np.int32(points)],1)
    return smooth(mask,sigma)

def kernel(n):
    return cv.getStructuringElement(cv.MORPH_ELLIPSE,(n,n))

def layer(rgb,alpha):
    a=alpha[:,:,None].astype(np.float32)
    return np.concatenate((rgb*a,a*255),axis=2)

def over(back,front):
    return front+back*(1-front[:,:,3:]/255)

def straight(a):
    a[:,:,:3]*=255/np.maximum(a[:,:,3:],0.001)
    return np.uint8(np.clip(np.rint(a),0,255))

def warp(layer,x,y):
    return cv.remap(layer,np.float32(x),np.float32(y),cv.INTER_LINEAR)

def extend(rgb,valid):
    _,labels=cv.distanceTransformWithLabels(np.uint8(~valid),cv.DIST_L2,5,labelType=cv.DIST_LABEL_PIXEL)
    palette=np.zeros((labels.max()+1,3),np.uint8)
    palette[labels[valid]]=rgb[valid]
    return palette[labels]

def outfit(sid):
    img=Image.open(ROOT/'assets/outfit_sources'/(sid+'.png')).convert('RGBA')
    img=np.array(img.resize((N,N),Image.Resampling.LANCZOS))
    alpha=img[:,:,3]/np.float32(255)
    rgb=extend(img[:,:,:3],alpha>.92)
    # Hide the face and hands baked into the references, including antialiased edges.
    # Preserve the real cloth edge from the still instead of the flickering video matte.
    torso=shape([(101,222),(139,161),(291,161),(321,222),(302,276),
                 (307,357),(295,362),(126,362),(113,358),(118,276)],2)
    torso*=np.clip((362-Y)/2,0,1)
    torso*=np.maximum(alpha,np.clip((Y-250)/34,0,1))
    torso[(Y<186)&(X>146)&(X<286)]=0
    # Continue the torso's pattern where the reference hand overlaps the hem.
    fold=np.clip((Y-292)/50,0,1)
    # Stop before the keyboard baked into some garment references.
    hem=np.minimum(Y,360)
    torso_rgb=warp(rgb, X-2*np.maximum(X-278,0)*fold,hem)
    torso_rgb=warp(torso_rgb,X+2*np.maximum(123-X,0)*fold,Y)
    body=layer(torso_rgb,torso)
    sleeves=[]
    for right in [False,True]:
        # Separate sleeves on the original seams. Fill uncovered cuff ends
        # with the closest textile instead of projecting the AI hands.
        u=429-X if right else X
        sx=337 if right else 60
        cap=330+np.minimum(18,0.014*(X-sx)**2)
        if sid in ('fri_hoodie','thu_knit'): cap+=1
        if sid=='mon_suit' and right:cap+=1
        mask=(alpha>.92)&(Y<cap)&(Y>199)&(u<145)
        chroma=cv.cvtColor(rgb,cv.COLOR_RGB2YCrCb)[:,:,1]
        mask&=~((Y>315)&(chroma>142)&(abs(X-sx)<46))
        clean=extend(rgb,mask)
        points=[(2,216),(85,193),(102,217),(128,259),(127,284),(112,319),
                (104,347),(91,357),(37,359),(18,347),(2,340)]
        if right:
            points=[(429-x-int(np.clip((y-270)*.35,0,27)),y) for x,y in points]
        arm=shape(points,1.4)*cv.morphologyEx(alpha,cv.MORPH_OPEN,kernel(5))
        # Project the forearm itself at full lift, not the underside of a shirt cuff.
        up=warp(clean,X,np.minimum(Y,630-Y))
        sleeves.append((layer(clean,arm),layer(up,arm)))
    return (body,*sleeves)

def garment(parts,pose):
    dx,dy,lx,ly,rx,ry=pose
    body,left,right=parts
    base=warp(body,X-dx,Y-dy*np.clip((362-Y)/125,0,1))
    for arm,px,py,ax in [(left,lx,ly,60),(right,rx,ry,337)]:
        # Bend around the shoulder. As the hands turn upwards the forearm
        # foreshortens and the elbows stay below the keyboard.
        end=max(py+22,310)
        t=np.clip((Y-218-dy)/(end-218-dy),0,1)
        ease=t*t*(3-2*t)*t**.85
        mx=X-(px-ax)*ease-dx*(1-ease)
        my=Y-(end-353)*t-dy*(1-t)
        raised=float(np.clip((309-py)/24,0,1))
        tex=cv.addWeighted(arm[0],1-raised,arm[1],raised,0) if raised else arm[0]
        part=warp(tex,mx,my)
        edge=356-6*raised-(.006+.009*raised)*(mx-ax)**2
        part*=np.clip((edge-my)*.5,0,1)[:,:,None]
        base=over(base,part)
    return base

# Top of keys, lower housing, and the two grips, traced on the actual video.
# These are foreground occluders, never input to a fabric warp.
LIFT={
 27:(301,329,270,329,269,335),
 28:(277,311,250,318,250,322),
 29:(243,295,227,302,225,300),
 30:(225,284,214,292,212,290),
 31:(211,277,204,286,203,285),
 32:(208,275,201,284,200,283),
 33:(208,275,201,284,200,283),
 34:(212,278,205,288,204,287),
 35:(237,290,220,300,220,299),
 36:(275,310,248,316,248,317),
}
# A section of the source is transparent below y=350. Reconstruct the
# missing travel using the nearest intact grip, keeping the desk mouse fixed.
# anchor frame, keyboard top, bottom, lateral displacement, vertical blur
PATCH={
 23:(22,358,421,1,0),24:(22,349,408,3,1),25:(22,334,390,4,1.6),
 26:(22,317,361,5,2.3),37:(41,321,369,5,3.5),38:(41,363,425,0,1.5),
 39:(41,360,422,0,0.6),40:(41,362,424,0,0)
}

def skin_components(a):
    cr=cv.cvtColor(a[:,:,:3],cv.COLOR_RGB2YCrCb)[:,:,1]
    mask=np.uint8((cr>=145)&(a[:,:,3]>60))
    mask=cv.morphologyEx(mask,cv.MORPH_OPEN,kernel(7))
    _,lbl,st,_=cv.connectedComponentsWithStats(mask)
    return [lbl==j for j in range(1,len(st)) if st[j,4]>700]

def head_and_pose(a,i):
    head=max(skin_components(a),key=lambda m:m.sum())
    ys,xs=np.where(head&(Y>184)&(Y<260))
    cx=np.median(xs[ys<201])
    low=np.percentile(ys,99.8)
    face=cv.morphologyEx(head.astype(np.uint8),cv.MORPH_CLOSE,kernel(15))
    face=cv.dilate(face,kernel(3))
    # The brown print next to the jaw has almost the same chroma as the neck.
    # Restrict the lower edge by the measured cheek line.
    face[(Y>196)&(abs(X-cx)>np.maximum(40,66-(Y-196)*.93))]=0
    face[(Y<194)&(abs(X-214)<135)]=1
    face[(Y<214)&(abs(X-cx)<49)]=1
    m=smooth(face,0.85)
    m[(Y<183)&(abs(X-214)<135)]=1
    # The board masks the chin at the apex, so ignore the occluded landmark.
    dy=-14 if 29<=i<=35 else np.clip(low-251,-14,4)
    return layer(a[:,:,:3],m*a[:,:,3]/255),[float(cx-214)*.65,dy]

def grip(a):
    hands=[m for m in skin_components(a) if np.where(m)[0].min()>280]
    assert len(hands)==2,len(hands)
    hands.sort(key=lambda m:np.where(m)[1].mean())
    pose=[]
    mask=np.zeros((N,N),np.uint8)
    for m in hands:
        yy,xx=np.where(m)
        top=np.percentile(yy,1)
        x0=np.median(xx[(yy>342)&(yy<352)])
        x=.6*np.median(xx[yy<top+13])+.4*x0
        # Bound the wrist by the curved upper edge of the palm. Small
        # printed bears occasionally touch the skin component in the source.
        top=np.percentile(yy[abs(xx-x0)<11],2)
        m=m&(Y>=top-2+np.minimum(25,.012*(X-x)**2))
        pose.extend((x,top))
        mask[m]=1
    mask=cv.dilate(mask,kernel(5))
    mask=cv.morphologyEx(mask,cv.MORPH_CLOSE,kernel(9))
    # Keep the actual desk objects. Remove the floating bits of the bear
    # print in the horizontal transparent gap between shirt and keyboard.
    palm=mask.copy()
    mask[Y>=362]=1
    m=smooth(mask,.8)
    m[Y>=362]=1
    # Erase the stray flecks between the keyboard and the moving mouse.
    gap=(Y>=362)&(Y<381)&(X>336+.27*(Y-362))&(X<364)
    m[gap]=smooth(palm,.8)[gap]
    return layer(a[:,:,:3],m*a[:,:,3]/255),pose

def flying(a,i):
    top,bottom,lt,lb,rt,rb=LIFT[i]
    board=shape([(28,top+2),(51,top+1),(300,top-3),(349,top-2),
                 (348,bottom-4),(325,bottom-1),(59,bottom+1),(26,bottom-3)],.9)
    left=shape([(10,lt+15),(28,lt+2),(47,lt),(61,lt+2),(77,top+1),
                (72,bottom-6),(57,lb-2),(41,lb),(29,lb-4),(13,lb-16)],1.45)
    right=shape([(314,top),(332,rt+3),(350,rt),(367,rt+2),(381,rt+15),
                 (381,rb-18),(372,rb-4),(356,rb),(338,rb-4),(318,bottom-5)],1.4)
    mask=np.maximum(board,np.maximum(left,right))
    mask[(X>355)&(Y>365)]=1
    return layer(a[:,:,:3],mask*a[:,:,3]/255),[57,lt+14,346,rt+14]

def restore(clip,i):
    anchor,top,end,dx,blur=PATCH[i]
    ref,p=grip(clip[anchor])
    # Trim the table shadow and mouse along the outer grip.
    edge=shape([(0,290),(380,290),(380,352),(372,377),(355,396),
                (343,399),(350,425),(0,425)],1.2)
    ref*=edge[:,:,None]
    sy=(end-top)/63
    # Keep the wrist round while the keyboard rotates about its upper lip.
    fy=Y-top
    my=362+np.where(fy<0,fy,fy/sy)
    board=warp(ref,X-dx,my)
    if blur:board=cv.GaussianBlur(board,(1,21),sigmaX=0,sigmaY=blur)
    mouse=clip[32]
    board=over(layer(mouse[:,:,:3],((X>356)&(Y>365))*mouse[:,:,3]/np.float32(255)),board)
    return board,[p[0]+dx,p[1]+top-362,p[2]+dx,p[3]+top-362]

def motion(clip,action):
    for n,a in enumerate(clip):
        i=n if action=='slam' else -1
        head,neck=head_and_pose(a,i)
        if i in LIFT:front,hands=flying(a,i)
        elif i in PATCH:front,hands=restore(clip,i)
        else:front,hands=grip(a)
        yield head,front,neck+hands

def build(ids,actions):
    textures={sid:outfit(sid) for sid in ids}
    meta=json.loads((SKINS/'bear/meta.json').read_text(encoding='utf-8'))
    for action in actions:
        clip=list(frames('bear',action))
        layers=list(motion(clip,action))
        path=np.float32([row[2] for row in layers])
        assert np.isfinite(path).all(),action
        path[:,:2]=cv.GaussianBlur(path[:,:2],(1,9),0,sigmaY=1.65,borderType=cv.BORDER_REPLICATE)
        sigma={'idle':1.5,'mouse':1.35,'typing':.9,'slam':.75}[action]
        path[:,2:]=cv.GaussianBlur(path[:,2:],(1,9),0,sigmaY=sigma,borderType=cv.BORDER_REPLICATE)
        if action=='slam':
            # Optional companion clip for the original weekend skin. The raw
            # bear file stays untouched and remains the reproducible source.
            repaired=[]
            for i,a in enumerate(clip):
                if i in PATCH:
                    base=layer(a[:,:,:3],a[:,:,3]/np.float32(255)*(Y<351))
                    a=straight(over(base,layers[i][1]))
                repaired.append(Image.fromarray(a))
            repaired[0].save(SKINS/'bear/slam_repaired.webp',save_all=True,
                append_images=repaired[1:],duration=33,loop=0,lossless=True,method=0,exact=True)
        for sid,parts in textures.items():
            out=[]
            for (head,front,_),pose in zip(layers,path):
                result=over(over(garment(parts,pose),head),front)
                out.append(Image.fromarray(straight(result)))
            folder=SKINS/sid
            folder.mkdir(exist_ok=True)
            fps=meta.get(action+'_fps',meta['fps'])
            out[0].save(folder/(action+'.webp'),save_all=True,append_images=out[1:],
                        duration=round(1000/fps),loop=0,lossless=True,method=0,exact=True)
            if action=='idle':out[0].save(folder/'poster.webp',lossless=True,exact=True)
            data=dict(meta,id=sid,name=NAMES[sid],frame_size=N,source='bear-layered-v5',
                      slam_impact_frame=38,frame_counts={})
            for act in ('idle','typing','mouse','slam'):
                if (folder/(act+'.webp')).exists():
                    with Image.open(folder/(act+'.webp')) as im:data['frame_counts'][act]=im.n_frames
            (folder/'meta.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
            print(sid,action,len(out),flush=True)
        del layers,clip

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--skin',choices=NAMES,action='append')
    p.add_argument('--action',choices=['idle','typing','mouse','slam'],action='append')
    args=p.parse_args()
    build(args.skin or list(NAMES),args.action or ['idle','slam','typing','mouse'])
