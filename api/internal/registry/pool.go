package registry

import (
	"context"
	"errors"

	"github.com/jackc/pgx/v5/pgxpool"
)

const maxConnections = 4

// Pool gives the API its reads, over at most four connections.
type Pool struct{ pool *pgxpool.Pool }

// NewPool does not connect yet, so the API can start before PostgreSQL does.
func NewPool(ctx context.Context, url string) (*Pool, error) {
	config, err := pgxpool.ParseConfig(url)
	if err != nil {
		return nil, errors.New("the PostgreSQL address is not valid") // err would contain the URL
	}
	config.MaxConns = maxConnections
	pool, err := pgxpool.NewWithConfig(ctx, config)
	if err != nil {
		return nil, errors.New("cannot create the PostgreSQL pool")
	}
	return &Pool{pool}, nil
}

func (p *Pool) Close() { p.pool.Close() }

func (p *Pool) List(ctx context.Context, after string, limit int) ([]Device, error) {
	return List(ctx, p.pool, after, limit)
}

func (p *Pool) Find(ctx context.Context, nodeIDs []string) ([]Device, error) {
	return Find(ctx, p.pool, nodeIDs)
}

func (p *Pool) Ping(ctx context.Context) error { return p.pool.Ping(ctx) }
