import json
import ctypes
from ctypes import wintypes
import math
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext
from PIL import ImageTk
from brain.llm import load_settings
from logger import configure_logging
from ui.assets import draw_icon, ASSET_DIR
from ui.controller import Controller
from ui.browser_session import BrowserService
from ui.hotkeys import Hotkeys
from ui import startup, updater

BG = '#0b1420'
PANEL = '#132233'
TEXT = '#e9f3f5'
MUTED = '#95aabb'
ACCENT = '#55e4c3'
STATES = {
    'Starting': ('Đang chuẩn bị microphone', '#e6bc72'),
    'Idle': ('Sẵn sàng', ACCENT), 'Listening': ('Đang nghe bạn', '#60d6f0'),
    'Transcribing': ('Đang nhận dạng lời nói', '#e6bc72'), 'Thinking': ('Đang suy nghĩ', '#9eb8ff'),
    'Executing': ('Đang thực hiện', '#9eb8ff'), 'Speaking': ('Đang trả lời', ACCENT),
    'Confirm': ('Cần bạn xác nhận', '#e6bc72'), 'Stopped': ('Đã dừng', '#f19c9c'),
    'Error': ('Cần kiểm tra', '#f19c9c'), 'WakeListening': ('Đang chờ “Jarvis”', ACCENT)
}


class JarvisApp:
    def __init__(self, *, hidden=False, integrations=True):
        ctypes.windll.user32.SetProcessDPIAware()
        configure_logging()
        self.settings = load_settings()
        self.events = queue.Queue()
        self.controller = Controller(self.events.put)
        self.browser_service = BrowserService()
        self.wake = Controller(self.events.put, source='wake')
        self.current_id = None
        self.current_kind = None
        self.state = 'Idle'
        self.closed = False
        self.pending_confirmation = None
        self.phase = 0
        self.tray = None
        self.hotkeys = None
        self.reader = None
        self.integrations = integrations
        self.root = tk.Tk()
        self.root.title('Jarvis · Quản gia cá nhân')
        self.root.configure(bg=BG)
        work_area = wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(work_area), 0)
        height = min(780, max(630, work_area.bottom - work_area.top - 70))
        self.root.geometry(f'500x{height}+{work_area.left+30}+{work_area.top+20}')
        self.root.minsize(500, min(760, height))
        self.root.protocol('WM_DELETE_WINDOW', self.hide)
        self.root.bind('<Escape>', lambda event: self.stop_all())
        self.root.bind('<Control-Return>', lambda event: self.send_text())
        self.icon_image = ImageTk.PhotoImage(draw_icon(80))
        self.small_icon = ImageTk.PhotoImage(draw_icon(64))
        self.root.iconphoto(True, self.icon_image)
        self.mic_enabled = tk.BooleanVar(value=True)
        self.wake_enabled = tk.BooleanVar(value=False)
        self.speak_enabled = tk.BooleanVar(value=True)
        self.startup_enabled = tk.BooleanVar(value=startup.is_enabled())
        self.status = tk.StringVar(value='Sẵn sàng')
        self.detail = tk.StringVar(value='Ctrl+Alt+J để gọi • Ctrl+Alt+R đọc chữ bôi đen • Ctrl+Alt+S xem màn hình • Ctrl+Alt+K dừng')
        self._build_panel()
        self._build_orb()
        if integrations:
            self._start_tray()
            self.hotkeys = Hotkeys(self.events.put)
            self.hotkeys.start()
        if hidden and self.tray:
            self.hide()
        else:
            self.summon()
        self.root.after(60, self._poll)
        self.root.after(70, self._animate)
        self.root.after(1500, self._check_update_badge)

    def _button(self, parent, text, command, *, primary=False):
        return tk.Button(parent, text=text, command=command, bg=ACCENT if primary else '#213448',
                         fg=BG if primary else TEXT, activebackground='#8af0d7' if primary else '#2d465f',
                         activeforeground=BG if primary else TEXT, relief='flat', bd=0, cursor='hand2',
                         font=('Segoe UI', 10, 'bold'), padx=12, pady=9)

    def _check(self, parent, text, variable, command=None):
        return tk.Checkbutton(parent, text=text, variable=variable, command=command,
                              bg=BG, fg=MUTED, selectcolor=PANEL, activebackground=BG,
                              activeforeground=TEXT, font=('Segoe UI', 10), cursor='hand2')

    def _build_panel(self):
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill='x', padx=22, pady=(20,12))
        tk.Label(header, image=self.small_icon, bg=BG).pack(side='left', padx=(0,12))
        heading = tk.Frame(header, bg=BG)
        heading.pack(side='left', fill='x', expand=True)
        tk.Label(heading, text='JARVIS', bg=BG, fg=TEXT, font=('Segoe UI', 20, 'bold')).pack(anchor='w')
        self.status_label = tk.Label(heading, textvariable=self.status, bg=BG, fg=ACCENT, font=('Segoe UI', 10))
        self.status_label.pack(anchor='w')
        self._button(header, 'Ẩn', self.hide).pack(side='right')
        self.update_btn = self._button(header, '🔄 Cập nhật', self.check_and_apply_update)
        self.update_btn.pack(side='right', padx=(0, 8))
        tk.Label(self.root, textvariable=self.detail, bg=BG, fg=MUTED, font=('Segoe UI', 9), wraplength=445).pack(fill='x', padx=22, pady=(0,12))
        self.controls = tk.Frame(self.root, bg=BG)
        self.controls.pack(side='bottom', fill='x')
        self.history = scrolledtext.ScrolledText(self.root, wrap='word', bg=PANEL, fg=TEXT,
                                               insertbackground=TEXT, relief='flat', bd=0, padx=16, pady=14,
                                               font=('Segoe UI', 11), height=12, state='disabled')
        self.history.pack(fill='both', expand=True, padx=22)
        self.history.tag_config('role', foreground=ACCENT, font=('Segoe UI', 10, 'bold'))
        self.history.tag_config('notice', foreground=MUTED, font=('Segoe UI', 10))
        self.add_message('Jarvis', 'Tôi sẵn sàng. Bạn có thể nhập yêu cầu, nhấn “Nói với Jarvis”, hoặc bật gọi bằng giọng nói bên dưới.')
        self.confirm_frame = tk.Frame(self.controls, bg='#302b20', padx=12, pady=10)
        self.confirm_text = scrolledtext.ScrolledText(self.confirm_frame, bg='#302b20', fg='#ffe6ac',
                                                    font=('Segoe UI', 10), wrap='word', height=5,
                                                    relief='flat', state='disabled')
        self.confirm_text.pack(fill='x')
        buttons = tk.Frame(self.confirm_frame, bg='#302b20')
        buttons.pack(fill='x', pady=(8,0))
        self._button(buttons, 'Hủy', lambda: self.answer_confirmation(False)).pack(side='right')
        self._button(buttons, 'Xác nhận thao tác', lambda: self.answer_confirmation(True), primary=True).pack(side='right', padx=8)
        self.compose = tk.Frame(self.controls, bg=BG)
        self.compose.pack(fill='x', padx=22, pady=(12,6))
        self.entry = tk.Entry(self.compose, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief='flat', font=('Segoe UI', 11))
        self.entry.pack(side='left', fill='x', expand=True, ipady=11, padx=(0,8))
        self.entry.bind('<Return>', lambda event: self.send_text())
        self.send_button = self._button(self.compose, 'Gửi', self.send_text, primary=True)
        self.send_button.pack(side='right')
        actions = tk.Frame(self.controls, bg=BG)
        actions.pack(fill='x', padx=22, pady=6)
        self.voice_button = self._button(actions, 'Nói với Jarvis', self.start_voice)
        self.voice_button.pack(side='left')
        self.screen_button = self._button(actions, '📸 Xem màn hình', self.inspect_screen_action)
        self.screen_button.pack(side='left', padx=(8,0))
        self.stop_button = self._button(actions, 'Dừng ngay', self.stop_all)
        self.stop_button.configure(fg='#ffc3c3')
        self.stop_button.pack(side='right')
        options = tk.Frame(self.controls, bg=BG)
        options.pack(fill='x', padx=18)
        self._check(options, 'Cho phép mic', self.mic_enabled, self.toggle_mic).pack(side='left')
        self._check(options, 'Đọc phản hồi', self.speak_enabled).pack(side='right')
        self._check(self.controls, 'Bật gọi “Jarvis” bằng giọng nói', self.wake_enabled, self.toggle_wake).pack(anchor='w', padx=18)
        footer = tk.Frame(self.controls, bg=BG)
        footer.pack(fill='x', padx=18, pady=(0,12))
        self._check(footer, 'Tự chạy cùng Windows', self.startup_enabled, self.toggle_startup).pack(side='left')
        self._button(footer, 'Thoát', self.close).pack(side='right')

    def _build_orb(self):
        self.orb = tk.Toplevel(self.root)
        self.orb.overrideredirect(True)
        self.orb.attributes('-topmost', True)
        self.orb.configure(bg='#ff00ff')
        self.orb.attributes('-transparentcolor', '#ff00ff')
        self.orb.geometry(f'96x96+{self.root.winfo_screenwidth()-125}+{self.root.winfo_screenheight()-180}')
        self.orb_canvas = tk.Canvas(self.orb, width=96, height=96, bg='#ff00ff', highlightthickness=0)
        self.orb_canvas.pack()
        self.orb_canvas.create_image(48,48,image=self.small_icon)
        self.orb_ring = self.orb_canvas.create_oval(7,7,89,89,outline=ACCENT,width=2)
        self.orb_canvas.bind('<ButtonPress-1>', self._drag_start)
        self.orb_canvas.bind('<B1-Motion>', self._drag_move)
        self.orb_canvas.bind('<ButtonRelease-1>', self._drag_end)
        self.orb_canvas.bind('<Button-3>', lambda event: self.stop_all())
        self.orb.withdraw()

    def _drag_start(self, event):
        self.drag_origin = (event.x_root, event.y_root, self.orb.winfo_x(), self.orb.winfo_y())
        self.dragged = False

    def _drag_move(self, event):
        x,y,ox,oy = self.drag_origin
        dx,dy = event.x_root-x,event.y_root-y
        self.dragged = abs(dx)+abs(dy)>4
        self.orb.geometry(f'+{max(0,min(self.root.winfo_screenwidth()-96,ox+dx))}+{max(0,min(self.root.winfo_screenheight()-96,oy+dy))}')

    def _drag_end(self, event):
        if not self.dragged:
            self.summon()

    def _start_tray(self):
        try:
            import pystray
            self.tray = pystray.Icon('Jarvis', draw_icon(64), 'Jarvis · Ctrl+Alt+J', pystray.Menu(
                pystray.MenuItem('Gọi Jarvis', lambda icon,item: self.events.put({'kind':'summon'}), default=True),
                pystray.MenuItem('Đọc chữ bôi đen (Ctrl+Alt+R)', lambda icon,item: self.events.put({'kind':'read_selection'})),
                pystray.MenuItem('Dừng ngay', lambda icon,item: self.events.put({'kind':'stop'})),
                pystray.MenuItem('Thoát', lambda icon,item: self.events.put({'kind':'quit'}))))
            self.tray.run_detached()
        except Exception as exc:
            self.tray = None
            self.add_message('Hệ thống', f'Không tạo được icon khay: {exc}. Cửa sổ sẽ được giữ mở.')

    def summon(self, bounce=False):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        self.entry.focus_set()
        self.orb.deiconify()
        if bounce:
            self.bounce()

    def bounce(self):
        """Hiệu ứng cửa sổ và quả cầu tưng lên nhẹ khi gọi Jarvis."""
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.attributes('-topmost', True)
            self.root.after(350, lambda: self.root.attributes('-topmost', False) if not self.closed else None)
            self.root.update_idletasks()
            w = self.root.winfo_width()
            h = self.root.winfo_height()
            x = self.root.winfo_x()
            base_y = self.root.winfo_y()
            # Nhịp nảy: bật lên ~26px rồi hồi về vị trí ban đầu
            offsets = [-16, -26, -22, -14, -5, 3, 0]

            def _step(i=0):
                if i < len(offsets) and not self.closed:
                    dy = offsets[i]
                    self.root.geometry(f'{w}x{h}+{x}+{base_y + dy}')
                    self.root.after(22, _step, i + 1)
                elif not self.closed:
                    self.root.geometry(f'{w}x{h}+{x}+{base_y}')

            self.root.after(5, _step)
        except Exception:
            pass

        try:
            if hasattr(self, 'orb') and self.orb and self.orb.winfo_viewable():
                orb_x = self.orb.winfo_x()
                orb_base_y = self.orb.winfo_y()
                orb_offsets = [-14, -22, -18, -10, 2, 0]

                def _orb_step(i=0):
                    if i < len(orb_offsets) and not self.closed:
                        dy = orb_offsets[i]
                        self.orb.geometry(f'+{orb_x}+{orb_base_y + dy}')
                        self.orb.after(22, _orb_step, i + 1)
                    elif not self.closed:
                        self.orb.geometry(f'+{orb_x}+{orb_base_y}')

                self.root.after(5, _orb_step)
        except Exception:
            pass

    def _handle_wake_summon(self):
        """Tưng cửa sổ lên và phản hồi giọng nói 'Có tôi' trước khi lắng nghe."""
        self.bounce()
        self.set_state('Speaking')
        self.status.set('Có tôi!')
        self.detail.set('Jarvis: “Có tôi!”')

        def _speak_and_listen():
            reply_text = self.settings.get('voice', {}).get('wake_reply', 'Có tôi')
            if self.speak_enabled.get():
                try:
                    from voice.text_to_speech import speak
                    voice_settings = self.settings.get('voice', {})
                    speak(reply_text, voice_name=voice_settings.get('voice_name'), timeout=4)
                except Exception:
                    pass
            if not self.closed:
                self.root.after(100, self._voice_after_wake)

        threading.Thread(target=_speak_and_listen, daemon=True).start()

    def hide(self):
        if self.tray:
            self.root.withdraw()
            if not self.controller.busy:
                self.orb.withdraw()
        else:
            self.root.iconify()

    def add_message(self, role, text):
        self.history.configure(state='normal')
        self.history.insert('end', role.upper()+'\n', 'role')
        self.history.insert('end', str(text)+'\n\n', 'notice' if role=='Hệ thống' else '')
        self.history.see('end')
        self.history.configure(state='disabled')

    def set_state(self, state):
        self.state = state
        label,color = STATES.get(state, (state,ACCENT))
        self.status.set(label)
        self.status_label.configure(fg=color)
        self.orb_canvas.itemconfigure(self.orb_ring, outline=color)

    def _start(self, kind, text=''):
        if self.controller.busy:
            self.detail.set('Đang xử lý một yêu cầu. Bạn có thể nhấn Dừng ngay.')
            return
        self.wake.stop()
        self.confirm_frame.pack_forget()
        settings = {**self.settings.get('voice', {}), 'speak_responses': self.speak_enabled.get()}
        try:
            self.browser_service.start()
            self.controller.start(kind, text, settings)
            self.current_id = self.controller.request_id
            self.current_kind = kind
            self.set_state('Starting' if kind=='voice' else 'Thinking')
            self.orb.deiconify()
            self.send_button.configure(state='disabled')
            self.voice_button.configure(state='disabled')
            if hasattr(self, 'screen_button'):
                self.screen_button.configure(state='disabled')
        except Exception as exc:
            self.set_state('Error')
            self.add_message('Hệ thống', str(exc))

    def send_text(self):
        text = self.entry.get().strip()
        if text and not self.controller.busy:
            self.entry.delete(0,'end')
            self.add_message('Bạn', text)
            self._start('text', text)

    def start_voice(self):
        if not self.mic_enabled.get():
            self.detail.set('Mic đang tắt. Bật “Cho phép mic” để nói.')
            return
        if self.controller.busy:
            return
        self.summon()
        self.detail.set('Hãy nói khi trạng thái chuyển sang “Đang nghe bạn”.')
        self._start('voice')

    def _check_update_badge(self):
        try:
            info = updater.check_update()
            if info.get('has_update') and hasattr(self, 'update_btn'):
                self.update_btn.configure(bg='#e6bc72', fg='#0b1420', text='⭐ Cập nhật mới')
        except Exception:
            pass

    def check_and_apply_update(self):
        try:
            info = updater.check_update()
        except Exception as exc:
            messagebox.showerror('Cập nhật Jarvis', f'Lỗi khi kiểm tra bản cập nhật:\n{exc}')
            return

        if info.get('has_update'):
            ans = messagebox.askyesno(
                'Cập nhật Jarvis',
                f"{info['message']}\n\nMở trình cài đặt bản cập nhật? Bạn sẽ xem tiến trình và kết quả cài đặt trong cửa sổ riêng."
            )
            if ans:
                self.add_message('Hệ thống', 'Đang mở bộ cài đã xác minh. Hãy làm theo hướng dẫn trong cửa sổ cài đặt.')
                try:
                    updater.apply_silent_update(info['installer'])
                except Exception as exc:
                    messagebox.showerror('Lỗi cập nhật', f'Không thể kích hoạt bộ cài:\n{exc}')
            return

        if info.get('can_rebuild'):
            ans = messagebox.askyesno(
                'Cập nhật Jarvis',
                f"{info['message']}\n\nPhát hiện mã nguồn dự án tại D:\\AI_Assistant.\nBạn có muốn biên dịch lại ứng dụng từ source và nâng cấp ngay không?\n(Quá trình build có thể mất 1-2 phút)"
            )
            if ans:
                self.add_message('Hệ thống', '⚙️ Đang biên dịch ứng dụng từ mã nguồn D:\\AI_Assistant... Vui lòng đợi trong giây lát.')
                self.set_state('Executing')
                self.status.set('Đang biên dịch...')
                self.update_btn.configure(state='disabled')

                def _rebuild_worker():
                    try:
                        updater.rebuild_from_source(
                            status_cb=lambda msg: self.events.put({'kind': 'notice', 'text': msg})
                        )
                    except Exception as exc:
                        self.events.put({'kind': 'notice', 'text': f'Biên dịch thất bại: {exc}'})
                    finally:
                        self.events.put({'kind': 'update_finished'})

                threading.Thread(target=_rebuild_worker, daemon=True).start()
            return

        messagebox.showinfo('Cập nhật Jarvis', f"{info['message']}\nHiện không có bản cập nhật mới nào.")

    def inspect_screen_action(self):
        if self.controller.busy:
            return
        self.summon()
        self.add_message('Bạn', '📸 [Xem và giải thích màn hình hiện tại]')
        self._start('text', 'Hãy xem màn hình hiện tại, nhận diện ứng dụng đang mở, phát hiện các thông báo lỗi nếu có và giải thích cách xử lý.')

    def answer_confirmation(self, accepted):
        request_id = self.pending_confirmation
        self.pending_confirmation = None
        self.confirm_frame.pack_forget()
        if request_id:
            self.controller.confirm(request_id, accepted)

    def stop_all(self):
        if self.reader and self.reader.is_speaking:
            self.reader.stop()
        self.wake_enabled.set(False)
        self.wake.stop()
        self.controller.stop()
        self.browser_service.stop()
        self.current_id = None
        self.pending_confirmation = None
        self.confirm_frame.pack_forget()
        self.set_state('Stopped')
        self.detail.set('Đã ngắt nghe, đọc, xử lý và phiên Edge Jarvis. Thao tác đã xong không bị hoàn tác.')
        self.send_button.configure(state='normal')
        self.voice_button.configure(state='normal')
        if hasattr(self, 'screen_button'):
            self.screen_button.configure(state='normal')

    def read_selected_text_action(self):
        if self.reader and self.reader.is_speaking:
            self.reader.stop()
            self.set_state('Idle')
            self.detail.set('Đã dừng đọc văn bản.')
            return

        def _capture_and_speak():
            import winsound
            try:
                winsound.MessageBeep(winsound.MB_OK)
            except Exception:
                pass
            from voice.screen_reader import get_selected_text, JarvisTextReader

            if self.reader is None:
                voice_cfg = self.settings.get('voice', {})
                self.reader = JarvisTextReader(
                    voice_name=voice_cfg.get('voice_name'),
                    rate=voice_cfg.get('tts_rate', 0),
                    volume=voice_cfg.get('tts_volume', 100)
                )

            text = get_selected_text()
            if not text:
                self.events.put({
                    'kind': 'reader_status',
                    'state': 'Speaking',
                    'text': 'Chưa có chữ nào được bôi đen. Hãy quét chọn chữ rồi nhấn lại phím tắt.'
                })
                self.reader.read_text('')
                return

            preview = (text[:65] + '...') if len(text) > 65 else text
            self.events.put({
                'kind': 'reader_status',
                'state': 'Speaking',
                'text': f'Đang đọc: “{preview}”'
            })

            self.reader.on_finish = lambda: self.events.put({
                'kind': 'reader_status',
                'state': 'Idle',
                'text': 'Đã đọc xong văn bản được chọn.'
            })
            self.reader.on_stop = lambda: self.events.put({
                'kind': 'reader_status',
                'state': 'Idle',
                'text': 'Đã dừng đọc.'
            })
            self.reader.read_text(text)

        threading.Thread(target=_capture_and_speak, daemon=True, name='jarvis-read-selection').start()

    def translate_selected_text_action(self):
        """Chỉ mở cửa sổ dịch thuật sang Tiếng Việt, TUYỆT ĐỐI KHÔNG PHÁT ÂM THANH."""
        if self.reader and self.reader.is_speaking:
            self.reader.stop()

        def _capture_and_translate():
            from voice.screen_reader import get_selected_text
            from voice.translator import show_translation_popup
            text = get_selected_text()
            show_translation_popup(text)

        threading.Thread(target=_capture_and_translate, daemon=True, name='jarvis-translate-selection').start()

    def toggle_mic(self):
        if not self.mic_enabled.get():
            self.wake_enabled.set(False)
            self.wake.stop()
            if self.current_kind=='voice' and self.controller.busy:
                self.stop_all()
            else:
                self.detail.set('Microphone đã tắt.')

    def toggle_wake(self):
        if self.wake_enabled.get() and not self.mic_enabled.get():
            self.wake_enabled.set(False)
            self.detail.set('Bật “Cho phép mic” trước khi dùng wake word.')
            return
        self._resume_wake()

    def _resume_wake(self):
        if self.closed:
            return
        if not self.wake_enabled.get() or not self.mic_enabled.get():
            self.wake.stop()
            if not self.controller.busy:
                self.set_state('Idle')
            return
        if not self.controller.busy and not self.wake.busy:
            try:
                self.wake.start('wake')
                self.detail.set('Wake word đang bật: mic chỉ chờ “Jarvis” hoặc “Hey Jarvis”.')
            except Exception as exc:
                self.wake_enabled.set(False)
                self.add_message('Hệ thống', str(exc))

    def toggle_startup(self):
        try:
            startup.set_enabled(self.startup_enabled.get())
            self.detail.set('Đã bật chạy cùng Windows.' if self.startup_enabled.get() else 'Đã tắt chạy cùng Windows.')
        except OSError as exc:
            self.startup_enabled.set(startup.is_enabled())
            self.add_message('Hệ thống', f'Không cập nhật được khởi động: {exc}')

    def _handle_event(self, event):
        kind = event.get('kind')
        if kind == 'update_finished':
            if not self.controller.busy:
                self.set_state('Idle')
            self.update_btn.configure(state='normal')
            return
        source = event.get('source')
        if source == 'wake':
            if event.get('request_id') != self.wake.request_id:
                return
            if kind == 'wake':
                self.wake.stop()
                self._handle_wake_summon()
            elif kind == 'state' and not self.controller.busy:
                self.set_state('WakeListening')
            elif kind == 'error' or (kind=='finished' and self.wake_enabled.get()):
                self.wake_enabled.set(False)
                self.set_state('Error')
                self.add_message('Hệ thống', event.get('text','Bộ nghe Jarvis đã dừng. Bật lại để thử.'))
            return
        if source == 'task' and event.get('request_id') != self.current_id:
            return
        if kind == 'summon':
            self.summon(bounce=True)
        elif kind == 'screen':
            self.inspect_screen_action()
        elif kind == 'read_selection':
            self.read_selected_text_action()
        elif kind == 'translate_selection':
            self.translate_selected_text_action()
        elif kind == 'reader_status':
            rst = event.get('state')
            if rst == 'Speaking':
                self.set_state('Speaking')
                self.status.set('Đang đọc...')
                self.detail.set(event.get('text', 'Đang đọc văn bản đã chọn...'))
            elif rst == 'Idle':
                if not self.controller.busy:
                    self.set_state('Idle')
                    self.detail.set(event.get('text', 'Ctrl+Alt+J để gọi • F9/Ctrl+Alt+R đọc • F10 dịch Tiếng Việt • Ctrl+Alt+K dừng'))
        elif kind == 'stop':
            self.stop_all()
        elif kind == 'quit':
            self.close()
        elif kind == 'state':
            self.set_state(event['state'])
        elif kind in {'notice','error'}:
            self.add_message('Hệ thống', event.get('text','Lỗi không xác định.'))
            if kind=='error': self.set_state('Error')
        elif kind == 'transcript':
            self.add_message('Bạn', event['text'])
        elif kind == 'response':
            self.add_message('Jarvis', event['text'])
        elif kind == 'confirm':
            self.pending_confirmation = self.current_id
            self.set_state('Confirm')
            self.confirm_text.configure(state='normal')
            self.confirm_text.delete('1.0','end')
            self.confirm_text.insert('end','Thực hiện '+event['tool']+'?\n'+json.dumps(event['arguments'],ensure_ascii=False,indent=2))
            self.confirm_text.configure(state='disabled')
            self.confirm_frame.pack(fill='x', padx=22, pady=(10,0), before=self.compose)
            self.summon()
        elif kind == 'finished':
            self.current_id = None
            self.pending_confirmation = None
            self.confirm_frame.pack_forget()
            self.send_button.configure(state='normal')
            self.voice_button.configure(state='normal')
            if hasattr(self, 'screen_button'):
                self.screen_button.configure(state='normal')
            if event.get('exit_code') not in (None,0):
                self.set_state('Error')
                self.add_message('Hệ thống','Tiến trình xử lý đã dừng bất thường; bạn có thể thử lại.')
            elif self.state != 'Error':
                self.set_state('Idle')
            self.root.after(1200, self._resume_wake)

    def _voice_after_wake(self):
        if not self.closed and self.wake_enabled.get() and self.mic_enabled.get():
            self.start_voice()

    def _poll(self):
        if self.closed:
            return
        for _ in range(100):
            try:
                self._handle_event(self.events.get_nowait())
            except queue.Empty:
                break
        if not self.closed:
            self.root.after(60, self._poll)

    def _animate(self):
        if self.closed:
            return
        self.phase += 0.15
        busy = self.state in {'Listening','Thinking','Transcribing','Speaking','Executing'}
        radius = 40 + (3*math.sin(self.phase) if busy else 0)
        self.orb_canvas.coords(self.orb_ring,48-radius,48-radius,48+radius,48+radius)
        self.root.after(70, self._animate)

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.wake.stop()
        self.controller.stop()
        self.browser_service.stop()
        if self.hotkeys:
            self.hotkeys.close()
        if self.tray:
            self.tray.stop()
        self.root.destroy()

    def run(self):
        self.root.mainloop()
