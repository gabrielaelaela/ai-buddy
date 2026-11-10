
package handlers

import (
	"net/http"
	"strings"

	"github.com/gin-gonic/gin"
	"github.com/gorilla/websocket"
)

type WSRequest struct {
	Type string `json:"type"`
	Text string `json:"text"`
}

type WSResponse struct {
	Type string `json:"type"`
	Text string `json:"text,omitempty"`
	Error string `json:"error,omitempty"`
}

var upgrader = websocket.Upgrader{
	CheckOrigin: func(r *http.Request) bool {
		origin := r.Header.Get("Origin")
		return origin == "http://localhost:5173" ||
			origin == "http://127.0.0.1:5173"
	},
}

func WebSocket(c *gin.Context) {
	conn, err := upgrader.Upgrade(c.Writer, c.Request, nil)
	if err != nil {
		return
	}
	defer conn.Close()

	for {
		var request WSRequest

		// Получаем сообщение от клиента
		if err := conn.ReadJSON(&request); err != nil {
			break
		}

		if request.Type != "message" {
			conn.WriteJSON(WSResponse{
				Type:  "error",
				Error: "Unknown message type",
			})
			continue
		}

		text := strings.TrimSpace(request.Text)

		if text == "" {
			conn.WriteJSON(WSResponse{
				Type:  "error",
				Error: "Message cannot be empty",
			})
			continue
		}

		// Временно возвращаем тестовый ответ
		reply := "Я получил твоё сообщение: " + text

		// Отправляем ответ клиенту
		if err := conn.WriteJSON(WSResponse{
			Type: "message",
			Text: reply,
		}); err != nil {
			break
		}
	}
}
