// Package netutil finds the address tablets use to reach this PC.
package netutil

import (
	"net"
	"sort"
	"strings"
)

var tailscale = mustCIDR("100.64.0.0/10")

func mustCIDR(s string) *net.IPNet {
	_, n, err := net.ParseCIDR(s)
	if err != nil {
		panic(err)
	}
	return n
}

// Address is an IPv4 address of this PC that tablets might reach.
type Address struct {
	IP string `json:"ip"`
	// Name as Windows shows it under Network connections, e.g. "Ethernet 2".
	Adapter string `json:"adapter"`
	// Hardware or driver name, e.g. "Intel(R) I210 Gigabit Network Connection".
	Description string `json:"description"`

	gateway bool   // the adapter has a router, so it's on a real network
	tunnel  bool   // VPN
	metric  uint32 // Windows prefers the lowest
}

// Adapters that only exist inside this PC (virtual machines, WSL, containers).
var virtualNames = []string{"hyper-v", "vethernet", "virtualbox", "vmware", "vmnet", "wsl", "docker", "virbr", "veth", "br-"}

// VPNs whose adapter doesn't always say so in its type.
var tunnelNames = []string{"tailscale", "wireguard", "wintun", "openvpn", "tap-windows", "zerotier", "hamachi", "vpn", "anyconnect", "fortinet"}

func (a Address) named(names []string) bool {
	text := strings.ToLower(a.Adapter + "\n" + a.Description)
	for _, n := range names {
		if strings.Contains(text, n) {
			return true
		}
	}
	return false
}

// rank is lower for addresses tablets are more likely to reach.
func (a Address) rank() int {
	switch {
	case a.tunnel || a.named(tunnelNames):
		return 4
	case !net.ParseIP(a.IP).IsPrivate():
		return 3
	case a.gateway:
		// Also a Hyper-V external switch, which takes over the real network card's address.
		return 0
	case a.named(virtualNames):
		return 2
	}
	return 1
}

// usable leaves out addresses tablets can never use.
func usable(ip net.IP) bool {
	ip = ip.To4()
	return ip != nil && !ip.IsUnspecified() && !ip.IsLoopback() && !ip.IsLinkLocalUnicast() && !tailscale.Contains(ip)
}

func order(list []Address) []Address {
	sort.SliceStable(list, func(i, j int) bool {
		if ri, rj := list[i].rank(), list[j].rank(); ri != rj {
			return ri < rj
		}
		return list[i].metric < list[j].metric
	})
	return list
}

// Addresses lists this PC's addresses, the best one for tablets first.
func Addresses() []Address {
	return order(systemAddresses())
}

// Pick returns the address of the named adapter, or the best address when the
// name is empty or that adapter isn't connected. list is ordered (see Addresses).
func Pick(list []Address, adapter string) string {
	if adapter != "" {
		for _, a := range list {
			if a.Adapter == adapter {
				return a.IP
			}
		}
	}
	if len(list) > 0 {
		return list[0].IP
	}
	return "127.0.0.1"
}
