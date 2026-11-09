# AI Buddy

AI Buddy — веб-приложение ...

## Запуск проекта

### Требования

Перед запуском необходимо установить:
- [Node.js](https://nodejs.org/) — для frontend.
- [Go](https://go.dev/dl/) — для backend.

### 1. Запуск Backend

Перейти в директорию сервера:

```bash
cd server
```

Запустить сервер:

```bash
go run ./src
```

Backend будет доступен по адресу:

```text
http://localhost:8000
```

Проверить работоспособность сервера можно через:

```text
http://localhost:8000/
```

Ожидаемый ответ:

```json
{
  "status": "Server is running"
}
```

### 2. Запуск Frontend

Открыть второй терминал и перейти в директорию клиента:

```bash
cd client
```

Установить зависимости:

```bash
npm install
```

Запустить Vite:

```bash
npm run dev
```

Frontend будет доступен по адресу:

```text
http://localhost:5173
```

## API

### Проверка состояния сервера

`GET /`

Ответ:

```json
{
  "status": "Server is running"
}
```

### Отправка сообщения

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
