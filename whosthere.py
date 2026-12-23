# whosthere.py : one live look, names the people I know. whosthere.py --sim <name> : offline checks on saved pictures.
import sys,glob,os,cv2,numpy as np,socket,subprocess,tempfile
h=os.path.expanduser('~'); M=h+'/models/'
rec=cv2.FaceRecognizerSF.create(M+'face_recognition_sface_2021dec.onnx','')
def faces(im,thr=0.7):
    H,W=im.shape[:2]; w=1920; S=w/W; sz=(w,int(H*S))
    d=cv2.FaceDetectorYN.create(M+'face_detection_yunet_2023mar.onnx','',sz,thr); _,r=d.detect(cv2.resize(im,sz) if S!=1 else im)
    out=[]
    for f in ([] if r is None else r):
        f=f.copy(); f[:14]/=S; e=rec.feature(rec.alignCrop(im,f)).flatten(); out.append((f,e/np.linalg.norm(e)))
    return out
def score(e,G): return float(np.sort(G@e)[-5:].mean())
if sys.argv[1:2]==['--sim']:
    n=sys.argv[2]; E=np.load(f'{h}/faces/{n}.npy'); fs=sorted(glob.glob(f'{h}/faces/{n}/*.jpg')); k=len(fs)//2
    a,b=E[:k-6],E[k:]; s=np.array([score(e,a) for e in b]); print('learn 1st half, test 2nd: min %.2f median %.2f, over 0.40: %d/%d'%(s.min(),np.median(s),(s>.4).sum(),len(s)))
    for px in (84,60,42,28,20):
        ok=f=0; t=b.shape[0]//4
        for i in range(k,len(fs),4):
            im=cv2.imread(fs[i]); r=px/118.; sm=cv2.resize(im,None,fx=r,fy=r,interpolation=cv2.INTER_AREA)
            c=np.zeros_like(im); c[:sm.shape[0],:sm.shape[1]]=sm; o=faces(c)
            if o: f+=1; ok+=score(max(o,key=lambda x:x[0][2])[1],a)>.4
        print(f'face {px}px (~{563*.15/px:.1f} m): found {f}, named {ok}, of {len(range(k,len(fs),4))}')
    sys.exit()
def say(t): socket.socket(socket.AF_INET,socket.SOCK_DGRAM).sendto(t.encode(),('127.0.0.1',7700))
say('say Looking...'); t=tempfile.mktemp('.jpg')
subprocess.run(['v4l2-ctl','-d','/dev/video0','--set-fmt-video=width=3840,height=1080,pixelformat=MJPG','--set-parm=30','--stream-mmap','--stream-skip=20','--stream-count=1','--stream-to='+t],capture_output=True)
im=cv2.imread(t); os.unlink(t); im=im[:,:im.shape[1]//2]
K={os.path.basename(p)[:-4]:np.load(p) for p in glob.glob(h+'/faces/*.npy')}; who=[]
for f,e in faces(im):
    n,s=max(((n,score(e,G)) for n,G in K.items()),key=lambda x:x[1]); who.append(n if s>.45 else 'someone'); print(who[-1],'%.2f'%s,'face',int(f[2]),'px')
print('nobody') if not who else None
k=[w.title() for w in who if w!='someone']; say('say Hi '+' and '.join(k)+'!' if k else 'say Hello!' if who else 'smile')
subprocess.Popen('sleep 5; echo -n smile > /dev/udp/127.0.0.1/7700',shell=True,executable='/bin/bash')
