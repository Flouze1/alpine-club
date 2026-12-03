#!/usr/bin/env bash
set -e

echo "=== [1/4] Проверка конфигурации .env ==="
if [ ! -f .env ]; then
    echo "ОШИБКА: файл .env не найден. Создайте его вручную (см. документацию)." >&2
    exit 1
fi
chmod 600 .env
echo "Файл .env готов (права 600)."

echo "=== [2/4] Проверка виртуального окружения ==="
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi
source venv/bin/activate

echo "=== [3/4] Проверка зависимостей ==="
pip install --no-index --find-links=/tmp -r requirements.txt 2>/dev/null || echo "Используются локально установленные пакеты в venv."

echo "=== [4/4] Проверка конфигурации и применение миграций ==="
python manage.py check
python manage.py migrate

echo "=== Первоначальная настройка успешно завершена! ==="