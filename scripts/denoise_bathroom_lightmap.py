"""Offline OIDN RT HDR filtering using Blender's bundled 2.2 library.
No Python package or runtime browser dependency is installed.
"""
import ctypes as C,json,time,shutil
from pathlib import Path
import cv2,numpy as np
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/v23-connected-partition/photoreal'
LIB=Path('/Applications/Blender.app/Contents/Resources/lib')
C.CDLL(str(LIB/'libOpenImageDenoise_core.dylib'),mode=C.RTLD_GLOBAL)
api=C.CDLL(str(LIB/'libOpenImageDenoise.dylib'))
ptr=C.c_void_p;size=C.c_size_t

def bind(name,args,result=None):
    f=getattr(api,name);f.argtypes=args;f.restype=result;return f
new_device=bind('oidnNewDevice',[C.c_int],ptr)
commit_device=bind('oidnCommitDevice',[ptr])
new_buffer=bind('oidnNewBuffer',[ptr,size],ptr)
write=bind('oidnWriteBuffer',[ptr,size,size,ptr])
read=bind('oidnReadBuffer',[ptr,size,size,ptr])
new_filter=bind('oidnNewFilter',[ptr,C.c_char_p],ptr)
set_image=bind('oidnSetFilterImage',[ptr,C.c_char_p,ptr,C.c_int,size,size,size,size,size])
set_bool=bind('oidnSetFilterBool',[ptr,C.c_char_p,C.c_bool])
commit_filter=bind('oidnCommitFilter',[ptr])
execute=bind('oidnExecuteFilter',[ptr])
get_error=bind('oidnGetDeviceError',[ptr,C.POINTER(C.c_char_p)],C.c_int)
release_filter=bind('oidnReleaseFilter',[ptr]);release_buffer=bind('oidnReleaseBuffer',[ptr]);release_device=bind('oidnReleaseDevice',[ptr])

def check(device):
    message=C.c_char_p();error=get_error(device,C.byref(message))
    if error:raise RuntimeError(message.value.decode())

started=time.monotonic()
path=OUT/'bathroom-diffuse-light.hdr'
raw=OUT/'bathroom-diffuse-light-raw.hdr'
# Rerunning this command is idempotent; bake script regenerates the raw asset.
if not raw.exists():shutil.copy2(path,raw)
image=np.ascontiguousarray(cv2.imread(str(raw),cv2.IMREAD_UNCHANGED)[:,:,::-1],dtype=np.float32)
output=np.empty_like(image)
device=new_device(5);check(device);commit_device(device);check(device)
source=new_buffer(device,image.nbytes);target=new_buffer(device,image.nbytes);check(device)
write(source,0,image.nbytes,image.ctypes.data);check(device)
filt=new_filter(device,b'RT');check(device)
set_bool(filt,b'hdr',True)
for name,buffer in [(b'color',source),(b'output',target)]:
    set_image(filt,name,buffer,3,image.shape[1],image.shape[0],0,0,0)
commit_filter(filt);check(device);execute(filt);check(device)
read(target,0,output.nbytes,output.ctypes.data);check(device)
if not np.isfinite(output).all():raise RuntimeError('Non-finite denoised lightmap')
# Empty atlas space must remain empty: do not invent illumination outside UV islands.
output[np.max(image,axis=2)==0]=0
cv2.imwrite(str(path),np.ascontiguousarray(np.maximum(output,0)[:,:,::-1]))
release_filter(filt);release_buffer(source);release_buffer(target);release_device(device)
manifest_path=OUT/'baked-lighting.json';manifest=json.loads(manifest_path.read_text())
manifest['denoiser']={'name':'OIDN RT HDR','version':'2.2.2 Blender bundled','device':'Metal','raw_lightmap':raw.name,'elapsed_seconds':round(time.monotonic()-started,2)}
manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(manifest['denoiser']))
