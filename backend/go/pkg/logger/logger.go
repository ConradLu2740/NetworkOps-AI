package logger

import (
	"log"
	"os"
)

// Init 初始化日志系统
// 设置日志输出格式和级别
func Init() {
	// 设置日志前缀和格式
	log.SetPrefix("[NetworkOps] ")
	log.SetFlags(log.LstdFlags | log.Lshortfile)
	
	// 输出到标准输出
	log.SetOutput(os.Stdout)
}
