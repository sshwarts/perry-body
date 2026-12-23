# facelearn.py <name>: find the face in each picture, build and self-test a face print. Runs on perry-body only.
import sys,glob,os,cv2,numpy as np,time
n=sys.argv[1]; h=os.path.expanduser('~'); M=h+'/models/'
fs=sorted(glob.glob(f'{h}/faces/{n}/*.jpg')); im=cv2.imread(fs[0]); H,W=im.shape[:2]
S=960/W; det=cv2.FaceDetectorYN.create(M+'face_detection_yunet_2023mar.onnx','',(960,int(H*S)),0.7)
rec=cv2.FaceRecognizerSF.create(M+'face_recognition_sface_2021dec.onnx','')
E=[];rows=[];t=time.time()
for f in fs:
    im=cv2.imread(f); _,d=det.detect(cv2.resize(im,(960,int(H*S))))
    if d is None: rows.append((os.path.basename(f),0,0,0,0)); continue
    d=max(d,key=lambda r:r[2]*r[3]).copy(); sc=d[14]; d[:14]/=S
    e=rec.feature(rec.alignCrop(im,d)).flatten(); e/=np.linalg.norm(e); E.append(e)
    # yaw hint: nose offset between eyes
    yaw=(d[8]-(d[4]+d[6])/2)/max(1,abs(d[6]-d[4])); rows.append((os.path.basename(f),int(d[2]),round(float(sc),2),round(float(yaw),2),len(E)-1))
print('pictures',len(fs),'with a face',len(E),'ms each',round(1000*(time.time()-t)/len(fs)))
E=np.array(E); G=E@E.T; 
for r in rows:
    s='' if not r[1] else round(float(np.sort(np.delete(G[r[4]],r[4]))[-5:].mean()),2)
    print(r[0][:3],'w',r[1],'score',r[2],'yaw',r[3],'sim-to-first',''if not r[1] else round(float(G[r[4]][0]),2),'top5',s)
np.save(f'{h}/faces/{n}.npy',E); print('saved',E.shape)
