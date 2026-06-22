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
import subprocess
import webbrowser
from pathlib import Path

# =============================================================================
# GUI i18n — Ukrainian / English
# =============================================================================

T = {
    'en': {
        'title': 'STL to STEP Converter',
        'add_files': 'Add Files',
        'clear_files': 'Clear',
        'output_folder': 'Output Folder',
        'browse': 'Browse',
        'convert': 'Convert',
        'open_output': 'Open Output Folder',
        'sew_faces': 'Sew adjacent faces (recommended)',
        'sew_tolerance': 'Sew tolerance:',
        'deflection': 'Mesh deflection:',
        'ready': 'Ready.',
        'select_stl': 'Select STL files',
        'select_output': 'Select output folder',
        'no_files': 'No files selected.',
        'converting': 'Converting...',
        'done': 'Done: {success}/{total} converted{fail_part}',
        'error_title': 'Error',
        'error_stl_import': 'STL to STEP converter module not found.\nEnsure stl_to_step.py is in the same folder.',
        'error_no_files': 'Please add at least one STL file.',
        'file_info': '{name} — {size_mb} MB, {tris} triangles ({format})',
        'drop_hint': 'Drop STL files here or click Add Files',
        'file_list_header': 'Files to convert:',
        'log_converting': 'Converting: {name} → {step_name}',
        'log_ok': '  ✓ OK ({size_mb:.2f} MB)',
        'log_error': '  ✗ {error}',
        'about': 'STL to STEP Converter v1.0\n\nConverts triangular mesh STL files to\nSTEP CAD format using OpenCASCADE.\n\n© 2026',
        'menu_file': 'File',
        'menu_add': 'Add Files...\tCtrl+O',
        'menu_clear': 'Clear List',
        'menu_quit': 'Quit\tCtrl+Q',
        'menu_help': 'Help',
        'menu_about': 'About',
    },
    'uk': {
        'title': 'STL → STEP Конвертер',
        'add_files': 'Додати файли',
        'clear_files': 'Очистити',
        'output_folder': 'Вихідна папка',
        'browse': 'Огляд',
        'convert': 'Конвертувати',
        'open_output': 'Відкрити папку',
        'sew_faces': "Зшити суміжні грані (рекомендовано)",
        'sew_tolerance': 'Допуск зшивання:',
        'deflection': 'Точність сітки:',
        'ready': 'Готово.',
        'select_stl': 'Виберіть STL файли',
        'select_output': 'Виберіть вихідну папку',
        'no_files': 'Файли не вибрано.',
        'converting': 'Конвертація...',
        'done': 'Готово: {success}/{total} сконвертовано{fail_part}',
        'error_title': 'Помилка',
        'error_stl_import': 'Модуль конвертера STL→STEP не знайдено.\nПереконайтеся, що stl_to_step.py в тій самій папці.',
        'error_no_files': 'Додайте хоча б один STL файл.',
        'file_info': '{name} — {size_mb} МБ, {tris} трикутників ({format})',
        'drop_hint': 'Перетягніть STL файли сюди або натисніть "Додати файли"',
        'file_list_header': 'Файли для конвертації:',
        'log_converting': 'Конвертація: {name} → {step_name}',
        'log_ok': '  ✓ OK ({size_mb:.2f} МБ)',
        'log_error': '  ✗ {error}',
        'about': 'STL → STEP Конвертер v1.0\n\nКонвертує трикутні STL сітки у\nSTEP CAD формат через OpenCASCADE.\n\n© 2026',
        'menu_file': 'Файл',
        'menu_add': 'Додати файли...\tCtrl+O',
        'menu_clear': 'Очистити список',
        'menu_quit': 'Вийти\tCtrl+Q',
        'menu_help': 'Довідка',
        'menu_about': 'Про програму',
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

    # Also try current working directory
    candidate = Path.cwd() / 'stl_to_step.py'
    if candidate.is_file():
        return str(candidate)

    return None


# We'll import at runtime to ensure DLL bootstrap runs first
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

def _get_customtkinter():
    """Lazy import customtkinter with error handling."""
    try:
        import customtkinter as ctk
        return ctk
    except ImportError:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            'Missing Dependency',
            'customtkinter is required.\n\nInstall it with:\n'
            '  pip install customtkinter'
        )
        root.destroy()
        sys.exit(1)


class StlToStepApp:
    """Main GUI application."""

    def __init__(self):
        self.ctk = _get_customtkinter()
        self.lang = 'en'  # default language
        self.files: list[Path] = []
        self.output_dir: Path = Path.home() / 'Desktop'
        self._converting = False

        # Setup window
        self.ctk.set_appearance_mode('System')
        self.ctk.set_default_color_theme('blue')

        self.root = self.ctk.CTk()
        self.root.title(self.t('title'))
        self.root.geometry('700x550')
        self.root.minsize(500, 400)

        # Protocol
        self.root.protocol('WM_DELETE_WINDOW', self._on_close)

        self._build_ui()

    # ── i18n helper ─────────────────────────────────────────────────────
    def t(self, key: str, **kwargs) -> str:
        """Get translated string. Falls back to English if key missing."""
        val = T.get(self.lang, {}).get(key) or T['en'].get(key, key)
        if kwargs:
            return val.format(**kwargs)
        return val

    def _set_lang(self, lang: str) -> None:
        """Switch language and refresh all UI strings."""
        self.lang = lang
        # Re-apply all translatable strings
        self.root.title(self.t('title'))
        self._lang_btn.configure(text=lang.upper())
        self._add_btn.configure(text=self.t('add_files'))
        self._clear_btn.configure(text=self.t('clear_files'))
        self._out_label.configure(text=self.t('output_folder') + ':')
        self._browse_btn.configure(text=self.t('browse'))
        self._sew_cb.configure(text=self.t('sew_faces'))
        self._sew_tol_label.configure(text=self.t('sew_tolerance'))
        self._defl_label.configure(text=self.t('deflection'))
        self._convert_btn.configure(text=self.t('convert'))
        self._open_btn.configure(text=self.t('open_output'))
        self._status_label.configure(text=self.t('ready'))
        self._drop_label.configure(text=self.t('drop_hint'))
        self._file_list_label.configure(text=self.t('file_list_header'))
        self._refresh_file_list()

    # ── UI build ────────────────────────────────────────────────────────
    def _build_ui(self) -> None:
        # Language toggle (top-right)
        lang_frame = self.ctk.CTkFrame(self.root, fg_color='transparent')
        lang_frame.pack(fill='x', padx=10, pady=(10, 0))

        self._lang_btn = self.ctk.CTkButton(
            lang_frame,
            text='EN',
            width=50,
            height=32,
            font=('Segoe UI', 12, 'bold'),
            command=lambda: self._set_lang('uk' if self.lang == 'en' else 'en'),
        )
        self._lang_btn.pack(side='right')

        # ── File list area ──────────────────────────────────────────────
        self._file_list_label = self.ctk.CTkLabel(
            self.root,
            text=self.t('file_list_header'),
            font=('Segoe UI', 13, 'bold'),
        )
        self._file_list_label.pack(anchor='w', padx=15, pady=(10, 0))

        list_frame = self.ctk.CTkFrame(self.root)
        list_frame.pack(fill='both', expand=True, padx=10, pady=(5, 0))

        self._file_listbox = self.ctk.CTkTextbox(
            list_frame,
            height=10,
            font=('Consolas', 11),
            wrap='none',
        )
        self._file_listbox.pack(fill='both', expand=True, padx=5, pady=5)
        self._file_listbox.configure(state='disabled')

        # Drop hint overlay
        self._drop_label = self.ctk.CTkLabel(
            list_frame,
            text=self.t('drop_hint'),
            font=('Segoe UI', 11, 'italic'),
            text_color='gray',
        )
        self._drop_label.place(relx=0.5, rely=0.5, anchor='center')

        # ── File buttons ────────────────────────────────────────────────
        btn_frame = self.ctk.CTkFrame(self.root, fg_color='transparent')
        btn_frame.pack(fill='x', padx=10, pady=(5, 0))

        self._add_btn = self.ctk.CTkButton(
            btn_frame,
            text=self.t('add_files'),
            command=self._on_add_files,
        )
        self._add_btn.pack(side='left', padx=(5, 5))

        self._clear_btn = self.ctk.CTkButton(
            btn_frame,
            text=self.t('clear_files'),
            fg_color='transparent',
            border_width=1,
            command=self._on_clear_files,
        )
        self._clear_btn.pack(side='left', padx=5)

        # ── Output folder ───────────────────────────────────────────────
        out_frame = self.ctk.CTkFrame(self.root, fg_color='transparent')
        out_frame.pack(fill='x', padx=10, pady=(10, 0))

        self._out_label = self.ctk.CTkLabel(
            out_frame,
            text=self.t('output_folder') + ':',
            font=('Segoe UI', 12),
        )
        self._out_label.pack(side='left')

        self._out_entry = self.ctk.CTkEntry(
            out_frame,
            font=('Consolas', 11),
        )
        self._out_entry.pack(side='left', fill='x', expand=True, padx=(5, 5))
        self._out_entry.insert(0, str(self.output_dir))

        self._browse_btn = self.ctk.CTkButton(
            out_frame,
            text=self.t('browse'),
            width=70,
            command=self._on_browse_output,
        )
        self._browse_btn.pack(side='left')

        # ── Options ─────────────────────────────────────────────────────
        opt_frame = self.ctk.CTkFrame(self.root, fg_color='transparent')
        opt_frame.pack(fill='x', padx=10, pady=(10, 0))

        self._sew_var = self.ctk.BooleanVar(value=False)
        self._sew_cb = self.ctk.CTkCheckBox(
            opt_frame,
            text=self.t('sew_faces'),
            variable=self._sew_var,
        )
        self._sew_cb.pack(side='left', padx=5)

        self._sew_tol_label = self.ctk.CTkLabel(
            opt_frame,
            text=self.t('sew_tolerance'),
            font=('Segoe UI', 12),
        )
        self._sew_tol_label.pack(side='left', padx=(20, 5))

        self._sew_tol_entry = self.ctk.CTkEntry(
            opt_frame,
            width=70,
            font=('Consolas', 11),
        )
        self._sew_tol_entry.pack(side='left')
        self._sew_tol_entry.insert(0, '0.0001')

        self._defl_label = self.ctk.CTkLabel(
            opt_frame,
            text=self.t('deflection'),
            font=('Segoe UI', 12),
        )
        self._defl_label.pack(side='left', padx=(20, 5))

        self._defl_entry = self.ctk.CTkEntry(
            opt_frame,
            width=60,
            font=('Consolas', 11),
        )
        self._defl_entry.pack(side='left')
        self._defl_entry.insert(0, '1.0')

        # ── Convert button ──────────────────────────────────────────────
        self._convert_btn = self.ctk.CTkButton(
            self.root,
            text=self.t('convert'),
            height=40,
            font=('Segoe UI', 14, 'bold'),
            command=self._on_convert,
        )
        self._convert_btn.pack(fill='x', padx=10, pady=(10, 0))

        # ── Progress bar ────────────────────────────────────────────────
        self._progress = self.ctk.CTkProgressBar(self.root)
        self._progress.pack(fill='x', padx=10, pady=(10, 0))
        self._progress.set(0)

        # ── Status bar ──────────────────────────────────────────────────
        status_frame = self.ctk.CTkFrame(self.root, fg_color='transparent')
        status_frame.pack(fill='x', padx=10, pady=(5, 10))

        self._status_label = self.ctk.CTkLabel(
            status_frame,
            text=self.t('ready'),
            font=('Segoe UI', 11),
        )
        self._status_label.pack(side='left')

        self._open_btn = self.ctk.CTkButton(
            status_frame,
            text=self.t('open_output'),
            width=120,
            height=28,
            fg_color='transparent',
            border_width=1,
            command=self._on_open_output,
        )
        self._open_btn.pack(side='right')

        # ── Keyboard shortcuts ──────────────────────────────────────────
        self.root.bind('<Control-o>', lambda e: self._on_add_files())
        self.root.bind('<Control-q>', lambda e: self._on_close())

    # ── File list management ────────────────────────────────────────────
    def _refresh_file_list(self) -> None:
        """Rebuild the file list display."""
        self._file_listbox.configure(state='normal')
        self._file_listbox.delete('1.0', 'end')

        if not self.files:
            self._file_listbox.insert('end', self.t('no_files'))
            self._drop_label.lift()
        else:
            self._drop_label.lower()
            for f in self.files:
                size_mb = f.stat().st_size / (1024 * 1024) if f.exists() else 0
                self._file_listbox.insert(
                    'end',
                    f"{f.name}  ({size_mb:.2f} MB)\n"
                )

        self._file_listbox.configure(state='disabled')

    def _on_add_files(self) -> None:
        from tkinter import filedialog
        paths = filedialog.askopenfilenames(
            title=self.t('select_stl'),
            filetypes=[('STL files', '*.stl'), ('All files', '*.*')],
        )
        if paths:
            for p in paths:
                fp = Path(p)
                if fp not in self.files:
                    self.files.append(fp)
            self._refresh_file_list()

    def _on_clear_files(self) -> None:
        self.files.clear()
        self._refresh_file_list()

    def _on_browse_output(self) -> None:
        from tkinter import filedialog
        path = filedialog.askdirectory(
            title=self.t('select_output'),
            initialdir=str(self.output_dir),
        )
        if path:
            self.output_dir = Path(path)
            self._out_entry.delete(0, 'end')
            self._out_entry.insert(0, str(self.output_dir))

    # ── Conversion ──────────────────────────────────────────────────────
    def _on_convert(self) -> None:
        if self._converting:
            return

        # Validate
        if not self.files:
            self._show_error(self.t('error_no_files'))
            return

        if not _converter_path:
            self._show_error(self.t('error_stl_import'))
            return

        # Read output dir from entry
        out_text = self._out_entry.get().strip()
        if out_text:
            self.output_dir = Path(out_text)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Read options
        sew = self._sew_var.get()
        try:
            sew_tolerance = float(self._sew_tol_entry.get().strip())
        except ValueError:
            sew_tolerance = 1.0e-4
        try:
            deflection = float(self._defl_entry.get().strip())
        except ValueError:
            deflection = 1.0

        # Start conversion
        self._converting = True
        self._convert_btn.configure(state='disabled', text=self.t('converting'))
        self._progress.set(0)
        self._status_label.configure(text=self.t('converting'))

        # Run in background thread
        q: queue.Queue = queue.Queue()
        files = list(self.files)
        output_dir = self.output_dir

        def worker():
            success = 0
            total = len(files)
            for i, stl in enumerate(files):
                step = output_dir / stl.with_suffix('.step').name
                try:
                    result = _convert_fn(  # type: ignore[misc]
                        stl, step,
                        sew_shells=sew,
                        sewing_tolerance=sew_tolerance,
                        triangulation_deflection=deflection,
                    )
                    size_mb = result.stat().st_size / (1024 * 1024)
                    q.put(('ok', i, stl, step, size_mb))
                    success += 1
                except Exception as e:
                    q.put(('error', i, stl, step, str(e)))
                q.put(('progress', (i + 1) / total, None, None, None))
            q.put(('done', success, total, None, None))

        threading.Thread(target=worker, daemon=True).start()
        self._poll_queue(q)

    def _poll_queue(self, q: queue.Queue) -> None:
        """Poll the worker queue for progress updates."""
        try:
            while True:
                msg = q.get_nowait()
                kind = msg[0]

                if kind == 'progress':
                    frac = msg[1]
                    self._progress.set(frac)

                elif kind == 'ok':
                    _, idx, stl, step, size_mb = msg
                    self._log(self.t('log_ok', size_mb=size_mb))

                elif kind == 'error':
                    _, idx, stl, step, error = msg
                    self._log(self.t('log_error', error=error))

                elif kind == 'done':
                    _, success, total = msg
                    self._converting = False
                    self._convert_btn.configure(
                        state='normal',
                        text=self.t('convert'),
                    )

                    fail_count = total - success
                    fail_part = f', {fail_count} з помилкою' if fail_count else ''
                    self._status_label.configure(
                        text=self.t('done', success=success, total=total, fail_part=fail_part)
                    )
                    return

                elif kind == 'log':
                    self._log(msg[1])

        except queue.Empty:
            pass

        if self._converting:
            self.root.after(100, lambda: self._poll_queue(q))

    def _log(self, text: str) -> None:
        """Append a line to the file list/log area."""
        self._file_listbox.configure(state='normal')
        self._file_listbox.insert('end', text + '\n')
        self._file_listbox.see('end')
        self._file_listbox.configure(state='disabled')

    # ── Helpers ─────────────────────────────────────────────────────────
    def _show_error(self, msg: str) -> None:
        from tkinter import messagebox
        messagebox.showerror(self.t('error_title'), msg)

    def _on_open_output(self) -> None:
        """Open output folder in Explorer."""
        out_text = self._out_entry.get().strip()
        if out_text:
            path = Path(out_text)
        else:
            path = self.output_dir

        if path.exists():
            os.startfile(str(path))
        else:
            os.startfile(str(path.parent))

    def _on_close(self) -> None:
        if self._converting:
            # Warn about ongoing conversion?
            pass
        self.root.destroy()

    def run(self) -> None:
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
