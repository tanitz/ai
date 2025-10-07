import flet as ft
# from services.camera_controller import CameraController
# from services.image_generator import random_image_b64  # เพิ่ม

# 1x1 black PNG base64 (ใช้เป็น placeholder ขยายแล้วจะยังเป็นพื้นดำ)
BLACK_PLACEHOLDER_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO7+oN0AAAAASUVORK5CYII="

def main(page: ft.Page):
    page.title = "Flet + Camera"
    page.window_width = 900
    page.window_height = 700
    page.vertical_alignment = ft.MainAxisAlignment.START

    # utilities สำหรับหลายเวอร์ชัน flet
    def pick_color(name, default_hex):
        if hasattr(ft, "colors") and hasattr(ft.colors, name):
            return getattr(ft.colors, name)
        if hasattr(ft, "Colors") and hasattr(ft.Colors, name):
            return getattr(ft.Colors, name)
        return default_hex

    def pick_icon(name):
        if hasattr(ft, "icons") and hasattr(ft.icons, name):
            return getattr(ft.icons, name)
        if hasattr(ft, "Icons") and hasattr(ft.Icons, name):
            return getattr(ft.Icons, name)
        return name.lower()

    COLOR_GREY = pick_color("GREY", "#808080")
    COLOR_BG = pick_color("BLACK12", "#000000")  # ถ้าไม่มี BLACK12 ใช้ดำสนิท

    # กำหนด placeholder ให้ Image เพื่อไม่ให้เกิด error
    img = ft.Image(
        src_base64=BLACK_PLACEHOLDER_B64,
        width=640,
        height=480,
        fit=ft.ImageFit.CONTAIN,
        border_radius=8
    )
    status_txt = ft.Text("กล้อง: หยุด", color=COLOR_GREY)
    name_field = ft.TextField(label="ชื่อ", width=300)

    mode_dropdown = ft.Dropdown(
        label="โหมดสุ่มภาพ",
        options=[
            ft.dropdown.Option("noise"),
            ft.dropdown.Option("gradient"),
        ],
        value="noise",
        width=200
    )

    def on_frame(b64):
        img.src_base64 = b64
        page.update()

    def on_status(text):
        status_txt.value = text
        page.update()

    # camera = CameraController(on_frame=on_frame, on_status=on_status)

    # def start_camera(e):
    #     camera.start()

    # def stop_camera(e):
    #     camera.stop()

    # def snap_picture(e):
    #     b64 = camera.snap()
    #     if b64:
    #         img.src_base64 = b64
    #         page.update()

    def generate_random(e):
        # b64 = random_image_b64(mode=mode_dropdown.value)
        bb = 0
        # if b64:
        #     img.src_base64 = b64
        #     status_txt.value = f"สุ่มภาพ ({mode_dropdown.value})"
        #     page.update()

    # btn_start = ft.ElevatedButton("เริ่มกล้อง", icon=pick_icon("VIDEO_CAMERA_FRONT"), on_click=start_camera)
    # btn_stop = ft.OutlinedButton("หยุดกล้อง", icon=pick_icon("STOP"), on_click=stop_camera)
    # btn_snap = ft.FilledTonalButton("จับภาพ", icon=pick_icon("CAMERA"), on_click=snap_picture)
    btn_rand = ft.FilledButton("สุ่มภาพ", icon=pick_icon("AUTO_AWESOME"), on_click=generate_random)

    page.add(
        ft.Column(
            [
                ft.Text("เดโมกล้อง + สุ่มภาพ", size=22, weight=ft.FontWeight.BOLD),
                name_field,
                ft.Row([ btn_rand, mode_dropdown], spacing=10, wrap=True),
                status_txt,
                ft.Container(img, bgcolor=COLOR_BG, padding=10, border_radius=8),
                ft.Text("หมายเหตุ: ปุ่ม 'สุ่มภาพ' ไม่ใช้กล้อง"),
            ],
            spacing=15,
            scroll=ft.ScrollMode.AUTO,
        )
    )

    # def on_close(e):
    #     camera.dispose()
    # page.on_window_event = lambda e: on_close(e) if e.data == "close" else None

ft.app(target=main)