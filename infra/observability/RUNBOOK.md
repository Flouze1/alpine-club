# Инструкция диагностики и восстановления (Alpine Club)

## 1. Проверка симптомов
- **Grafana:** `http://192.145.28.41:3000` (дашборд *Alpine Club Observability*).
- **Prometheus:** `http://192.145.28.41:9090/targets` и `/alerts`.
- **Health-check:** `curl -i http://127.0.0.1:8081/health/`.

## 2. Поиск причины
1. Проверить статус контейнеров:
   `docker ps -a --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"`
2. Проверить структурированные JSON-логи приложения (по `request_id` или уровню `ERROR`):
   `docker logs --tail 50 <web_container_name> | grep -E '"level": "ERROR"|request_id'`
3. Проверить ресурсы узла (диск и память):
   `df -h / && free -m`

## 3. Восстановление
- **Сбой конфигурации / дрейф:** запустить пайплайн `alpine-club-infra` в Jenkins (`ENVIRONMENT: staging`).
- **Недоступность контейнеров приложения:** `cd /opt/staging && docker compose -f docker-compose.staging.yml --env-file .env.staging up -d`.
- **Откат релиза:** пересобрать и выкатить предыдущий тег образа из `localhost:5000/alpine-club`.
