"""Render the five office skins. Uses only the bundled bear clips and clothing stills.
All coordinates refer to the original 440 px frame. No per-frame segmentation
of clothing: fixed textile layers follow two articulated arms and a torso.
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

def ramp(x):
    t=np.clip(x,0,1)
    return t*t*(3-2*t)

def outfit(sid):
    img=Image.open(ROOT/'assets/outfit_sources'/(sid+'.png')).convert('RGBA')
    img=np.array(img.resize((N,N),Image.Resampling.LANCZOS))
    alpha=img[:,:,3]/np.float32(255)
    rgb=extend(img[:,:,:3],alpha>.92)
    # The torso, shoulder and upper arm are continuous in the photo. Keep
    # their seams, use the inside of the garment to complete the hidden hem.
    torso=shape([(101,222),(139,161),(291,161),(321,222),(306,267),
                 (318,352),(315,359),(305,362),(114,362),(104,358),(102,349),(116,272)],1)
    torso*=np.clip((362-Y)/2,0,1)
    torso*=np.maximum(alpha,ramp((Y-244)/34))
    torso[(Y<186)&(X>146)&(X<286)]=0
    fold=ramp((Y-269)/52)
    tx=X+fold*(2*np.maximum(123-X,0)-2*np.maximum(X-285,0))
    body=layer(warp(rgb,tx,np.minimum(Y,360)),torso)
    sleeves=[]
    cr=cv.cvtColor(rgb,cv.COLOR_RGB2YCrCb)[:,:,1]
    for right in (False,True):
        u=429-X if right else X
        ax=337 if right else 60
        # Do not include skin, the original hands or the desktop.
        cap=330+np.minimum(18,0.014*(X-ax)**2)
        valid=(alpha>.92)&(Y<cap)&(Y>198)&(u<157)
        valid&=~((Y>314)&(cr>142)&(abs(X-ax)<46))
        clean=extend(rgb,valid)
        # Round the elbow behind the foreground cuff. Carry cloth into
        # the armpit so no holes appear as the hand leaves the keyboard.
        ex=341 if right else 77
        # Remap the last fold over the elbow instead of allowing the
        # still's pointed cuff or fingers to become part of its silhouette.
        inside=ramp((u-98)/13)*ramp((Y-250)/22)
        ellipse=((X-ex)/48)**2+((Y-304)/42)**2
        rounded=ramp((1.04-ellipse)*10)
        t=ramp((Y-278)/35)
        outer=(np.where(valid,X,0).max(1) if right else np.where(valid,X,440).min(1))
        edge=outer[:,None]
        w=48*np.sqrt(np.maximum(0,1-((Y-304)/42)**2))
        dist=((edge-X) if right else (X-edge))*(1-t)+(w-abs(X-ex))*t
        curved=ramp((dist+1.4)/2.8)
        join=ramp((Y-270)/14)
        upper=(1-join)*np.maximum(alpha,inside)+join*curved
        upper=np.where(Y>=313,np.minimum(rounded,upper),upper)
        upper*=ramp((153-u)/20)*ramp((Y-191)/17)
        # Use photo texture inside the silhouette and reflect short margins
        # across the outer sleeve edge to avoid streaks on the fabric.
        bound=outer+(-3 if right else 3)
        bound=cv.GaussianBlur(bound[:,None],(1,9),0,sigmaY=2)
        edge=np.minimum(X,bound) if right else np.maximum(X,bound)
        clean=warp(clean,np.where(Y<329,2*edge-X,X),Y)
        forearm=np.float32(clean)
        # The elbow folds disappear into shadow below the mid forearm.
        # Wrap the cloth under the forearm, following the crease into
        # the elbow instead of stretching one row across its underside.
        under=np.maximum(Y-281+.001*(X-ex)**2,0)
        upper_rgb=warp(forearm,X+.002*(ex-X)*under,Y-.0062*under**2)
        shade=ramp((Y-288)/53)[:,:,None]
        upper_rgb=upper_rgb*(1-shade)+cv.GaussianBlur(upper_rgb,(5,5),.92)*.64*shade
        # Use the cuff centre from the individual reference, rather than
        # the video wrist position. Do not sample the shirt front.
        cuff={'mon_suit':(64,336),'tue_shirt':(58,341),'wed_plaid':(61,334),
              'thu_knit':(60,333),'fri_hoodie':(62,336)}[sid][right]
        sleeves.append((layer(upper_rgb,upper),forearm,cuff))
    return body,*sleeves

def garment(parts,pose):
    dx,dy,lx,ly,rx,ry=np.float32(pose[:6])
    elbows=pose[6:] if len(pose)>6 else (lx,ly,rx,ry)
    body,left,right=parts
    base=warp(body,X-dx,Y-dy*np.clip((362-Y)/125,0,1))
    for side,(arm,px,py,ax) in enumerate([(left,lx,ly,60),(right,rx,ry,337)]):
        upper,sleeve,cuff=arm
        hx,hy=elbows[2*side:2*side+2]
        reach=px-ax
        out=ramp((hx-337)/45) if side else 0.
        # Upper arm remains fixed at the shoulder. Only a fraction of
        # hand movement reaches the elbow, on a slower time scale.
        bend=ramp((Y-212-dy)/106)
        ex=(hx-ax)*(.31+.04*out)
        ey=np.clip((hy-330)*.25,-17,4)
        xo=X-dx*(1-bend)-ex*bend
        yo=Y-dy*(1-bend)-ey*bend
        widen=(.035+.09*out)*bend
        xo+=(342-xo if side else 76-xo)*widen
        upper_part=warp(upper,xo,yo)
        base=over(base,upper_part)
        # Rigid forearm, hinged near the elbow. The tilt depends on the
        # projected wrist-to-elbow vector. Keep the knit and plaid square.
        lift=ramp((309-py)/32)
        angle=np.arctan2(reach-ex,57)*.56*(1-lift)
        c,s=np.cos(angle),np.sin(angle)
        # The projected forearm is rounded across and along the camera
        # axis. The end of the sleeve is slightly behind the palm.
        x=X-px+(6*out if side else 0)
        y=Y-max(py,309)+lift*(.10*np.maximum(309-py,0)+7)
        scale=1.04+.055*out+.045*lift
        mx=cuff+(c*x-s*y)/scale
        my=330+(s*x+c*y)/scale
        my+=.83*ramp((y+37)/35)*(330+y/scale-my)
        # During the keyboard lift the sleeve turns away, revealing
        # folded fabric beneath the cuff instead of a flat sleeve opening.
        my-=lift*1.88*np.maximum(my-315,0)
        # Keep the visible hem within cloth when the wrist rotates out of
        # the opening. The reference includes a dark shadow inside the cuff.
        hem=323+.008*(mx-cuff)**2
        my-=1.35*np.maximum(my-hem,0)
        fabric=warp(sleeve,mx,my)
        lean=(.06 if side else -.27)+1.15*s
        cent=x-lean*y
        width=40+2*out
        dist=(cent/width)**2+((y+11)/37)**2
        alpha=ramp((1.065-dist)*7.4)
        # Only blend the two photographic layers on fabric. The outer
        # contour is always opaque up to a single antialiased edge.
        blend=ramp((-y-11)/33)
        # Keep an opaque contour wherever the forearm extends beyond
        # the elbow. Soften only the internal colour seam.
        overlap=smooth(upper_part[:,:,3]/255,5)
        seam=np.maximum(blend,.90*ramp((abs(cent)-24)/17))
        alpha*=1-seam*ramp((overlap-.02)/.98)
        shade=1-.15*ramp((abs(cent)-27)/14)-.10*ramp((-y-24)/20)
        part=layer(fabric*shade[:,:,None],alpha)
        shadow=smooth(part[:,:,3]/255,3)
        base[:,:,:3]*=(1-.16*shadow)[:,:,None]
        base=over(base,part)
    return base

def pose_path(layers,action):
    path=np.float32([row[2] for row in layers])
    assert np.isfinite(path).all(),action
    def lowpass(a,sigma):
        return cv.GaussianBlur(a,(1,13),0,sigmaY=sigma,borderType=cv.BORDER_REPLICATE)
    hands=path[:,2:]
    # Filter stationary jitter more than active key presses. The elbow
    # has its own inertia, independent of rapid wrist motion.
    wrist={'idle':1.35,'mouse':1.25,'typing':.67,'slam':.55}[action]
    elbow={'idle':2.,'mouse':2.7,'typing':2.1,'slam':1.05}[action]
    return np.hstack((lowpass(path[:,:2],1.65),lowpass(hands,wrist),lowpass(hands,elbow)))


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
    # Keep the original fingertips, but do not expand the white ribbing
    # of the source garment onto the working outfit at the wrist.
    opening=np.zeros((N,N),np.float32)
    coverage=np.zeros_like(opening)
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
        u=np.abs(X-x)
        cap=top+2.6+np.minimum(.016*u*u,26)
        edge=ramp((Y-cap+1.5)/3)
        # A continuous wrist arc avoids holes caused by low-chroma
        # highlights on the skin. Hand segmentation still defines the sides.
        side=ramp((u-26)/9)
        hand=smooth(cv.erode(np.uint8(m),kernel(3)),.95)
        weight=(1-ramp((Y-top-24)/10))*(1-ramp((u-45)/11))
        weight*=ramp((362-Y)/3)
        opening+=weight*edge*(1-side+side*hand)
        coverage+=weight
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
    matte=m*(1-coverage)+opening
    # Reject any remaining cream fabric at the lateral edges of the wrist.
    warm=a[:,:,0].astype(np.float32)-a[:,:,2]
    matte*=1-ramp((51-warm)/14)*ramp((a[:,:,1].astype(np.float32)-149)/35)*ramp((362-Y)/3)
    return layer(a[:,:,:3],matte*a[:,:,3]/255),pose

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

def reach_motion():
    """Eight intermediate poses, in either direction, with the desk kept still."""
    rest=next(frames('bear','idle'))
    mouse=next(frames('bear','mouse'))
    head0,neck0=head_and_pose(rest,-1)
    head1,neck1=head_and_pose(mouse,-1)
    front0,hands0=grip(rest)
    front1,hands1=grip(mouse)
    a,b=np.float32(neck0+hands0),np.float32(neck1+hands1)
    # The mouse clip exposes the whole keyboard, and the lifted keyboard
    # exposes the complete mouse. Neither object travels with the fingers.
    desk=front1.copy()
    desk[:,351:]=0
    still=list(frames('bear','slam'))[32]
    hardware=layer(still[:,:,:3],(X>355)*(Y>365)*still[:,:,3]/np.float32(255))
    palms=[]
    for f,front in [(rest,front0),(mouse,front1)]:
        mask=max(skin_components(f),key=lambda m:np.where(m)[1].mean())
        mask=np.uint8(mask)
        if f is rest:
            # Drop the desk shadow joined to the little finger.
            mask[(Y>396)|((Y>389)&(X>315)&(X<340))]=0
        palm=front*smooth(cv.dilate(mask,kernel(3)),.75)[:,:,None]
        palms.append(palm)
    for k in range(1,9):
        t=k/9
        u=t*t*(3-2*t)
        arc=np.sin(np.pi*u)
        pose=a+(b-a)*u
        pose[5]-=13*arc
        # Rotate the palm around the wrist, with a change of grip at the
        # fastest part of the arc. Use one hand silhouette at any instant.
        j=int(k>4)
        src=b if j else a
        angle=.55*(u-j)
        c,s=np.cos(angle),np.sin(angle)
        x=X-pose[4]
        y=Y-pose[5]
        mx=src[4]+c*x-s*y
        my=src[5]+s*x+c*y
        hand=warp(palms[j],mx,my)
        hand=cv.GaussianBlur(hand,(9,3),sigmaX=.28+1.22*arc**2,sigmaY=.48)
        front=desk.copy()
        front[:,:135]=cv.addWeighted(front0[:,:135],1-u,front1[:,:135],u,0)
        # The mouse slides a little as the hand settles on it.
        slide=ramp((u-.54)/.46)
        front=over(front,warp(hardware,X+10*slide,Y-2*slide))
        front=over(front,hand)
        head=cv.addWeighted(head0,1-u,head1,u,0)
        yield head,front,pose


def return_path(path):
    """Find short reverse routes through similar poses, penalizing large jumps."""
    q=path[:,:6]
    cost=[0.]
    prev=[0]
    for i in range(1,len(q)):
        delta=np.linalg.norm(q[i]-q[:i],axis=1)
        choices=np.asarray(cost)+1+(delta/11)**3
        j=int(np.argmin(choices))
        prev.append(j)
        cost.append(choices[j])
    return prev

def build(ids,actions):
    textures={sid:outfit(sid) for sid in ids}
    meta=json.loads((SKINS/'bear/meta.json').read_text(encoding='utf-8'))
    for action in actions:
        if action=='reach':
            clip=[]
            layers=list(reach_motion())
            path=np.float32([row[2] for row in layers])
        else:
            clip=list(frames('bear',action))
            layers=list(motion(clip,action))
            path=pose_path(layers,action)
        for sid,parts in textures.items():
            out=[]
            for (head,front,_),pose in zip(layers,path):
                result=over(over(garment(parts,pose),head),front)
                out.append(Image.fromarray(straight(result)))
            folder=SKINS/sid
            folder.mkdir(exist_ok=True)
            fps=60 if action=='reach' else meta.get(action+'_fps',meta['fps'])
            out[0].save(folder/(action+'.webp'),save_all=True,append_images=out[1:],
                        duration=round(1000/fps),loop=0,lossless=True,method=0,exact=True)
            if action=='idle':out[0].save(folder/'poster.webp',lossless=True,exact=True)
            data=dict(meta,id=sid,name=NAMES[sid],frame_size=N,source='bear-layered-v6',
                      slam_impact_frame=38,frame_counts={})
            if action=='typing':
                data['typing_return']=return_path(path)
            elif (folder/'meta.json').exists():
                old=json.loads((folder/'meta.json').read_text(encoding='utf8'))
                if 'typing_return' in old:data['typing_return']=old['typing_return']
            for act in ('idle','typing','mouse','slam','reach'):
                if (folder/(act+'.webp')).exists():
                    with Image.open(folder/(act+'.webp')) as im:data['frame_counts'][act]=im.n_frames
            (folder/'meta.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
            print(sid,action,len(out),flush=True)
        del layers,clip

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--skin',choices=NAMES,action='append')
    p.add_argument('--action',choices=['idle','typing','mouse','slam','reach'],action='append')
    args=p.parse_args()
    build(args.skin or list(NAMES),args.action or ['idle','slam','typing','mouse','reach'])
