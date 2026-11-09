package handlers

import (
	"net/http"
	"strings"

	"github.com/gin-gonic/gin"
)

type ChatRequest struct {
	Message string `json:"message" binding:"required"`
}

type ChatResponse struct {
	Reply string `json:"reply"`
}

func Chat(c *gin.Context) {
	var request ChatRequest

	if err := c.ShouldBindJSON(&request); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{
			"error": "Invalid request",
		})
		return
	}

	message := strings.TrimSpace(request.Message)

	if message == "" {
		c.JSON(http.StatusBadRequest, gin.H{
			"error": "Message cannot be empty",
		})
		return
	}

	reply := "Я получил твоё сообщение: " + message

	c.JSON(http.StatusOK, ChatResponse{
		Reply: reply,
	})
}