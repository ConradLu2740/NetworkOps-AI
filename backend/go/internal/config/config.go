package config

import (
	"encoding/json"
	"fmt"
	"os"
)

// Config 存储Go后端服务的所有配置项
type Config struct {
	Server    ServerConfig    `json:"server"`
	Collector CollectorConfig `json:"collector"`
	Log       LogConfig       `json:"log"`
}

// ServerConfig HTTP服务器配置
type ServerConfig struct {
	Port int `json:"port"`
}

// CollectorConfig 网络数据采集器配置
type CollectorConfig struct {
	LogPath       string `json:"log_path"`
	BufferSize    int    `json:"buffer_size"`
	FlushInterval int    `json:"flush_interval"`
	CallbackURL   string `json:"callback_url"`   // 日志flush后回调Python自动分析的URL，为空则不回调
	APIKey        string `json:"api_key"`        // 回调时使用的API Key，为空则不传递
}

// LogConfig 日志配置
type LogConfig struct {
	Level  string `json:"level"`
	Format string `json:"format"`
}

// Load 从配置文件加载配置
// 如果配置文件不存在，返回默认配置
func Load() (*Config, error) {
	configPath := os.Getenv("GO_CONFIG_PATH")
	if configPath == "" {
		configPath = "configs/config.json"
	}

	// 默认配置
	cfg := &Config{
		Server: ServerConfig{
			Port: 8080,
		},
		Collector: CollectorConfig{
			LogPath:       "data/logs",
			BufferSize:    1000,
			FlushInterval: 5,
		},
		Log: LogConfig{
			Level:  "info",
			Format: "json",
		},
	}

	// 尝试读取配置文件
	data, err := os.ReadFile(configPath)
	if err != nil {
		// 配置文件不存在，使用默认配置
		return cfg, nil
	}

	// 解析配置文件
	if err := json.Unmarshal(data, cfg); err != nil {
		return nil, fmt.Errorf("配置文件格式错误: %w", err)
	}

	// 校验配置
	if cfg.Server.Port <= 0 || cfg.Server.Port > 65535 {
		return nil, fmt.Errorf("无效端口号: %d", cfg.Server.Port)
	}
	if cfg.Collector.BufferSize <= 0 {
		cfg.Collector.BufferSize = 1000
	}

	return cfg, nil
}
