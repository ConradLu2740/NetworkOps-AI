package collector

import (
	"bufio"
	"encoding/json"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"

	"networkops-ai/backend/go/internal/config"
)

// LogEntry 表示一条网络设备日志
type LogEntry struct {
	Timestamp  time.Time `json:"timestamp"`
	DeviceIP   string    `json:"device_ip"`
	DeviceType string    `json:"device_type"`
	Level      string    `json:"level"`
	Message    string    `json:"message"`
	RawLine    string    `json:"raw_line"`
}

// Service 网络日志采集服务
type Service struct {
	config    config.CollectorConfig
	mu        sync.RWMutex
	buffer    []LogEntry
	bufferCap int
	stopCh    chan struct{}
}

// NewService 创建日志采集服务实例
func NewService(cfg config.CollectorConfig) *Service {
	return &Service{
		config:    cfg,
		buffer:    make([]LogEntry, 0, cfg.BufferSize),
		bufferCap: cfg.BufferSize,
		stopCh:    make(chan struct{}),
	}
}

// Flush 将缓冲区数据刷写到磁盘（供外部调用，如优雅关闭时）
func (s *Service) Flush() {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.flushBuffer()
}

// StartFlushTimer 启动定时刷新缓冲区的后台协程
func (s *Service) StartFlushTimer(interval time.Duration) {
	go func() {
		ticker := time.NewTicker(interval)
		defer ticker.Stop()
		for {
			select {
			case <-ticker.C:
				s.Flush()
			case <-s.stopCh:
				return
			}
		}
	}()
}

// Stop 停止定时器并刷新剩余数据
func (s *Service) Stop() {
	close(s.stopCh)
	s.Flush()
}

// LogHandler HTTP接口：接收并处理网络设备日志
// 支持POST上传日志文件，GET查询最近日志
func (s *Service) LogHandler(w http.ResponseWriter, r *http.Request) {
	switch r.Method {
	case http.MethodPost:
		s.handleLogUpload(w, r)
	case http.MethodGet:
		s.handleLogQuery(w, r)
	default:
		http.Error(w, "方法不允许", http.StatusMethodNotAllowed)
	}
}

// handleLogUpload 处理日志文件上传
func (s *Service) handleLogUpload(w http.ResponseWriter, r *http.Request) {
	// 限制请求体最大10MB
	r.Body = http.MaxBytesReader(w, r.Body, 10<<20)

	// 解析multipart表单，最大32MB
	if err := r.ParseMultipartForm(32 << 20); err != nil {
		http.Error(w, fmt.Sprintf("解析表单失败: %v", err), http.StatusBadRequest)
		return
	}

	file, header, err := r.FormFile("logfile")
	if err != nil {
		http.Error(w, "获取文件失败", http.StatusBadRequest)
		return
	}
	defer file.Close()

	// 防止路径遍历攻击：只取文件名，添加时间戳防覆盖
	safeFilename := filepath.Base(header.Filename)
	ext := filepath.Ext(safeFilename)
	nameOnly := strings.TrimSuffix(safeFilename, ext)
	uniqueFilename := fmt.Sprintf("%s_%s%s", nameOnly, time.Now().Format("20060102_150405"), ext)
	savePath := filepath.Join(s.config.LogPath, uniqueFilename)
	if err := os.MkdirAll(s.config.LogPath, 0755); err != nil {
		http.Error(w, "创建目录失败", http.StatusInternalServerError)
		return
	}

	out, err := os.Create(savePath)
	if err != nil {
		http.Error(w, "创建文件失败", http.StatusInternalServerError)
		return
	}
	defer out.Close()

	// 解析日志内容
	scanner := bufio.NewScanner(file)
	scanner.Buffer(make([]byte, 0, 64*1024), 1024*1024) // 最大1MB行
	lineCount := 0
	maxLines := 100000 // 单次上传最大行数限制
	for scanner.Scan() {
		if lineCount >= maxLines {
			log.Printf("[WARN] 日志文件超过最大行数限制(%d)，已截断", maxLines)
			break
		}
		line := scanner.Text()
		entry := s.parseLogLine(line)

		s.mu.Lock()
		s.buffer = append(s.buffer, entry)
		needFlush := len(s.buffer) >= s.bufferCap
		if needFlush {
			s.flushBuffer()
		}
		s.mu.Unlock()

		lineCount++
	}

	// 刷新剩余日志
	s.Flush()

	// 返回处理结果
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(map[string]interface{}{
		"status":     "success",
		"filename":   uniqueFilename,
		"lines":      lineCount,
		"saved_path": savePath,
	})
}

// handleLogQuery 查询已采集的日志
// 同时返回内存buffer中的日志和持久化文件中的日志
func (s *Service) handleLogQuery(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")

	// 读取内存buffer中的日志（加读锁）
	s.mu.RLock()
	logs := make([]LogEntry, len(s.buffer))
	copy(logs, s.buffer)
	s.mu.RUnlock()

	// 读取持久化文件中的日志
	fileLogs := s.readPersistedLogs()
	logs = append(fileLogs, logs...)

	// 解析查询参数：limit 和 level
	query := r.URL.Query()
	limit := 50 // 默认返回50条
	if l := query.Get("limit"); l != "" {
		if n, err := fmt.Sscanf(l, "%d", &limit); n == 1 && err == nil && limit > 0 {
			// 有效limit
		}
	}
	if limit > 1000 {
		limit = 1000 // 上限保护
	}

	// 按级别过滤
	levelFilter := query.Get("level")
	var filtered []LogEntry
	if levelFilter != "" {
		levelUpper := strings.ToUpper(levelFilter)
		for _, entry := range logs {
			if strings.ToUpper(entry.Level) == levelUpper {
				filtered = append(filtered, entry)
			}
		}
	} else {
		filtered = logs
	}

	// 返回最近的limit条
	if len(filtered) > limit {
		filtered = filtered[len(filtered)-limit:]
	}

	json.NewEncoder(w).Encode(map[string]interface{}{
		"status":         "success",
		"logs":           filtered,
		"count":          len(filtered),
		"total_in_store": len(logs),
	})
}

// readPersistedLogs 从持久化的JSON文件中读取日志
func (s *Service) readPersistedLogs() []LogEntry {
	var allLogs []LogEntry

	if _, err := os.Stat(s.config.LogPath); os.IsNotExist(err) {
		return allLogs
	}

	entries, err := os.ReadDir(s.config.LogPath)
	if err != nil {
		return allLogs
	}

	for _, entry := range entries {
		if entry.IsDir() || !strings.HasSuffix(entry.Name(), ".json") {
			continue
		}

		filePath := filepath.Join(s.config.LogPath, entry.Name())
		data, err := os.ReadFile(filePath)
		if err != nil {
			continue
		}

		var fileLogs []LogEntry
		if err := json.Unmarshal(data, &fileLogs); err != nil {
			continue
		}

		allLogs = append(allLogs, fileLogs...)
	}

	return allLogs
}

// parseLogLine 解析单行日志
// 支持多种网络设备日志格式
func (s *Service) parseLogLine(line string) LogEntry {
	entry := LogEntry{
		Timestamp: time.Now(),
		RawLine:   line,
		Level:     "INFO",
	}

	// 尝试识别日志级别（优先级从高到低）
	lineUpper := strings.ToUpper(line)
	if strings.Contains(lineUpper, "EMERGENCY") {
		entry.Level = "EMERGENCY"
	} else if strings.Contains(lineUpper, "CRITICAL") || strings.Contains(lineUpper, "ALERT") {
		entry.Level = "CRITICAL"
	} else if strings.Contains(lineUpper, "ERROR") || strings.Contains(lineUpper, "ERR") {
		entry.Level = "ERROR"
	} else if strings.Contains(lineUpper, "WARN") || strings.Contains(lineUpper, "WARNING") {
		entry.Level = "WARNING"
	}

	// 尝试提取IP地址
	entry.DeviceIP = s.extractIP(line)

	// 识别设备类型
	entry.DeviceType = s.detectDeviceType(line)
	entry.Message = line

	return entry
}

// extractIP 从日志中提取IP地址（使用net.ParseIP验证）
func (s *Service) extractIP(line string) string {
	parts := strings.Fields(line)
	for _, part := range parts {
		// 去除常见标点符号
		cleaned := strings.Trim(part, "[]():,;")
		if ip := net.ParseIP(cleaned); ip != nil {
			return cleaned
		}
	}
	return "unknown"
}

// detectDeviceType 识别网络设备类型
func (s *Service) detectDeviceType(line string) string {
	lineLower := strings.ToLower(line)
	if strings.Contains(lineLower, "cisco") {
		return "cisco"
	} else if strings.Contains(lineLower, "huawei") {
		return "huawei"
	} else if strings.Contains(lineLower, "juniper") {
		return "juniper"
	} else if strings.Contains(lineLower, "h3c") || strings.Contains(lineLower, "hp") {
		return "h3c"
	}
	return "generic"
}

// flushBuffer 将缓冲区日志刷新到持久化存储
// 注意：调用前必须持有写锁
func (s *Service) flushBuffer() {
	if len(s.buffer) == 0 {
		return
	}

	// 生成唯一文件名：年月日_时分秒_纳秒.json
	timestamp := time.Now().Format("20060102_150405.000000000")
	filename := fmt.Sprintf("logs_%s.json", timestamp)
	filePath := filepath.Join(s.config.LogPath, filename)

	// 将日志写入JSON文件
	data, err := json.MarshalIndent(s.buffer, "", "  ")
	if err != nil {
		log.Printf("[ERROR] 序列化日志缓冲区失败: %v", err)
		return // 写入失败时保留缓冲区数据
	}

	if err := os.WriteFile(filePath, data, 0644); err != nil {
		log.Printf("[ERROR] 写入日志文件失败 %s: %v", filePath, err)
		return // 写入失败时保留缓冲区数据
	}

	// 复制数据用于回调（在清空缓冲区之前）
	var callbackLogs []LogEntry
	if s.config.CallbackURL != "" {
		callbackLogs = make([]LogEntry, len(s.buffer))
		copy(callbackLogs, s.buffer)
	}

	// 只在成功写入后才清空缓冲区
	s.buffer = s.buffer[:0]

	// 异步回调Python自动分析（不阻塞主流程）
	if s.config.CallbackURL != "" && len(callbackLogs) > 0 {
		go s.callbackAnalyze(callbackLogs)
	}
}

// callbackAnalyze 异步回调Python服务进行日志自动分析
func (s *Service) callbackAnalyze(logs []LogEntry) {
	logData, err := json.Marshal(map[string]interface{}{
		"logs":        logs,
		"source":      "go_collector",
		"auto_analyze": true,
	})
	if err != nil {
		log.Printf("[ERROR] 序列化回调数据失败: %v", err)
		return
	}

	req, err := http.NewRequest("POST", s.config.CallbackURL, strings.NewReader(string(logData)))
	if err != nil {
		log.Printf("[ERROR] 创建回调请求失败: %v", err)
		return
	}

	req.Header.Set("Content-Type", "application/json")
	if s.config.APIKey != "" {
		req.Header.Set("X-API-Key", s.config.APIKey)
	}

	client := &http.Client{Timeout: 30 * time.Second}
	resp, err := client.Do(req)
	if err != nil {
		log.Printf("[WARN] 回调Python服务失败: %v", err)
		return
	}
	defer resp.Body.Close()

	if resp.StatusCode == http.StatusOK {
		log.Printf("[INFO] 回调Python服务成功，已发送 %d 条日志进行自动分析", len(logs))
	} else {
		log.Printf("[WARN] 回调Python服务返回非200状态: %d", resp.StatusCode)
	}
}
