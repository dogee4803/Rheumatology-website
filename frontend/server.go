package main

import (
	"log"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"time"
)

type loggingResponseWriter struct {
	http.ResponseWriter
	statusCode int
}

func (lrw *loggingResponseWriter) WriteHeader(code int) {
	lrw.statusCode = code
	lrw.ResponseWriter.WriteHeader(code)
}

func (lrw *loggingResponseWriter) Write(b []byte) (int, error) {
	if lrw.statusCode == 0 {
		lrw.statusCode = http.StatusOK
	}
	return lrw.ResponseWriter.Write(b)
}

func livenessHandler(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusOK)
	w.Write([]byte(`{"status":"alive","timestamp":"` + time.Now().Format(time.RFC3339) + `"}`))
}

func readinessHandler(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	ready := true
	message := "ready"
	if ready {
		w.WriteHeader(http.StatusOK)
		w.Write([]byte(`{"status":"ready","message":"` + message + `","timestamp":"` + time.Now().Format(time.RFC3339) + `"}`))
	} else {
		w.WriteHeader(http.StatusServiceUnavailable)
		w.Write([]byte(`{"status":"not ready","message":"` + message + `","timestamp":"` + time.Now().Format(time.RFC3339) + `"}`))
	}
}

func isStaticFile(path string) bool {
	ext := strings.ToLower(filepath.Ext(path))
	staticExts := map[string]bool{
		".css": true, ".js": true, ".json": true,
		".png": true, ".jpg": true, ".jpeg": true, ".gif": true,
		".svg": true, ".ico": true, ".webp": true,
		".woff": true, ".woff2": true, ".ttf": true, ".eot": true,
		".txt": true, ".xml": true,
	}
	return staticExts[ext]
}

func logRequest(r *http.Request, status int) {
	clientIP := r.RemoteAddr
	if forwarded := r.Header.Get("X-Forwarded-For"); forwarded != "" {
		clientIP = forwarded
	}
	
	log.Printf("[%s] %s | IP: %s | Status: %d | UA: %s",
		r.Method, r.URL.Path, clientIP, status, r.UserAgent())
}

func normalizeURL(url string) string {
	if url == "" {
		return ""
	}
	if strings.HasPrefix(url, "http://") || strings.HasPrefix(url, "https://") {
		return url
	}
	return "http://" + url
}

func configJSHandler(w http.ResponseWriter, r *http.Request) {
	apiBaseURL := os.Getenv("BACKEND_API_URL")
	
	if apiBaseURL == "" {
		apiBaseURL = "http://127.0.0.1:10001/api/v1"
	} else {
		apiBaseURL = apiBaseURL + "/api/v1"
		apiBaseURL = normalizeURL(apiBaseURL)
	}
	
	jsContent := `// Auto-generated config file 
window.APP_CONFIG = {
    BACKEND_API_URL: '` + apiBaseURL + `',
};

const BACKEND_API_URL = window.APP_CONFIG.BACKEND_API_URL;
`
	
	w.Header().Set("Content-Type", "application/javascript")
	w.Header().Set("Cache-Control", "no-cache, no-store, must-revalidate")
	w.Header().Set("Pragma", "no-cache")
	w.Header().Set("Expires", "0")
	w.WriteHeader(http.StatusOK)
	w.Write([]byte(jsContent))
}

func main() {
	log.SetOutput(os.Stdout)
	
	log.Println("Initializing...")
	apiBaseURL := os.Getenv("BACKEND_API_URL")

	if apiBaseURL == "" {
		log.Println("API_URL не передан")
	} else {
		log.Println("API_URL: True")
	}

	http.HandleFunc("/liveness", livenessHandler)
	http.HandleFunc("/health", readinessHandler)
	http.HandleFunc("/config.js", configJSHandler)
	
	// Создаём файловый сервер для статики из корня
	// fs := http.FileServer(http.Dir("./"))
	
	http.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		lrw := &loggingResponseWriter{ResponseWriter: w, statusCode: 0}
		
		if !isStaticFile(r.URL.Path) && 
		   r.URL.Path != "/liveness" && 
		   r.URL.Path != "/health" && 
		   r.URL.Path != "/config.js" {
			defer func() {
				logRequest(r, lrw.statusCode)
			}()
		}
		
		if r.URL.Path == "/config.js" {
			return
		}
		
		if r.URL.Path == "/login" {
			http.ServeFile(lrw, r, "./html/login.html")
			return
		}
		
		// Убираем первый слеш
		path := strings.TrimPrefix(r.URL.Path, "/")
		
		// Проверяем, есть ли запрошенный файл в папке html
		htmlFilePath := filepath.Join("./html", path)
		
		// Если путь заканчивается на .html или это файл без расширения, который может быть html
		if strings.HasSuffix(path, ".html") {
			if _, err := os.Stat(htmlFilePath); err == nil {
				lrw.Header().Set("Content-Type", "text/html")
				http.ServeFile(lrw, r, htmlFilePath)
				return
			}
			if _, err := os.Stat("./html/404.html"); err == nil {
					lrw.WriteHeader(http.StatusNotFound)
					http.ServeFile(lrw, r, "./html/404.html")
			} else {
					http.NotFound(lrw, r)
			}
			return
		}
		
		// Для статических файлов (css, js, изображения) - ищем в корне
		if isStaticFile(path) {
			// Сначала ищем в корне
			if _, err := os.Stat(path); err == nil {
				setContentType(lrw, path)
				http.ServeFile(lrw, r, path)
				return
			}
			
			// Если не нашли в корне, ищем в папке html
			if _, err := os.Stat(htmlFilePath); err == nil {
				setContentType(lrw, htmlFilePath)
				http.ServeFile(lrw, r, htmlFilePath)
				return
			}
			
			if _, err := os.Stat("./html/404.html"); err == nil {
					lrw.WriteHeader(http.StatusNotFound)
					http.ServeFile(lrw, r, "./html/404.html")
			} else {
					http.NotFound(lrw, r)
			}
			return
		}
		
		// Пробуем отдать как HTML файл (без расширения .html)
		// Например, /cars -> /html/cars.html
		htmlFileWithExt := htmlFilePath + ".html"
		if _, err := os.Stat(htmlFileWithExt); err == nil {
			lrw.Header().Set("Content-Type", "text/html")
			http.ServeFile(lrw, r, htmlFileWithExt)
			return
		}
		
		// Если ничего не подошло - 404
		if _, err := os.Stat("./html/404.html"); err == nil {
				lrw.WriteHeader(http.StatusNotFound)
				http.ServeFile(lrw, r, "./html/404.html")
		} else {
				http.NotFound(lrw, r)
		}
	})
	
	log.Println("Server starting on :8080")
	log.Println("HTML files should be in ./html/ directory")
	log.Println("Static files (CSS, JS) can be in root or ./html/")
	
	panic(http.ListenAndServe(":8080", nil))
}


func setContentType(w http.ResponseWriter, filePath string) {
	ext := filepath.Ext(filePath)
	switch ext {
	case ".css":
		w.Header().Set("Content-Type", "text/css")
	case ".js":
		w.Header().Set("Content-Type", "application/javascript")
	case ".json":
		w.Header().Set("Content-Type", "application/json")
	case ".png":
		w.Header().Set("Content-Type", "image/png")
	case ".jpg", ".jpeg":
		w.Header().Set("Content-Type", "image/jpeg")
	case ".gif":
		w.Header().Set("Content-Type", "image/gif")
	case ".svg":
		w.Header().Set("Content-Type", "image/svg+xml")
	case ".ico":
		w.Header().Set("Content-Type", "image/x-icon")
	}
}