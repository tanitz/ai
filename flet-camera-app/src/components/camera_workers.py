import sys
import os
import struct
import time
import threading
import cv2
import numpy as np
from typing import Callable, Optional
from ctypes import *

# Robust loader for Hikrobot SDK (MvImport)
HIK_AVAILABLE = False

def _locate_and_add_mvimport_paths():
    """Search for possible MvImport locations and add them to sys.path.
    Returns list of inserted paths.
    """
    inserted = []
    base_dir = os.path.dirname(os.path.abspath(__file__))
    bits = struct.calcsize('P') * 8
    arch = '64' if bits == 64 else '32'
    
    candidates = [
        os.path.join(base_dir, '..', 'MvImport'),
        os.path.join(base_dir, '..', '..', 'MvImport'),
        os.path.join(base_dir, '..', '..', '..', 'MvImport'),
        f"/opt/MVS/Samples/{arch}/Python/MvImport",
    ]

    # Allow user override
    user = os.environ.get('HIK_SDK_PATH')
    if user:
        candidates.insert(0, user)

    for p in candidates:
        ap = os.path.abspath(p)
        if os.path.isdir(ap) and ap not in sys.path:
            sys.path.insert(0, ap)
            inserted.append(ap)
    # Optionally update LD_LIBRARY_PATH for native libs
    lib_dir = f"/opt/MVS/lib/{arch}"
    if os.path.isdir(lib_dir):
        prev = os.environ.get('LD_LIBRARY_PATH', '')
        if lib_dir not in prev.split(':'):
            os.environ['LD_LIBRARY_PATH'] = lib_dir + (':' + prev if prev else '')
            try:
                os.putenv('LD_LIBRARY_PATH', os.environ['LD_LIBRARY_PATH'])
            except Exception:
                pass
    return inserted


_MVINSERTED = _locate_and_add_mvimport_paths()

try:
    # Import SDK modules by plain names (CameraParams_header expects sibling modules)
    from CameraParams_header import MV_CC_DEVICE_INFO_LIST, MV_CC_DEVICE_INFO, MV_FRAME_OUT, MVCC_INTVALUE  # type: ignore
    from MvCameraControl_class import MvCamera, MV_GIGE_DEVICE, MV_USB_DEVICE, MV_GENTL_GIGE_DEVICE, MV_ACCESS_Exclusive  # type: ignore
    HIK_AVAILABLE = True
    print(f"[camera_workers] Hikrobot SDK loaded. paths={_MVINSERTED}")
except Exception as e:
    HIK_AVAILABLE = False
    print("[camera_workers] Hikrobot SDK not available (this is OK). Error:", e)
    if _MVINSERTED:
        print("[camera_workers] Searched:")
        for p in _MVINSERTED:
            print("  -", p)


class _BaseWorker:
    def connect_frame_ready(self, cb: Callable[[np.ndarray], None]):
        self._frame_cb = cb
    def connect_error_occurred(self, cb: Callable[[str], None]):
        self._err_cb = cb
    def wait(self, timeout: Optional[int] = None):
        if hasattr(self, '_thread') and self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=timeout / 1000.0 if timeout else None)
    def deleteLater(self):
        return


if HIK_AVAILABLE:
    class HikrobotCameraWorker(_BaseWorker):
        """Threaded Hikrobot camera worker using MvCamera SDK."""
        def __init__(self, device_index: int = 0, timeout_ms: int = 2000):
            self.device_index = int(device_index)
            self.timeout_ms = int(timeout_ms)
            self._frame_cb: Optional[Callable[[np.ndarray], None]] = None
            self._err_cb: Optional[Callable[[str], None]] = None
            self._running = False
            self._thread: Optional[threading.Thread] = None
            self.cam = None

        def start(self):
            if self._running:
                return
            self._running = True
            self._thread = threading.Thread(target=self._run, name='HikrobotWorker', daemon=True)
            self._thread.start()

        def stop(self):
            self._running = False

        def _emit_error(self, msg: str):
            if getattr(self, '_err_cb', None):
                try:
                    self._err_cb(msg)
                except Exception:
                    pass
            else:
                print('[HikrobotWorker][error]', msg)

        def _emit_frame(self, frame: np.ndarray):
            if getattr(self, '_frame_cb', None):
                try:
                    self._frame_cb(frame)
                except Exception as e:
                    print('[HikrobotWorker] frame cb error:', e)

        def _run(self):
            try:
                device_list = MV_CC_DEVICE_INFO_LIST()
                tlayer = (MV_GIGE_DEVICE | MV_USB_DEVICE)
                ret = MvCamera.MV_CC_EnumDevices(tlayer, device_list)
                if ret != 0:
                    raise RuntimeError(f'EnumDevices failed ret={ret}')
                if device_list.nDeviceNum == 0:
                    raise RuntimeError('No Hikrobot devices found')
                idx = max(0, min(self.device_index, device_list.nDeviceNum - 1))
                devinfo = cast(device_list.pDeviceInfo[idx], POINTER(MV_CC_DEVICE_INFO)).contents

                self.cam = MvCamera()
                ret = self.cam.MV_CC_CreateHandle(devinfo)
                if ret != 0:
                    raise RuntimeError(f'CreateHandle failed ret={ret}')
                ret = self.cam.MV_CC_OpenDevice(MV_ACCESS_Exclusive, 0)
                if ret != 0:
                    raise RuntimeError(f'OpenDevice failed ret={ret}')

                # packet size etc.
                try:
                    if devinfo.nTLayerType in (MV_GIGE_DEVICE, MV_GENTL_GIGE_DEVICE):
                        pkt = self.cam.MV_CC_GetOptimalPacketSize()
                        if int(pkt) > 0:
                            self.cam.MV_CC_SetIntValue('GevSCPSPacketSize', int(pkt))
                except Exception:
                    pass

                try:
                    self.cam.MV_CC_SetEnumValue('TriggerMode', 0)
                except Exception:
                    pass

                ret = self.cam.MV_CC_StartGrabbing()
                if ret != 0:
                    raise RuntimeError(f'StartGrabbing failed ret={ret}')

                frame_out = MV_FRAME_OUT()
                while self._running:
                    ret = self.cam.MV_CC_GetImageBuffer(frame_out, self.timeout_ms)
                    if ret == 0:
                        try:
                            h = int(frame_out.stFrameInfo.nHeight)
                            w = int(frame_out.stFrameInfo.nWidth)
                            length = int(frame_out.stFrameInfo.nFrameLen)
                            buf = (c_ubyte * length)()
                            memmove(byref(buf), frame_out.pBufAddr, length)
                            arr = np.frombuffer(buf, dtype=np.uint8)
                            expected = w * h * 3
                            if arr.size >= expected:
                                img = arr[:expected].reshape((h, w, 3))
                                bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
                            else:
                                bgr = arr.reshape((h, w))
                            self._emit_frame(bgr)
                        except Exception as ex:
                            print('[HikrobotWorker] frame process error:', ex)
                        finally:
                            try:
                                self.cam.MV_CC_FreeImageBuffer(frame_out)
                            except Exception:
                                pass
                    else:
                        time.sleep(0.005)
            except Exception as e:
                self._emit_error(f'Hikrobot capture error: {e}')
            finally:
                try:
                    if self.cam:
                        try:
                            self.cam.MV_CC_StopGrabbing()
                        except Exception:
                            pass
                        try:
                            self.cam.MV_CC_CloseDevice()
                        except Exception:
                            pass
                        try:
                            self.cam.MV_CC_DestroyHandle()
                        except Exception:
                            pass
                except Exception as e2:
                    print('[HikrobotWorker] cleanup error:', e2)
                self._running = False
else:
    class HikrobotCameraWorker(_BaseWorker):
        """Stub worker when SDK missing."""
        def __init__(self, *_, **__):
            self._frame_cb: Optional[Callable[[np.ndarray], None]] = None
            self._err_cb: Optional[Callable[[str], None]] = None
            self._running = False
            self._thread = None
        def start(self):
            # notify error via callback if set
            if getattr(self, '_err_cb', None):
                try:
                    self._err_cb('Hikrobot SDK not available. Please install SDK or set HIK_SDK_PATH.')
                except Exception:
                    pass
            else:
                print('[HikrobotWorker] SDK not available')
        def stop(self):
            self._running = False