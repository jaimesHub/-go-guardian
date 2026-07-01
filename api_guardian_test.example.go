package api

import (
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/jaimesHub/bookmark-management/internal/service"
	"github.com/redis/go-redis/v9"
)

func TestNewEngine(t *testing.T) {
	tests := []struct {
		name        string
		cfg         *Config
		svcCfg      *service.Config
		redisClient *redis.Client
		wantNonNil  bool
	}{
		{
			name: "valid config",
			cfg: &Config{
				AppPort:        "8080",
				SwaggerEnabled: false,
			},
			svcCfg:      &service.Config{},
			redisClient: &redis.Client{},
			wantNonNil:  true,
		},
		{
			name: "swagger enabled",
			cfg: &Config{
				AppPort:        "3000",
				SwaggerEnabled: true,
			},
			svcCfg:      &service.Config{},
			redisClient: &redis.Client{},
			wantNonNil:  true,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			result := NewEngine(tt.cfg, tt.svcCfg, tt.redisClient)
			if (result != nil) != tt.wantNonNil {
				t.Errorf("NewEngine() got %v, want non-nil to be %v", result, tt.wantNonNil)
			}
		})
	}
}

func TestEngineServeHTTP(t *testing.T) {
	cfg := &Config{
		AppPort:        "8080",
		SwaggerEnabled: false,
	}
	svcCfg := &service.Config{}
	redisClient := &redis.Client{}

	eng := NewEngine(cfg, svcCfg, redisClient)

	tests := []struct {
		name           string
		method         string
		path           string
		expectedStatus int
	}{
		{
			name:           "health check endpoint",
			method:         "GET",
			path:           "/health-check",
			expectedStatus: http.StatusOK,
		},
		{
			name:           "not found endpoint",
			method:         "GET",
			path:           "/nonexistent",
			expectedStatus: http.StatusNotFound,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			req := httptest.NewRequest(tt.method, tt.path, nil)
			w := httptest.NewRecorder()

			eng.ServeHTTP(w, req)

			if w.Code != tt.expectedStatus {
				t.Errorf("ServeHTTP() status = %d, want %d", w.Code, tt.expectedStatus)
			}
		})
	}
}

func TestEngineStart(t *testing.T) {
	cfg := &Config{
		AppPort:        "invalid:port",
		SwaggerEnabled: false,
	}
	svcCfg := &service.Config{}
	redisClient := &redis.Client{}

	eng := NewEngine(cfg, svcCfg, redisClient)

	err := eng.Start()
	if err == nil {
		t.Errorf("Start() with invalid port should return error, got nil")
	}
}