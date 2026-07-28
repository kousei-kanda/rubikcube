# cube_camera.py
# ------------------------------------------------------------
# cube_capture.ipynb の画像処理ロジック（四角形検出→透視変換→
# 3x3分割→HSVによる色判定）を、USBカメラのライブプレビューから
# ルービックキューブの6面を連続して読み取るための機能にまとめたもの。
#
# app.py からは capture_all_faces() だけを呼び出せばよい。
# ------------------------------------------------------------
import cv2
import numpy as np

# kociemba / InputPanels.FACE_CENTERS と同じ順序 (U, R, F, D, L, B)
FACE_ORDER = ['U', 'R', 'F', 'D', 'L', 'B']

# 画面表示用の面の説明
FACE_JP_NAME = {
    'U': '上面 (センターは白想定)',
    'R': '右面',
    'F': '正面',
    'D': '下面',
    'L': '左面',
    'B': '背面',
}

# 撮影・確認用ウィンドウ名
WIN_MAIN = "Rubik's Cube - CAMERA capture"
WIN_CONFIRM = "Confirm face  [Y]=OK  [R]=retake"

CAMERA_INDEX_CANDIDATES = [0, 1, 2, 3]
BACKENDS_TRY = [cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY]


class CubeCameraError(RuntimeError):
    pass


# ====== カメラを開く（usb_cam_auto_loader.py と同様のフォールバック探索） ======
def open_camera():
    for backend in BACKENDS_TRY:
        for idx in CAMERA_INDEX_CANDIDATES:
            cap = cv2.VideoCapture(idx, backend)
            if not cap.isOpened():
                cap.release()
                continue
            ok, _ = cap.read()
            if ok:
                return cap
            cap.release()
    raise CubeCameraError(
        "利用可能なカメラが見つかりませんでした。接続・権限・他アプリの使用状況を確認してください。"
    )


# ====== キューブ面（正方形）の検出：cube_capture.ipynb と同じロジック ======
def detect_cube_quad(frame):
    h0, w0 = frame.shape[:2]
    scale = 900 / max(h0, w0)
    base = frame
    if scale < 1.0:
        base = cv2.resize(frame, (int(w0 * scale), int(h0 * scale)))

    gray = cv2.cvtColor(base, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(gray, 60, 160)

    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted(contours, key=cv2.contourArea, reverse=True)

    for cnt in contours[:10]:
        eps = 0.02 * cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, eps, True)
        if len(approx) == 4 and cv2.isContourConvex(approx):
            # base 座標系 -> frame(元画像) 座標系へスケールを戻す
            if scale < 1.0:
                approx = (approx.astype(np.float32) / scale).astype(np.int32)
            return approx
    return None


def order_points(pts):
    pts = pts.reshape(4, 2).astype(np.float32)
    s = pts.sum(axis=1)
    diff = np.diff(pts, axis=1).reshape(-1)
    rect = np.zeros((4, 2), dtype=np.float32)
    rect[0] = pts[np.argmin(s)]     # top-left
    rect[2] = pts[np.argmax(s)]     # bottom-right
    rect[1] = pts[np.argmin(diff)]  # top-right
    rect[3] = pts[np.argmax(diff)]  # bottom-left
    return rect


def warp_face(frame, quad, size=360):
    rect = order_points(quad)
    dst = np.array([[0, 0], [size, 0], [size, size], [0, size]], dtype=np.float32)
    M = cv2.getPerspectiveTransform(rect, dst)
    return cv2.warpPerspective(frame, M, (size, size))


def rotate_image(img, angle_deg):
    angle_deg = angle_deg % 360
    if angle_deg == 90:
        return cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
    if angle_deg == 180:
        return cv2.rotate(img, cv2.ROTATE_180)
    if angle_deg == 270:
        return cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
    return img


# ====== 1マスの色判定：cube_capture.ipynb の classify_color_bgr を移植 ======
# 戻り値は 1文字の色コード ('w','r','b','o','g','y') または不明時 '?'
def classify_cell_bgr(bgr):
    h, w = bgr.shape[:2]
    m = int(min(h, w) * 0.25)
    cy1, cy2 = h // 2 - m, h // 2 + m
    cx1, cx2 = w // 2 - m, w // 2 + m
    patch = bgr[cy1:cy2, cx1:cx2]

    hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)
    h_mean = float(np.mean(hsv[:, :, 0]))   # 0-179
    s_mean = float(np.mean(hsv[:, :, 1]))   # 0-255

    if s_mean <= 20:
        return 'w', h_mean
    if h_mean >= 140:
        return 'r', h_mean
    elif h_mean < 18:
        return 'o', h_mean
    elif h_mean < 50:
        return 'y', h_mean
    elif h_mean < 90:
        return 'g', h_mean
    elif h_mean < 140:
        return 'b', h_mean
    return '?', h_mean


COLOR_LETTER_TO_BGR = {
    'w': (235, 235, 235),
    'r': (60, 60, 200),
    'b': (200, 100, 40),
    'o': (30, 120, 235),
    'g': (90, 170, 60),
    'y': (40, 210, 220),
    '?': (0, 0, 0),
}


# ====== 正規化した面画像を 3x3 に分割して各マスを判定する ======
def classify_face(warped, size=360):
    cell = size // 3
    colors = []
    boxes = []
    for i in range(3):
        for j in range(3):
            y1, y2 = i * cell, (i + 1) * cell
            x1, x2 = j * cell, (j + 1) * cell
            roi = warped[y1:y2, x1:x2]
            c, _h = classify_cell_bgr(roi)
            colors.append(c)
            boxes.append((x1, y1, x2, y2))
    return colors, boxes


def draw_face_overlay(warped, colors, boxes):
    vis = warped.copy()
    for (x1, y1, x2, y2), c in zip(boxes, colors):
        cv2.rectangle(vis, (x1, y1), (x2, y2), (0, 255, 0), 2)
        cv2.putText(vis, c.upper(), (x1 + 10, y1 + 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(vis, c.upper(), (x1 + 10, y1 + 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 1, cv2.LINE_AA)
    return vis


def _draw_instructions(disp, face, rotation, quad_found):
    lines = [
        f"Show face: {face}  ({FACE_JP_NAME.get(face, '')})",
        "Fit the face inside the green square" if quad_found else "Square not detected - adjust distance/angle",
        "[S] capture   [O] rotate 90 deg   [Q] cancel all",
        f"rotation: {rotation} deg",
    ]
    y = 28
    for line in lines:
        cv2.putText(disp, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(disp, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
        y += 26


# ====== メイン：6面をカメラで順番に撮影して読み取る ======
# 戻り値: {face_letter: [9個の色コード ('w'/'r'/'b'/'o'/'g'/'y'), row-major]} または
#         ユーザーが中断した場合 None
def capture_all_faces(camera_index_candidates=None):
    global CAMERA_INDEX_CANDIDATES
    if camera_index_candidates is not None:
        CAMERA_INDEX_CANDIDATES = camera_index_candidates

    cap = open_camera()
    results = {}
    try:
        face_idx = 0
        rotation = 0
        while face_idx < len(FACE_ORDER):
            face = FACE_ORDER[face_idx]
            ok, frame = cap.read()
            if not ok or frame is None:
                cv2.waitKey(1)
                continue

            quad = detect_cube_quad(frame)
            disp = frame.copy()
            if quad is not None:
                cv2.drawContours(disp, [quad], -1, (0, 255, 0), 3)
            _draw_instructions(disp, face, rotation, quad is not None)
            cv2.imshow(WIN_MAIN, disp)
            key = cv2.waitKey(1) & 0xFF

            if key in (ord('q'), ord('Q')):
                return None
            elif key in (ord('o'), ord('O')):
                rotation = (rotation + 90) % 360
            elif key in (ord('s'), ord('S')):
                if quad is None:
                    continue  # 四角形が見つかるまで撮影不可
                warped = warp_face(frame, quad)
                if rotation:
                    warped = rotate_image(warped, rotation)
                colors, boxes = classify_face(warped)
                confirm_img = draw_face_overlay(warped, colors, boxes)

                cv2.imshow(WIN_CONFIRM, confirm_img)
                accepted = None
                while accepted is None:
                    k2 = cv2.waitKey(0) & 0xFF
                    if k2 in (ord('y'), ord('Y')):
                        accepted = True
                    elif k2 in (ord('r'), ord('R')):
                        accepted = False
                    elif k2 in (ord('q'), ord('Q')):
                        cv2.destroyWindow(WIN_CONFIRM)
                        return None
                cv2.destroyWindow(WIN_CONFIRM)

                if accepted:
                    results[face] = colors
                    face_idx += 1
                    rotation = 0
                # accepted == False の場合はそのまま同じ面を撮り直す
    finally:
        cap.release()
        cv2.destroyAllWindows()

    return results
