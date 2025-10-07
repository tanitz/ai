import cv2
import numpy as np
from pathlib import Path
import argparse

def _crop_with_circle_rgba(img, cx, cy, r):
    mask = np.zeros(img.shape[:2], dtype=np.uint8)
    cv2.circle(mask, (cx, cy), r, 255, -1)

    # ใช้ mask ตัดภาพให้เหลือเฉพาะภายในวงกลม
    masked = cv2.bitwise_and(img, img, mask=mask)

    x0, y0 = max(cx - r, 0), max(cy - r, 0)
    x1, y1 = min(cx + r, img.shape[1] - 1), min(cy + r, img.shape[0] - 1)

    masked = masked[y0:y1 + 1, x0:x1 + 1]
    alpha = mask[y0:y1 + 1, x0:x1 + 1]

    rgba = cv2.cvtColor(masked, cv2.COLOR_BGR2BGRA)
    rgba[:, :, 3] = alpha
    return rgba

def circular_crop(
    src_path: Path,
    dst_path: Path = Path("template.png"),
    blur_kernel: int = 5,
    min_area: int = 500
) -> Path:
    img = cv2.imread(str(src_path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"ไม่พบไฟล์: {src_path}")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (blur_kernel, blur_kernel), 0)

    _, th = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    th = cv2.morphologyEx(th, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8), iterations=2)

    cnts, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        raise RuntimeError("ไม่พบวัตถุสำหรับครอป")

    main = max(cnts, key=cv2.contourArea)
    if cv2.contourArea(main) < min_area:
        raise RuntimeError("พื้นที่วัตถุเล็กเกินไป")

    (cx, cy), r = cv2.minEnclosingCircle(main)
    cx, cy, r = int(cx), int(cy), int(r)

    cropped = _crop_with_circle_rgba(img, cx, cy, r)
    if not cv2.imwrite(str(dst_path), cropped):
        raise RuntimeError(f"บันทึกไฟล์ไม่สำเร็จ: {dst_path}")
    return dst_path

def interactive_circular_crop(
    src_path: Path,
    dst_path: Path = Path("template.png"),
    mode: str = "drag"
) -> Path:
    img = cv2.imread(str(src_path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"ไม่พบไฟล์: {src_path}")

    clone = img.copy()
    drawing = {"center": None, "current": None, "final_r": None}
    help_text = f"Mode:{mode} | Drag/click. Enter=save r=reset b=box h=help Esc=quit"

    def on_mouse(event, x, y, flags, param):
        if mode == "drag":
            if event == cv2.EVENT_LBUTTONDOWN:
                drawing["center"] = (x, y)
                drawing["current"] = (x, y)
                drawing["final_r"] = None
            elif event == cv2.EVENT_MOUSEMOVE and drawing["center"] is not None and drawing["final_r"] is None:
                drawing["current"] = (x, y)
            elif event == cv2.EVENT_LBUTTONUP and drawing["center"] is not None:
                drawing["current"] = (x, y)
                drawing["final_r"] = int(np.hypot(x - drawing["center"][0], y - drawing["center"][1]))
        else:  # two_click
            if event == cv2.EVENT_LBUTTONDOWN:
                if drawing["center"] is None:
                    drawing["center"] = (x, y)
                else:
                    drawing["current"] = (x, y)
                    drawing["final_r"] = int(np.hypot(x - drawing["center"][0], y - drawing["center"][1]))

    win = "circular_crop"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    cv2.setMouseCallback(win, on_mouse)

    while True:
        disp = clone.copy()
        r = None
        if drawing["center"]:
            cv2.circle(disp, drawing["center"], 3, (0, 0, 255), -1)
        if drawing["center"] and drawing["current"]:
            r = int(np.hypot(drawing["current"][0] - drawing["center"][0],
                             drawing["current"][1] - drawing["center"][1]))
            if r > 0:
                cv2.circle(disp, drawing["center"], r, (0, 255, 0), 2)

        cv2.putText(disp, help_text, (10, 25), cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, (0, 255, 255), 2, cv2.LINE_AA)
        cv2.imshow(win, disp)
        key = cv2.waitKey(20) & 0xFF

        if key in (13, 32):  # Enter/Space
            if drawing["center"] and r and r > 2:
                cx, cy = drawing["center"]
                cropped = _crop_with_circle_rgba(img, cx, cy, r)
                cv2.imwrite(str(dst_path), cropped)
                cv2.destroyWindow(win)
                return dst_path
        elif key == ord('r'):
            drawing = {"center": None, "current": None, "final_r": None}
        elif key == ord('h'):
            print("ใช้: --mode drag (คลิกค้างลาก) หรือ two_click (คลิก center แล้วคลิกขอบ). b = สี่เหลี่ยม -> วงกลม")
        elif key == ord('b'):
            roi = cv2.selectROI("selectROI", img, fromCenter=False, showCrosshair=True)
            if roi != (0, 0, 0, 0):
                x, y, w, h = roi
                cx = x + w // 2
                cy = y + h // 2
                r = int(min(w, h) / 2)
                cropped = _crop_with_circle_rgba(img, cx, cy, r)
                cv2.imwrite(str(dst_path), cropped)
                cv2.destroyWindow("selectROI")
                cv2.destroyWindow(win)
                return dst_path
            cv2.destroyWindow("selectROI")
        elif key == 27:
            cv2.destroyWindow(win)
            raise RuntimeError("ยกเลิกโดยผู้ใช้")

    cv2.destroyWindow(win)

if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[2]
    default_src = project_root / "image_comppressor_picture" / "Image_50.png"
    default_out = project_root / "template.png"

    parser = argparse.ArgumentParser()
    parser.add_argument("--src", type=Path, default=default_src)
    parser.add_argument("--out", type=Path, default=default_out)
    parser.add_argument("--mouse", action="store_true", help="โหมดครอปด้วยเมาส์")
    parser.add_argument("--mode", choices=["drag", "two_click"], default="drag")
    args = parser.parse_args()

    if args.mouse:
        result = interactive_circular_crop(args.src, args.out, args.mode)
    else:
        result = circular_crop(args.src, args.out)

    print(f"บันทึกไฟล์: {result}")