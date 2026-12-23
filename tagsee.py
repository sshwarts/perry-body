# tagsee.py [n] [size_m] : n looks at the dock marker; distance from its size and from my two eyes, plus offset and angle.
import sys,cv2,numpy as np,subprocess,socket
n=int(sys.argv[1]) if len(sys.argv)>1 else 5; s=float(sys.argv[2]) if len(sys.argv)>2 else .15; F=563.
f=lambda t:socket.socket(socket.AF_INET,socket.SOCK_DGRAM).sendto(t.encode(),('127.0.0.1',7700))
p=cv2.aruco.DetectorParameters(); p.cornerRefinementMethod=cv2.aruco.CORNER_REFINE_SUBPIX
D=cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11),p)
f('say Looking...'); subprocess.run(['v4l2-ctl','-d','/dev/video0','--set-fmt-video=width=3840,height=1080,pixelformat=MJPG','--set-parm=10','--stream-mmap','--stream-skip=12',f'--stream-count={n}','--stream-to=/tmp/tag.mjpg'],capture_output=True); f('say Got it!')
b=open('/tmp/tag.mjpg','rb').read(); parts=[b'\xff\xd8\xff'+q for q in b.split(b'\xff\xd8\xff')[1:]]; K=np.array([[F,0,960],[0,F,540],[0,0,1]]); h=s/2; O=np.array([[-h,h,0],[h,h,0],[h,-h,0],[-h,-h,0]]); A=[]
for k,q in enumerate(parts):
    im=cv2.imdecode(np.frombuffer(q,np.uint8),0)
    if im is None: continue
    if k==0: cv2.imwrite('/tmp/tag0.jpg',im)
    e=[]
    for half in (im[:,:1920],im[:,1920:]):
        c,i,_=D.detectMarkers(half); e.append({int(a):x[0] for a,x in zip(i.ravel(),c)} if i is not None else {})
    if 0 not in e[0]: print('look',k,'left eye: no marker; right eye:','yes' if 0 in e[1] else 'no'); continue
    c=e[0][0]; px=np.mean([np.linalg.norm(c[j]-c[(j+1)%4]) for j in range(4)]); ok,r,t=cv2.solvePnP(O,c,K,None,flags=cv2.SOLVEPNP_IPPE_SQUARE); R=cv2.Rodrigues(r)[0]; yaw=np.degrees(np.arctan2(R[0,2],-R[2,2])) if R[2,2]<0 else np.degrees(np.arctan2(R[0,2],R[2,2]))
    st=float('nan')
    if 0 in e[1]: sh=np.mean(c[:,0]-e[1][0][:,0]); st=33.8/(sh-20)
    A.append((px,t[2,0],st,t[0,0],t[1,0],yaw,c[:,0].mean(),c[:,1].mean()))
if A:
    A=np.array(A); m=np.nanmean(A,0); d=np.nanstd(A,0); print(f'{len(A)}/{len(parts)} looks | {m[0]:.1f}px at ({m[6]:.0f},{m[7]:.0f}) | by size {100*m[1]:.1f}cm (+-{100*d[1]:.2f}) | by two eyes {100*m[2]:.1f}cm (+-{100*d[2]:.2f}) | right {100*m[3]:.1f} down {100*m[4]:.1f}cm | turned {m[5]:.1f}deg')
f('smile')
