import cv2
import sys, os
from pathlib import Path
# เพิ่ม project root เพื่อให้ import หา opencv_matching
ROOT_DIR = Path(__file__).resolve().parents[2]  # .../flet-camera-app
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import opencv_matching.matching as mt
import math
import numpy as np

# Example paths (update to your images)
# template1 = '/home/iiot-b20/Documents/Robotvision/flet-camera-app/image_comppressor_picture/temp2.png'
template1 = '/home/iiot-b20/Documents/Robotvision/flet-camera-app/image_comppressor_picture/new_template10.png'
# template2 = '/home/iiot-b20/Documents/Robotvision/flet-camera-app/image_comppressor_picture/temp3.png'
template2 = '/home/iiot-b20/Documents/Robotvision/flet-camera-app/image_comppressor_picture/new_template11.png'
source = '/home/iiot-b20/Documents/Robotvision/flet-camera-app/image_comppressor_picture/Image_21.png'

class find_compressor:
    def __init__(self, src):
        if isinstance(src, np.ndarray):
            self.src = None
            self.img = src
        else:
            self.src = src
            self.img = cv2.imread(src)
        if self.img is None:
            raise ValueError(f"Cannot read image: {src}")
        template1_img = cv2.imread(template1)
        template2_img = cv2.imread(template2)
        dll_path = mt.find_library_path()
        params1 = mt.MatchingParams(maxCount=1, scoreThreshold=0.6, iouThreshold=0.8, angle=5.0)
        params2 = mt.MatchingParams(maxCount=1, scoreThreshold=0.6, iouThreshold=0.6, angle=5.0)
        self.matcher1 = mt.create_matcher_for_template(template1_img, dll_path, params1)
        self.matcher2 = mt.create_matcher_for_template(template2_img, dll_path, params2)


    def match(self):
        try:
            ret1 = mt.run_match(self.matcher1, self.img)
            if len(ret1) == 3:
                count1, results1, centers1 = ret1
            else:
                count1, results1 = ret1
                centers1 = None
        except Exception as e:
            print(f"matcher1 error: {e}")
            count1, results1, centers1 = 0, [], None

        try:
            ret2 = mt.run_match(self.matcher2, self.img)
            if len(ret2) == 3:
                count2, results2, centers2 = ret2
            else:
                count2, results2 = ret2
                centers2 = None
        except Exception as e:
            print(f"matcher2 error: {e}")
            count2, results2, centers2 = 0, [], None
        
        if centers1 is None:
            try:
                centers1 = []
                for r in results1:
                    pts = mt.result_to_points(r)
                    if pts is not None and len(pts):
                        c = tuple(map(int, pts.mean(axis=0)))
                        centers1.append(c)
            except Exception:
                centers1 = []
        if centers2 is None:
            try:
                centers2 = []
                for r in results2:
                    pts = mt.result_to_points(r)
                    if pts is not None and len(pts):
                        c = tuple(map(int, pts.mean(axis=0)))
                        centers2.append(c)
            except Exception:
                centers2 = []
        # FIX: was str.copy(), now copy the source image correctly
        vis = self.img.copy()
        vis = mt.draw_results(vis, list(results1) + list(results2))
        c1 = self._first_center(centers1)
        c2 = self._first_center(centers2)
        c3 = None
        ang_signed = None  # Initialize to avoid UnboundLocalError
        if c1 and c2:   
            c3 = (int(c1[0]), int(c2[1]))
            cv2.line(vis, c1, c2, (0, 0, 255), thickness=2, lineType=cv2.LINE_AA)
            cv2.circle(vis, c1, 4, (0, 255, 0), -1, lineType=cv2.LINE_AA)
            cv2.circle(vis, c2, 4, (255, 0, 0), -1, lineType=cv2.LINE_AA)
            cv2.circle(vis, c3, 4, (0, 255, 255), -1, lineType=cv2.LINE_AA)
            cv2.line(vis, c1, c3, (0, 255, 255), thickness=1, lineType=cv2.LINE_AA)
            cv2.line(vis, c3, c2, (0, 255, 255), thickness=1, lineType=cv2.LINE_AA)

            ang_signed = self.angle_between(c1, c2, c3)
            if ang_signed is None:
                ang_text = "angle: n/a"
            else:
                ang_abs = abs(ang_signed)
                ang_text = f"angle: {ang_abs:.1f} deg (signed {ang_signed:.1f})"
            txt_pos = (int(c1[0] + 8), int(c1[1] - 10))
            cv2.putText(vis, ang_text, txt_pos, cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        # window_name = "Result"
        # cv2.imshow(window_name, cv2.resize(vis, (min(1200, vis.shape[1]), min(800, vis.shape[0]))))

        return {
            "center": c2,
            "angle": ang_signed if c1 and c2 else None,
            "result_image": vis
        }

    @staticmethod
    def _resolve_path(p: str) -> str:
        import os
        if os.path.exists(p):
            return p
        # Fix double extensions like .png.jpg or .jpg.png
        if p.endswith('.png.jpg'):
            alt = p[:-4]
            if os.path.exists(alt):
                return alt
        if p.endswith('.jpg.png'):
            alt = p[:-4]
            if os.path.exists(alt):
                return alt
        # Try swapping common extensions
        root, ext = os.path.splitext(p)
        for new_ext in ('.jpg', '.jpeg', '.png'):
            if new_ext.lower() == ext.lower():
                continue
            alt = root + new_ext
            if os.path.exists(alt):
                return alt
        return p

    @staticmethod
    def _list_images(dir_path: str):
        exts = {'.jpg', '.jpeg', '.png', '.bmp', '.tif', '.tiff'}
        items = []
        try:
            for name in sorted(os.listdir(dir_path)):
                _, ext = os.path.splitext(name)
                if ext.lower() in exts:
                    items.append(os.path.join(dir_path, name))
        except Exception as e:
            print(f"Failed to list images in {dir_path}: {e}")
        return items

    @staticmethod
    def _first_center(centers):
        if not centers:
            return None
        if isinstance(centers, (tuple, list)) and len(centers) == 2 and all(isinstance(v, (int, float)) for v in centers):
            return (int(centers[0]), int(centers[1]))
        try:
            c = centers[0]
            return (int(c[0]), int(c[1]))
        except Exception:
            return None

    @staticmethod
    def angle_between(p1, p2, p3):
        v = np.array([p2[0] - p1[0], p2[1] - p1[1]], dtype=float)
        u = np.array([p3[0] - p1[0], p3[1] - p1[1]], dtype=float)
        nv = np.linalg.norm(v)
        nu = np.linalg.norm(u)
        if nv == 0 or nu == 0:
            return None
        dot = float(np.dot(v, u))
        det = float(v[0] * u[1] - v[1] * u[0])
        ang = math.degrees(math.atan2(det, dot))
        return ang
    
if __name__ == "__main__":
    fc = find_compressor(source)
    res = fc.match()
    print(res)
    cv2.imshow("Matched Result", res["result_image"])
    cv2.waitKey(0)
    cv2.destroyAllWindows()
    