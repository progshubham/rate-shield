package limiter

import (
	"context"
	"fmt"

	"github.com/redis/go-redis/v9"
)

// RedisBackend implements Backend using Redis.
type RedisBackend struct {
	client *redis.Client
}

// RedisOptions holds configuration for RedisBackend.
type RedisOptions struct {
	Addr     string // e.g. "localhost:6379"
	Password string
	DB       int
	PoolSize int
}

// NewRedisBackend creates a Redis-backed storage backend.
func NewRedisBackend(opts RedisOptions) *RedisBackend {
	if opts.PoolSize == 0 {
		opts.PoolSize = 10
	}
	client := redis.NewClient(&redis.Options{
		Addr:     opts.Addr,
		Password: opts.Password,
		DB:       opts.DB,
		PoolSize: opts.PoolSize,
	})
	return &RedisBackend{client: client}
}

// NewRedisBackendFromURL creates a Redis backend from a URL.
// e.g. "redis://:password@localhost:6379/0"
func NewRedisBackendFromURL(url string) (*RedisBackend, error) {
	opts, err := redis.ParseURL(url)
	if err != nil {
		return nil, fmt.Errorf("invalid redis URL: %w", err)
	}
	return &RedisBackend{client: redis.NewClient(opts)}, nil
}

func (r *RedisBackend) RunScript(ctx context.Context, script string, keys []string, args ...interface{}) (interface{}, error) {
	cmd := redis.NewScript(script)
	return cmd.Run(ctx, r.client, keys, args...).Result()
}

func (r *RedisBackend) Delete(ctx context.Context, key string) error {
	return r.client.Del(ctx, key).Err()
}

func (r *RedisBackend) Ping(ctx context.Context) error {
	return r.client.Ping(ctx).Err()
}

func (r *RedisBackend) Close() error {
	return r.client.Close()
}
