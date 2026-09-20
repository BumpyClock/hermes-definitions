package main

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"github.com/BumpyClock/hermes/internal/definitions"
	"gopkg.in/yaml.v3"
)

func main() {
	if err := audit(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func audit() error {
	if len(os.Args) != 3 {
		return fmt.Errorf("usage: hosts DEFINITIONS_ROOT MATRIX")
	}
	root := os.Args[1]
	snapshot, err := definitions.LoadDirectory(filepath.Join(root, "definitions"))
	if err != nil {
		return err
	}
	data, err := os.ReadFile(os.Args[2])
	if err != nil {
		return err
	}
	var matrix struct {
		Sites []struct {
			ID          string   `json:"id"`
			Definition  string   `json:"definition"`
			LegacyHosts []string `json:"legacy_hosts"`
		} `json:"sites"`
	}
	if err := json.Unmarshal(data, &matrix); err != nil {
		return err
	}
	type row struct {
		ID          string   `json:"id"`
		Site        string   `json:"site"`
		Hosts       []string `json:"hosts"`
		LegacyHosts []string `json:"legacy_hosts"`
		Additions   []string `json:"added_host_patterns"`
		Checks      int      `json:"checks"`
	}
	rows := make([]row, 0, len(matrix.Sites))
	for _, member := range matrix.Sites {
		data, err := os.ReadFile(filepath.Join(root, member.Definition))
		if err != nil {
			return err
		}
		var definition struct {
			Site  string   `yaml:"site"`
			Hosts []string `yaml:"hosts"`
		}
		if err := yaml.Unmarshal(data, &definition); err != nil {
			return err
		}
		result := row{ID: member.ID, Site: definition.Site, Hosts: definition.Hosts,
			LegacyHosts: member.LegacyHosts, Additions: []string{}}
		check := func(host string) error {
			matched := snapshot.Match(host)
			if matched == nil || matched.Domain != definition.Site {
				return fmt.Errorf("%s: %s does not select %s", member.ID, host, definition.Site)
			}
			result.Checks++
			return nil
		}
		legacy := map[string]bool{}
		for _, host := range member.LegacyHosts {
			legacy[strings.TrimPrefix(host, "www.")] = true
			for _, variant := range []string{host, strings.ToUpper(host), host + "."} {
				if err := check(variant); err != nil {
					return err
				}
			}
			variant := strings.TrimPrefix(host, "www.")
			if variant == host {
				variant = "www." + host
			}
			if err := check(variant); err != nil {
				return err
			}
		}
		for _, host := range definition.Hosts {
			if !legacy[strings.TrimPrefix(host, "www.")] {
				result.Additions = append(result.Additions, host)
			}
			probe := host
			if strings.HasPrefix(host, "*.") {
				probe = "qualification" + host[1:]
			}
			if err := check(probe); err != nil {
				return err
			}
		}
		rows = append(rows, result)
	}
	return json.NewEncoder(os.Stdout).Encode(rows)
}
