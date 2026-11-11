# AI Buddy

AI Buddy — веб-приложение с интерфейсом AI-ассистента. Проект состоит из frontend на React и backend на Python с использованием FastAPI. Для обмена сообщениями между клиентом и сервером используется WebSocket.

## Технологии

**Frontend:**
- React
- JavaScript
- Vite

**Backend:**
- Python 3.12
- FastAPI
- Uvicorn
- WebSocket

**Инфраструктура:**
- Docker
- Docker Compose

## Структура проекта

```text
ai-buddy/
├── client/                 # Frontend
│   ├── src/
│   │   ├── components/     # Компоненты интерфейса
│   │   ├── services/       # WebSocket-клиент
│   │   └── ...
│   ├── Dockerfile
│   └── package.json
│
├── server/                 # Backend
│   ├── src/
│   │   ├── handlers/
│   │   │   ├── chat.py
│   │   │   └── websocket.py
│   │   └── main.py
│   ├── requirements.txt
│   └── Dockerfile
│
└── docker-compose.yml
```

## Запуск проекта

### Требования

Перед запуском необходимо установить:

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) — для запуска контейнеров.
- [Git](https://git-scm.com/downloads) — для работы с репозиторием.

### Запуск через Docker Compose

В корневой директории проекта выполнить:

```bash
docker compose up --build
```

Docker Compose соберёт образы и запустит frontend и backend.

После запуска приложение будет доступно по адресам:

| Компонент | Адрес |
|---|---|
| Frontend | http://localhost:8080 |
| Backend | http://localhost:8000 |
| WebSocket | ws://localhost:8000/ws |

Проверить работоспособность backend можно по адресу:

```text
http://localhost:8000/
```

Ожидаемый ответ:

```json
{
  "status": "Server is running"
}
```

### Запуск в фоновом режиме

```bash
docker compose up -d --build
```

### Остановка проекта

```bash
docker compose down
```

### Просмотр логов

```bash
docker compose logs -f
```

## Доступ с телефона

Приложение можно открыть с мобильного устройства, подключённого к той же Wi-Fi сети, что и компьютер.

1. Узнать локальный IPv4-адрес компьютера:

   ```powershell
   ipconfig
   ```

2. Найти IPv4-адрес активного Wi-Fi адаптера.

3. Открыть на телефоне адрес:

   ```text
   http://<IP-АДРЕС-КОМПЬЮТЕРА>:8080
   ```

Например:

```text
http://192.168.1.15:8080
```

Для подключения могут потребоваться разрешения Windows Firewall на входящие соединения через порты `8080` и `8000`.

## API

### Проверка состояния сервера

`GET /`

Проверяет доступность backend.

Ответ:

```json
{
  "status": "Server is running"
}
```

### Отправка сообщения через HTTP

`POST /chat`

Тело запроса:

```json
{
  "message": "Привет!"
}
```

Успешный ответ:

```json
{
  "reply": "Я получил твоё сообщение: Привет!"
}
```

При некорректном или пустом сообщении сервер возвращает HTTP `400 Bad Request`.

## WebSocket

Для обмена сообщениями в реальном времени используется WebSocket.

**Адрес подключения:**

```text
ws://localhost:8000/ws
```

### Отправка сообщения

Клиент отправляет JSON:

```json
{
  "type": "message",
  "text": "Привет!"
}
```

### Успешный ответ

```json
{
  "type": "message",
  "text": "Я получил твоё сообщение: Привет!"
}
```

### Обработка ошибок

Если тип сообщения неизвестен:

```json
{
  "type": "error",
  "error": "Unknown message type"
}
```

Если сообщение пустое:

```json
{
  "type": "error",
  "error": "Message cannot be empty"
}
```

## Разработка

При запуске через Docker Compose используются режимы разработки:

- Vite автоматически обновляет frontend при изменении исходного кода.
- Uvicorn перезапускает backend при изменении Python-файлов.
- Исходный код подключён к контейнерам через volumes.

Для пересборки контейнеров после изменения зависимостей или Dockerfile:

```bash
docker compose up --build
```