#!/usr/bin/env python3
"""
STL to STEP Converter — GUI
Graphical interface for batch-converting STL files to STEP format.
Requires: customtkinter, cadquery-ocp (OpenCASCADE bindings).

Usage:
    python stl_to_step_gui.py
"""

import os
import sys
import threading
import queue
from pathlib import Path


# =============================================================================
# GUI i18n — Ukrainian / English
# =============================================================================

T = {
    'en': {
        'title': 'STL to STEP',
        'files_header': '📁 STL files:',
        'files_none': 'No files selected',
        'add_files': '+ Add files',
        'clear_files': '✕ Clear',
        'settings': '⚙ Settings',
        'sew_faces': 'Sew faces into shells/solids',
        'sew_tolerance': 'Sew tolerance:',
        'deflection': 'Mesh quality:',
        'output_header': '💾 Save to:',
        'output_none': '(not selected)',
        'browse': '📂 Browse…',
        'open_folder': '📂 Open folder',
        'convert': '▶ Convert',
        'converting': '⏳ Converting…',
        'ready': 'Ready.',
        'select_stl': 'Select STL files',
        'select_output': 'Select output folder',
        'file_info': '{n} files ({size:.1f} MB)',
        'log_converting': 'Converting: {name} → {step_name}',
        'log_ok': '   ✓ {path} ({size_mb:.2f} MB)',
        'log_error': '   ✗ {error}',
        'startup_1': 'STL to STEP Converter started',
        'startup_2': 'Add STL files, choose output folder, and click Convert',
        'warning_no_files': 'No files',
        'warning_no_files_msg': 'Add at least one STL file.',
        'warning_no_output': 'No folder',
        'warning_no_output_msg': 'Choose an output folder.',
        'error_stl_import': 'STL to STEP converter module not found.\nEnsure stl_to_step.py is in the same folder.',
        'render_start': '▶ Starting: {n} files',
        'render_folder': 'Folder: {output_dir}',
        'status_errors': '⚠ Done with {n} errors (ok: {ok}/{total})',
        'status_ok': '✅ Done! {total} files converted',
        'critical_error': '❌ Critical error: {e}',
        'error_summary': '{n} errors:',
        'error_item': '   • {f}: {e}',
        'about': 'STL to STEP Converter\n\nConverts triangular mesh STL files to\nSTEP CAD format using OpenCASCADE.\n\n© 2026',
    },
    'uk': {
        'title': 'STL → STEP',
        'files_header': '📁 STL файли:',
        'files_none': 'Файли не вибрано',
        'add_files': '+ Додати файли',
        'clear_files': '✕ Очистити',
        'settings': '⚙ Налаштування',
        'sew_faces': "Зшити грані в оболонки/тіла",
        'sew_tolerance': 'Допуск зшивання:',
        'deflection': 'Якість сітки:',
        'output_header': '💾 Зберегти в:',
        'output_none': '(не вибрано)',
        'browse': '📂 Огляд…',
        'open_folder': '📂 Відкрити теку',
        'convert': '▶ Конвертувати',
        'converting': '⏳ Конвертація…',
        'ready': 'Готово.',
        'select_stl': 'Виберіть STL файли',
        'select_output': 'Виберіть теку для збереження',
        'file_info': '{n} файлів ({size:.1f} МБ)',
        'log_converting': 'Конвертація: {name} → {step_name}',
        'log_ok': '   ✓ {path} ({size_mb:.2f} МБ)',
        'log_error': '   ✗ {error}',
        'startup_1': 'STL → STEP Конвертер запущено',
        'startup_2': "Додайте STL файли, виберіть теку та натисніть Конвертувати",
        'warning_no_files': 'Немає файлів',
        'warning_no_files_msg': 'Додайте хоча б один STL файл.',
        'warning_no_output': 'Немає теки',
        'warning_no_output_msg': "Виберіть теку для збереження.",
        'error_stl_import': 'Модуль конвертера STL→STEP не знайдено.\nПереконайтеся, що stl_to_step.py в тій самій папці.',
        'render_start': '▶ Запуск: {n} файлів',
        'render_folder': 'Тека: {output_dir}',
        'status_errors': '⚠ Завершено з {n} помилками (успішно: {ok}/{total})',
        'status_ok': '✅ Готово! {total} файлів сконвертовано',
        'critical_error': '❌ Критична помилка: {e}',
        'error_summary': '{n} помилок:',
        'error_item': '   • {f}: {e}',
        'about': 'STL → STEP Конвертер\n\nКонвертує трикутні STL сітки у\nSTEP CAD формат через OpenCASCADE.\n\n© 2026',
    },
}


# =============================================================================
# Import converter module (with DLL bootstrap)
# =============================================================================

def _find_converter_module() -> str | None:
    """Locate stl_to_step.py next to this script or in the bundle."""
    if getattr(sys, 'frozen', False):
        base = Path(sys._MEIPASS)  # type: ignore[attr-defined]
    else:
        base = Path(__file__).resolve().parent

    candidate = base / 'stl_to_step.py'
    if candidate.is_file():
        return str(candidate)

    candidate = Path.cwd() / 'stl_to_step.py'
    if candidate.is_file():
        return str(candidate)

    return None


_converter_path = _find_converter_module()
_convert_fn = None
_get_info_fn = None


def _ensure_converter_imported():
    """Import (or re-import) the converter module."""
    global _convert_fn, _get_info_fn
    if _convert_fn is not None:
        return True

    path = _find_converter_module()
    if not path:
        return False

    import importlib.util
    spec = importlib.util.spec_from_file_location('stl_to_step', path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules['stl_to_step'] = mod
    spec.loader.exec_module(mod)

    _convert_fn = mod.convert_stl_to_step
    _get_info_fn = mod.get_stl_info
    return True


# =============================================================================
# GUI Application
# =============================================================================

class StlToStepApp:
    """Main GUI application — styled like STL Screenshot."""

    def __init__(self):
        import customtkinter as ctk
        from tkinter import filedialog, messagebox

        ctk.set_appearance_mode('dark')
        ctk.set_default_color_theme('blue')

        self.ctk = ctk
        self.filedialog = filedialog
        self.messagebox = messagebox

        self.lang = 'en'
        self.files: list[Path] = []
        self.output_dir: str = ''
        self._converting = False
        self.render_queue: queue.Queue = queue.Queue()

        # ── Window ───────────────────────────────────────────────────────
        self.root = ctk.CTk()
        self.root.title(self._t('title'))
        self.root.geometry('680x560')
        self.root.minsize(520, 420)

        self.root.grid_rowconfigure(4, weight=1)  # log area expands
        self.root.grid_columnconfigure(0, weight=1)

        self._build_ui()
        self._log(self._t('startup_1'))
        self._log(self._t('startup_2'))
        self._log('')

    # ── i18n helpers ────────────────────────────────────────────────────
    def _t(self, key: str, **kwargs) -> str:
        """Get translated string, fallback to English."""
        val = T.get(self.lang, {}).get(key) or T['en'].get(key, key)
        if kwargs:
            return val.format(**kwargs)
        return val

    def _toggle_language(self):
        self.lang = 'en' if self.lang == 'uk' else 'uk'
        self.lang_btn.configure(text='EN' if self.lang == 'uk' else 'UA')
        # Re-apply translatable strings
        self.title_lbl.configure(text=self._t('title'))
        self._apply_to_widget('files_header', self.files_hdr)
        self._apply_to_widget('add_files', self.add_btn)
        self._apply_to_widget('clear_files', self.clear_btn)
        self._apply_to_widget('settings', self.settings_hdr)
        self._apply_to_widget('sew_faces', self.sew_cb)
        self._apply_to_widget('sew_tolerance', self.sew_tol_lbl)
        self._apply_to_widget('deflection', self.defl_lbl)
        self._apply_to_widget('output_header', self.out_hdr)
        self._apply_to_widget('browse', self.browse_btn)
        self._apply_to_widget('open_folder', self.open_btn)
        self._apply_to_widget('convert', self.convert_btn)
        self._update_files_label()
        self._update_out_label()

    def _apply_to_widget(self, key, widget):
        try:
            widget.configure(text=self._t(key))
        except Exception:
            pass

    # ── UI build ────────────────────────────────────────────────────────
    def _build_ui(self):
        ctk = self.ctk

        # ── Title row ────────────────────────────────────────────────────
        title_row = ctk.CTkFrame(self.root, fg_color='transparent')
        title_row.grid(row=0, column=0, pady=(14, 6), padx=18, sticky='ew')
        title_row.grid_columnconfigure(0, weight=1)

        self.title_lbl = ctk.CTkLabel(
            title_row,
            text=self._t('title'),
            font=ctk.CTkFont(size=22, weight='bold'),
        )
        self.title_lbl.grid(row=0, column=0, sticky='w')

        self.lang_btn = ctk.CTkButton(
            title_row,
            text='EN' if self.lang == 'uk' else 'UA',
            width=50,
            height=32,
            fg_color='#444',
            font=ctk.CTkFont(size=14, weight='bold'),
            command=self._toggle_language,
        )
        self.lang_btn.grid(row=0, column=1, sticky='e')

        # ── Files frame ──────────────────────────────────────────────────
        files_frame = ctk.CTkFrame(self.root)
        files_frame.grid(row=1, column=0, padx=18, pady=(4, 8), sticky='ew')
        files_frame.grid_columnconfigure(1, weight=1)

        self.files_hdr = ctk.CTkLabel(
            files_frame,
            font=ctk.CTkFont(size=14),
        )
        self.files_hdr.grid(row=0, column=0, padx=(14, 8), pady=10, sticky='w')

        self.files_label = ctk.CTkLabel(files_frame, text_color='gray')
        self.files_label.grid(row=0, column=1, padx=4, pady=10, sticky='w')

        btn_frame = ctk.CTkFrame(files_frame, fg_color='transparent')
        btn_frame.grid(row=0, column=2, padx=(4, 14), pady=10, sticky='e')

        self.add_btn = ctk.CTkButton(btn_frame, width=120, command=self._on_add_files)
        self.add_btn.pack(side='left', padx=2)

        self.clear_btn = ctk.CTkButton(btn_frame, width=90, fg_color='#555', command=self._on_clear_files)
        self.clear_btn.pack(side='left', padx=2)

        # Apply i18n
        self._apply_to_widget('files_header', self.files_hdr)
        self._apply_to_widget('files_none', self.files_label)
        self._apply_to_widget('add_files', self.add_btn)
        self._apply_to_widget('clear_files', self.clear_btn)

        # ── Settings frame ───────────────────────────────────────────────
        settings_frame = ctk.CTkFrame(self.root)
        settings_frame.grid(row=2, column=0, padx=18, pady=(0, 8), sticky='ew')

        self.settings_hdr = ctk.CTkLabel(
            settings_frame,
            font=ctk.CTkFont(size=14),
        )
        self.settings_hdr.grid(row=0, column=0, padx=14, pady=(10, 4), sticky='w')
        self._apply_to_widget('settings', self.settings_hdr)

        opt_box = ctk.CTkFrame(settings_frame, fg_color='transparent')
        opt_box.grid(row=1, column=0, padx=14, pady=(2, 10), sticky='ew')

        # Sew checkbox
        self.sew_var = ctk.BooleanVar(value=True)
        self.sew_cb = ctk.CTkCheckBox(
            opt_box,
            variable=self.sew_var,
            font=ctk.CTkFont(size=13),
        )
        self.sew_cb.pack(side='left', padx=(0, 18))
        self._apply_to_widget('sew_faces', self.sew_cb)

        # Sew tolerance
        self.sew_tol_lbl = ctk.CTkLabel(opt_box, font=ctk.CTkFont(size=12))
        self.sew_tol_lbl.pack(side='left', padx=(0, 4))
        self._apply_to_widget('sew_tolerance', self.sew_tol_lbl)

        self.sew_tol_entry = ctk.CTkEntry(opt_box, width=68, font=ctk.CTkFont(size=12, family='Consolas'))
        self.sew_tol_entry.pack(side='left', padx=(0, 18))
        self.sew_tol_entry.insert(0, '0.0001')

        # Deflection
        self.defl_lbl = ctk.CTkLabel(opt_box, font=ctk.CTkFont(size=12))
        self.defl_lbl.pack(side='left', padx=(0, 4))
        self._apply_to_widget('deflection', self.defl_lbl)

        self.defl_entry = ctk.CTkEntry(opt_box, width=52, font=ctk.CTkFont(size=12, family='Consolas'))
        self.defl_entry.pack(side='left')
        self.defl_entry.insert(0, '1.0')

        # ── Output frame ─────────────────────────────────────────────────
        out_frame = ctk.CTkFrame(self.root)
        out_frame.grid(row=3, column=0, padx=18, pady=(0, 8), sticky='ew')
        out_frame.grid_columnconfigure(1, weight=1)

        self.out_hdr = ctk.CTkLabel(
            out_frame,
            font=ctk.CTkFont(size=14),
        )
        self.out_hdr.grid(row=0, column=0, padx=(14, 8), pady=10, sticky='w')
        self._apply_to_widget('output_header', self.out_hdr)

        self.out_label = ctk.CTkLabel(out_frame, text_color='gray')
        self.out_label.grid(row=0, column=1, padx=4, pady=10, sticky='w')
        self._apply_to_widget('output_none', self.out_label)

        self.browse_btn = ctk.CTkButton(out_frame, width=100, command=self._on_browse_output)
        self.browse_btn.grid(row=0, column=2, padx=(4, 14), pady=10, sticky='e')
        self._apply_to_widget('browse', self.browse_btn)

        # ── Log area ─────────────────────────────────────────────────────
        log_frame = ctk.CTkFrame(self.root)
        log_frame.grid(row=4, column=0, padx=18, pady=(0, 8), sticky='nsew')
        log_frame.grid_rowconfigure(0, weight=1)
        log_frame.grid_columnconfigure(0, weight=1)

        self.log_text = ctk.CTkTextbox(
            log_frame,
            font=ctk.CTkFont(size=12, family='Consolas'),
            state='disabled',
        )
        self.log_text.grid(row=0, column=0, padx=8, pady=8, sticky='nsew')

        # ── Bottom buttons ───────────────────────────────────────────────
        bottom = ctk.CTkFrame(self.root, fg_color='transparent')
        bottom.grid(row=5, column=0, padx=18, pady=(0, 14), sticky='ew')

        self.open_btn = ctk.CTkButton(
            bottom,
            fg_color='#555',
            command=self._on_open_output,
            state='disabled',
        )
        self.open_btn.pack(side='left', padx=2)
        self._apply_to_widget('open_folder', self.open_btn)

        self.progress = ctk.CTkProgressBar(bottom, width=200)
        self.progress.pack(side='right', padx=(0, 14))
        self.progress.set(0)

        self.convert_btn = ctk.CTkButton(
            bottom,
            fg_color='#2a8',
            width=160,
            height=36,
            font=ctk.CTkFont(size=15, weight='bold'),
            command=self._on_convert,
        )
        self.convert_btn.pack(side='right', padx=4)
        self._apply_to_widget('convert', self.convert_btn)

        # ── Keyboard shortcuts ───────────────────────────────────────────
        self.root.bind('<Control-o>', lambda e: self._on_add_files())
        self.root.bind('<Control-r>', lambda e: self._on_convert())

        # Initial updates
        self._update_files_label()
        self._update_out_label()

    # ── File list management ─────────────────────────────────────────────
    def _update_files_label(self):
        n = len(self.files)
        if n == 0:
            self.files_label.configure(text=self._t('files_none'), text_color='gray')
        else:
            total_mb = sum(f.stat().st_size for f in self.files) / (1024 * 1024)
            self.files_label.configure(
                text=self._t('file_info', n=n, size=total_mb),
                text_color='white',
            )

    def _update_out_label(self):
        if self.output_dir:
            self.out_label.configure(text=self.output_dir, text_color='white')
        else:
            self.out_label.configure(text=self._t('output_none'), text_color='gray')

    def _on_add_files(self):
        files = self.filedialog.askopenfilenames(
            title=self._t('select_stl'),
            filetypes=[('STL files', '*.stl'), ('All files', '*.*')],
        )
        if not files:
            return
        for f in files:
            fp = Path(f)
            if fp not in self.files:
                self.files.append(fp)
        self._update_files_label()

    def _on_clear_files(self):
        self.files.clear()
        self._update_files_label()

    def _on_browse_output(self):
        d = self.filedialog.askdirectory(title=self._t('select_output'))
        if d:
            self.output_dir = d
            self._update_out_label()
            self.open_btn.configure(state='normal')

    # ── Conversion ───────────────────────────────────────────────────────
    def _on_convert(self):
        if self._converting:
            return

        if not self.files:
            self.messagebox.showwarning(self._t('warning_no_files'), self._t('warning_no_files_msg'))
            return
        if not self.output_dir:
            self.messagebox.showwarning(self._t('warning_no_output'), self._t('warning_no_output_msg'))
            return
        if not _converter_path:
            self.messagebox.showerror('Error', self._t('error_stl_import'))
            return

        # Read options
        sew = self.sew_var.get()
        try:
            sew_tolerance = float(self.sew_tol_entry.get().strip())
        except ValueError:
            sew_tolerance = 1.0e-4
        try:
            deflection = float(self.defl_entry.get().strip())
        except ValueError:
            deflection = 1.0

        # Start
        self._converting = True
        self.convert_btn.configure(text=self._t('converting'), state='disabled')
        self.progress.set(0)

        n = len(self.files)
        self._log('')
        self._log(self._t('render_start', n=n))
        self._log(self._t('render_folder', output_dir=self.output_dir))
        self._log('')

        # Run in background thread
        files = list(self.files)
        output_dir = self.output_dir

        def worker():
            success = 0
            total = len(files)
            errors = []

            for i, stl in enumerate(files):
                step = Path(output_dir) / stl.with_suffix('.step').name
                self.render_queue.put((
                    'log',
                    self._t('log_converting', name=stl.name, step_name=step.name),
                ))
                self.render_queue.put(('progress', (i) / total))

                try:
                    result = _convert_fn(  # type: ignore[misc]
                        stl, step,
                        sew_shells=sew,
                        sewing_tolerance=sew_tolerance,
                        triangulation_deflection=deflection,
                    )
                    size_mb = result.stat().st_size / (1024 * 1024)
                    self.render_queue.put((
                        'log',
                        self._t('log_ok', path=str(step), size_mb=size_mb),
                    ))
                    success += 1
                except Exception as e:
                    self.render_queue.put((
                        'log',
                        self._t('log_error', error=str(e)),
                    ))
                    errors.append((stl.name, str(e)))

                self.render_queue.put(('progress', (i + 1) / total))

            # Summary
            if errors:
                self.render_queue.put(('log', ''))
                self.render_queue.put(('log', self._t('error_summary', n=len(errors))))
                for f, e in errors:
                    self.render_queue.put(('log', self._t('error_item', f=f, e=e)))
                self.render_queue.put((
                    'status',
                    self._t('status_errors', n=len(errors), ok=success, total=total),
                ))
            else:
                self.render_queue.put((
                    'status',
                    self._t('status_ok', total=total),
                ))

            self.render_queue.put(('done', None))

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(100, self._poll_thread)

    def _poll_thread(self):
        try:
            while True:
                msg_type, data = self.render_queue.get_nowait()
                if msg_type == 'log':
                    self._log(data)
                elif msg_type == 'progress':
                    self.progress.set(data)
                elif msg_type == 'status':
                    self._log('')
                    self._log(data)
                elif msg_type == 'done':
                    self._converting = False
                    self.convert_btn.configure(
                        text=self._t('convert'),
                        state='normal',
                    )
                    self.progress.set(1.0)
                    self.open_btn.configure(state='normal')
                    return
        except queue.Empty:
            pass
        self.root.after(100, self._poll_thread)

    # ── Logging ──────────────────────────────────────────────────────────
    def _log(self, text: str):
        self.log_text.configure(state='normal')
        self.log_text.insert('end', text + '\n')
        self.log_text.see('end')
        self.log_text.configure(state='disabled')
        self.root.update()

    # ── Helpers ──────────────────────────────────────────────────────────
    def _on_open_output(self):
        if self.output_dir and os.path.isdir(self.output_dir):
            os.startfile(self.output_dir)

    def _on_close(self):
        if self._converting:
            pass
        self.root.destroy()

    def run(self):
        self.root.protocol('WM_DELETE_WINDOW', self._on_close)
        self.root.mainloop()


# =============================================================================
# Entry point
# =============================================================================

def main() -> None:
    # Pre-import the converter in the main thread so DLL bootstrap runs
    # before any background thread tries to use OCP bindings.
    if _converter_path:
        ok = _ensure_converter_imported()
        if not ok:
            import tkinter.messagebox as mb
            mb.showerror('Error', f'Cannot load converter module:\n{_converter_path}')
            sys.exit(1)

    app = StlToStepApp()
    app.run()


if __name__ == '__main__':
    main()
