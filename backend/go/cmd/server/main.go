package main

import (
	"context"
	"fmt"
	"log"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"networkops-ai/backend/go/internal/collector"
	"networkops-ai/backend/go/internal/config"
	"networkops-ai/backend/go/pkg/logger"
)

// corsMiddleware 为所有响应添加CORS头
func corsMiddleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Access-Control-Allow-Origin", "*")
		w.Header().Set("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
		w.Header().Set("Access-Control-Allow-Headers", "Content-Type, Authorization")
		if r.Method == http.MethodOptions {
			w.WriteHeader(http.StatusOK)
			return
		}
		next.ServeHTTP(w, r)
	})
}

// maxBytesMiddleware 限制请求体大小（防止超大请求攻击）
func maxBytesMiddleware(next http.Handler, maxBytes int64) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		r.Body = http.MaxBytesReader(w, r.Body, maxBytes)
		next.ServeHTTP(w, r)
	})
}

func main() {
	logger.Init()
	log.Println("NetworkOps AI Backend 启动中...")

	cfg, err := config.Load()
	if err != nil {
		log.Fatalf("配置加载失败: %v", err)
	}

	collectorService := collector.NewService(cfg.Collector)

	// 启动定时刷新缓冲区（每30秒）
	flushInterval := time.Duration(cfg.Collector.FlushInterval) * time.Second
	if flushInterval <= 0 {
		flushInterval = 30 * time.Second
	}
	collectorService.StartFlushTimer(flushInterval)

	mux := http.NewServeMux()
	mux.HandleFunc("/", rootHandler)
	mux.HandleFunc("/health", healthHandler)
	mux.HandleFunc("/api/v1/logs", collectorService.LogHandler)

	// 组合中间件：CORS → 请求体限制 → 路由
	handler := corsMiddleware(maxBytesMiddleware(mux, 64<<20)) // 64MB上限

	addr := fmt.Sprintf(":%d", cfg.Server.Port)
	server := &http.Server{
		Addr:           addr,
		Handler:        handler,
		ReadTimeout:    15 * time.Second,
		WriteTimeout:   15 * time.Second,
		IdleTimeout:    60 * time.Second,
		MaxHeaderBytes: 1 << 20, // 1MB
	}

	// 优雅关闭：监听系统信号
	done := make(chan os.Signal, 1)
	signal.Notify(done, os.Interrupt, syscall.SIGINT, syscall.SIGTERM)

	go func() {
		log.Printf("HTTP服务启动，监听地址: %s", addr)
		if err := server.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			log.Fatalf("服务启动失败: %v", err)
		}
	}()

	// 等待中断信号
	<-done
	log.Println("收到关闭信号，正在优雅关闭...")

	// 先刷新采集器缓冲区到磁盘
	collectorService.Stop()
	log.Println("采集器缓冲区已刷新")

	// 给予5秒时间处理正在进行的请求
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()

	if err := server.Shutdown(ctx); err != nil {
		log.Printf("服务关闭异常: %v", err)
	}

	log.Println("服务已安全关闭")
}

func rootHandler(w http.ResponseWriter, r *http.Request) {
	if r.URL.Path != "/" {
		http.NotFound(w, r)
		return
	}
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusOK)
	fmt.Fprint(w, `{"service":"NetworkOps Go Backend","version":"0.2.0","status":"running","endpoints":["/health","/api/v1/logs"]}`)
}

func healthHandler(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusOK)
	fmt.Fprint(w, `{"status":"ok","service":"networkops-go-backend"}`)
}
