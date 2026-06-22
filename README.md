# STL to STEP Converter

Конвертує STL файли у формат STEP (AP214) через OpenCASCADE.

> **Важливо:** STL — це полігональна сітка (трикутники), STEP — це CAD формат з B-Rep геометрією. Конвертація **не** створює параметричні поверхні — результат містить тессельоване представлення вихідної сітки. Проте файл буде відкриватись у Fusion 360, FreeCAD, SolidWorks та інших CAD програмах, які не підтримують STL напряму.

## Можливості

- **Конвертація STL → STEP** (бінарні та ASCII STL файли)
- **GUI** на customtkinter з підтримкою української та англійської мов
- **CLI** режим для пакетної обробки
- **Зшивання граней** (face sewing) для кращої сумісності з CAD
- **Портативний .exe** (~90 MB, не потребує встановлення Python)

## Скріншоти

*(додайте скріншоти сюди)*

## Встановлення

### Windows (.exe)

Завантажте `STL to STEP Converter.exe` з [Releases](https://github.com/denismalovany/stl-to-step/releases).

Просто запустіть — не потрібен Python чи будь-які залежності.

### З вихідного коду

```bash
pip install customtkinter cadquery
git clone https://github.com/denismalovany/stl-to-step.git
cd stl-to-step
python stl_to_step_gui.py
```

## Використання

### GUI

1. Натисніть **"Додати файли"** (або Ctrl+O) щоб вибрати STL файли
2. Виберіть вихідну папку через **"Огляд"**
3. Натисніть **"Конвертувати"**
4. Результати з'являться у вихідній папці

Мову інтерфейсу можна змінити кнопкою `EN`/`UK` у правому верхньому куті.

### CLI

```bash
# Один файл
python stl_to_step.py model.stl

# Вказати вихідний файл
python stl_to_step.py model.stl -o result.step

# Пакетна обробка
python stl_to_step.py *.stl -o ./output/

# Без зшивання граней (швидше, але грані можуть бути роз'єднані)
python stl_to_step.py model.stl --no-sew

# Інформація про файл
python stl_to_step.py model.stl --info
```

## Технічні деталі

- **Ядро:** OpenCASCADE Technology 7.9 через cadquery-ocp
- **GUI:** customtkinter 5.x
- **Вихідний формат:** STEP AP214 (AUTOMOTIVE_DESIGN schema)
- **Підтримувані STL:** бінарний та ASCII

## Збірка .exe

```bash
python build_exe.py
```

Результат: `dist/STL to STEP Converter.exe`

## Ліцензія

MIT

## Автор

Denis Malovany  
[github.com/denismalovany](https://github.com/denismalovany)
