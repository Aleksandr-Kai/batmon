# Batmon

Монитор батареи для Linux на GTK4: понятный график разряда и заряда.

![Окно Batmon: график разряда с прогнозом](docs/screenshot.png)

## Зачем он нужен

Главная идея, ради которой всё создавалось: **видеть весь процесс разряда или заряда на одной шкале времени** — сколько уже прошло с начала и сколько ещё осталось по прогнозу.

- Сплошная линия — то, что уже произошло.
- Пунктир — прогноз до 0% при разряде или до 100% при заряде.
- Точка на стыке и вертикальная черта — «сейчас».
- В заголовке те же сведения цифрами: `until empty: 1h 51m · on battery: 43m`.

График начинается с последнего полного заряда. Длина линии слева от «сейчас» и пунктира справа наглядно показывает, какая часть пути пройдена.

## Что ещё есть

- Зелёным — участки с измерениями, серым — разрывы в данных длиннее 10 минут (например, сон).
- История переживает перезапуск приложения: она хранится в SQLite и дополняется из истории UPower.
- Число циклов и здоровье батареи (текущая и заводская ёмкость).
- Сглаживание графика (**Smooth**) и показ точек измерений (**Show points**).

Интерфейс приложения на английском.

## Требования

Linux с UPower, Python 3.10+, GTK4 и PyGObject. На Ubuntu, Debian и Linux Mint:

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 upower
```

## Запуск

```bash
git clone https://github.com/Aleksandr-Kai/batmon.git
cd batmon
PYTHONPATH=src python3 -m batmon
```

## Добавить в меню приложений

Выполняется из папки проекта. Папку после этого не перемещайте: запуск идёт из исходников.

```bash
mkdir -p ~/.local/bin ~/.local/share/applications ~/.local/share/icons/hicolor/scalable/apps
printf '#!/bin/sh\nPYTHONPATH="%s/src" exec python3 -m batmon "$@"\n' "$PWD" > ~/.local/bin/batmon
chmod +x ~/.local/bin/batmon
sed "s|^Exec=.*|Exec=$HOME/.local/bin/batmon|" data/applications/dev.batmon.Batmon.desktop > ~/.local/share/applications/dev.batmon.Batmon.desktop
cp data/icons/dev.batmon.Batmon.svg ~/.local/share/icons/hicolor/scalable/apps/
```

## Где лежат данные

| Файл | Содержимое |
| --- | --- |
| `~/.local/share/batmon/history.sqlite3` | история заряда |
| `~/.local/share/batmon/raw_poll.log` | отладочный лог всех опросов (растёт без ограничений) |
| `~/.config/batmon/settings.json` | настройки |
