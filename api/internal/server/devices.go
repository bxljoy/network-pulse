package server

import (
	"context"
	"net/http"

	"networkpulse/api/internal/m1time"
	"networkpulse/api/internal/registry"
)

// deviceBody has plain field names: this answer never carries telemetry, so "region" can
// only mean the current one.
type deviceBody struct {
	NodeID        string `json:"node_id"`
	DisplayName   string `json:"display_name"`
	Region        string `json:"region"`
	NetworkDomain string `json:"network_domain"`
	Status        string `json:"status"`
	CreatedAt     string `json:"created_at"`
	UpdatedAt     string `json:"updated_at"`
}

func newDeviceBody(d registry.Device) deviceBody {
	return deviceBody{d.NodeID, d.DisplayName, d.Region, d.NetworkDomain, d.Status,
		m1time.Format(d.CreatedAt.UnixMicro()), m1time.Format(d.UpdatedAt.UnixMicro())}
}

func (a *API) devices(w http.ResponseWriter, r *http.Request) {
	page, problem := parsePage(r)
	if problem != "" {
		fail(w, r, http.StatusBadRequest, "invalid_parameter", string(problem))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), registryTimeout)
	defer cancel()
	found, err := a.Registry.List(ctx, page.after, page.limit+1)
	if err != nil {
		a.registryFailed(w, r, err)
		return
	}
	found, next := cut(found, page.limit, func(d registry.Device) string { return d.NodeID })
	bodies := []deviceBody{}
	for _, d := range found {
		bodies = append(bodies, newDeviceBody(d))
	}
	write(w, http.StatusOK, "application/json", struct {
		Devices   []deviceBody `json:"devices"`
		NextAfter *string      `json:"next_after"`
	}{bodies, next})
}

// cut removes the extra item that was read only to know whether another page follows.
func cut[T any](items []T, limit int, name func(T) string) ([]T, *string) {
	if len(items) <= limit {
		return items, nil
	}
	last := name(items[limit-1])
	return items[:limit], &last
}

func (a *API) device(w http.ResponseWriter, r *http.Request) {
	nodeID := r.PathValue("node_id")
	_, problem := parameters(r)
	if problem == "" && !registry.Identifier.MatchString(nodeID) {
		problem = "node_id is not valid"
	}
	if problem != "" {
		fail(w, r, http.StatusBadRequest, "invalid_parameter", string(problem))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), registryTimeout)
	defer cancel()
	found, err := a.Registry.Find(ctx, []string{nodeID})
	switch {
	case err != nil:
		a.registryFailed(w, r, err)
	case len(found) == 0:
		fail(w, r, http.StatusNotFound, "device_not_found", "")
	default:
		write(w, http.StatusOK, "application/json", newDeviceBody(found[0]))
	}
}
