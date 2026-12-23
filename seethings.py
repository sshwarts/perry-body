# seethings.py [stereo.jpg ...] : name the things in view and how far they are. No file = one live look.
# YOLOX (Apache-2.0). Options: --model s|m|l  --thr 0.4  --out dir
import sys,os,cv2,numpy as np,time,socket,subprocess,argparse
p=argparse.ArgumentParser(); p.add_argument('files',nargs='*'); p.add_argument('--model',default='m'); p.add_argument('--thr',type=float,default=.4); p.add_argument('--out',default='.'); a=p.parse_args()
C='person bicycle car motorcycle airplane bus train truck boat traffic-light fire-hydrant stop-sign parking-meter bench bird cat dog horse sheep cow elephant bear zebra giraffe backpack umbrella handbag tie suitcase frisbee skis snowboard sports-ball kite baseball-bat baseball-glove skateboard surfboard tennis-racket bottle wine-glass cup fork knife spoon bowl banana apple sandwich orange broccoli carrot hot-dog pizza donut cake chair couch potted-plant bed dining-table toilet tv laptop mouse remote keyboard cell-phone microwave oven toaster sink refrigerator book clock vase scissors teddy-bear hair-drier toothbrush'.split()
net=cv2.dnn.readNetFromONNX(os.path.expanduser(f'~/models/yolox_{a.model}.onnx')); N=640
g=[];s=[]
for st in (8,16,32):
    n=N//st; y,x=np.mgrid[:n,:n]; g.append(np.stack([x,y],-1).reshape(-1,2)); s.append(np.full((n*n,1),st))
g=np.concatenate(g); s=np.concatenate(s)
def run(im,ox,oy):
    r=N/max(im.shape[:2]); q=cv2.resize(im,None,fx=r,fy=r,interpolation=cv2.INTER_AREA); c=np.full((N,N,3),114,np.uint8); c[:q.shape[0],:q.shape[1]]=q
    net.setInput(c.transpose(2,0,1)[None].astype(np.float32)); o=net.forward()[0]
    xy=(o[:,:2]+g)*s/r; wh=np.exp(o[:,2:4])*s/r; sc=o[:,4:5]*o[:,5:]; k=sc.argmax(1); v=sc.max(1); m=v>a.thr
    return [(float(x-w/2+ox),float(y-h/2+oy),float(w),float(h),int(c),float(z)) for (x,y),(w,h),c,z in zip(xy[m],wh[m],k[m],v[m])]
def dist(L,R,b):
    x,y,w,h=b; out=[]; H,W=L.shape
    for fy in (.3,.45,.6,.75):
        for fx in (.3,.5,.7):
            n=32; cx,cy=int(x+w*fx),int(y+h*fy)
            if cx-n-190<0 or cx+n>=W or cy-n<0 or cy+n+22>=H: continue
            t=L[cy-n:cy+n,cx-n:cx+n]
            if t.std()<8: continue
            z=R[cy-n+6:cy+n+22,cx-n-190:cx+n-15]; m=cv2.matchTemplate(z,t,cv2.TM_CCOEFF_NORMED); _,v,_,(mx,my)=cv2.minMaxLoc(m)
            if v>.8: out.append(190-mx)
    if len(out)<3: return None
    d=np.median(out); 
    if np.median(np.abs(np.array(out)-d))>5 or d<=22: return None
    return 33.8/(d-20)
def look():
    f=lambda t:socket.socket(socket.AF_INET,socket.SOCK_DGRAM).sendto(t.encode(),('127.0.0.1',7700)); f('say Looking...')
    subprocess.run(['v4l2-ctl','-d','/dev/video0','--set-fmt-video=width=3840,height=1080,pixelformat=MJPG','--set-parm=30','--stream-mmap','--stream-skip=25','--stream-count=1','--stream-to=/tmp/live.jpg'],capture_output=True)
    f('say Got it!'); subprocess.Popen('sleep 2; echo -n smile > /dev/udp/127.0.0.1/7700',shell=True,executable='/bin/bash'); return '/tmp/live.jpg'
for fn in a.files or [look()]:
    im=cv2.imread(fn); t=time.time(); two=im.shape[1]>2.5*im.shape[0]; W=im.shape[1]//2 if two else im.shape[1]; H=im.shape[0]   # one-eyed pictures get names only
    L,R=im[:,:W],im[:,W:]; d=run(L,0,0)
    for ox in (0,(W-H)//2,W-H): d+=run(L[:,ox:ox+H],ox,0)      # closer look in three overlapping squares
    keep=[]
    for c in sorted(d,key=lambda z:-z[5]):
        def ov(q):
            iw=min(c[0]+c[2],q[0]+q[2])-max(c[0],q[0]); ih=min(c[1]+c[3],q[1]+q[3])-max(c[1],q[1]); i=max(0,iw)*max(0,ih); return i/min(c[2]*c[3],q[2]*q[3])
        if all(q[4]!=c[4] or ov(q)<.6 for q in keep): keep.append(c)
    gl=cv2.cvtColor(L,6); gr=cv2.cvtColor(R,6) if two else None; o=L.copy(); print(os.path.basename(fn),f'{time.time()-t:.1f}s')
    for x,y,w,h,c,v in keep:
        z=dist(gl,gr,(x,y,w,h)) if two else None; mid=abs(x+w/2-960)<480; tag=C[c]+('' if z is None else f' {"" if mid else "~"}{z:.1f}m')
        print('  ',tag,'%.2f'%v,[int(q) for q in (x,y,w,h)]); col=(80,220,80) if C[c] in('person','dog','cat') else (255,180,60)
        x0,y0=max(0,int(x)),max(0,int(y)); cv2.rectangle(o,(x0,y0),(int(x+w),int(y+h)),col,3); (tw,th),_=cv2.getTextSize(tag,0,.9,2)
        ty=max(th+8,y0); cv2.rectangle(o,(x0,ty-th-10),(x0+tw+8,ty),col,-1); cv2.putText(o,tag,(x0+4,ty-6),0,.9,(0,0,0),2)
    cv2.imwrite(f'{a.out}/seen-{os.path.basename(fn)}',o,[1,88])
