# СТАДИЯ 1: Сборка бинарника
FROM golang:1.25-alpine AS builder

WORKDIR /app

# Копируем только один Go-файл
COPY server.go .

# Собираем статический бинарник (без зависимостей от CGO)
RUN CGO_ENABLED=0 GOOS=linux go build -ldflags="-s -w" -o server server.go

# СТАДИЯ 2: Финальный образ на Alpine
FROM alpine:3.23

WORKDIR /app

# Копируем бинарник
COPY --from=builder /app/server .

# Копируем статику (HTML, CSS, JS)
COPY . .

EXPOSE 8080

CMD ["./server"]