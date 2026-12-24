package netutil

import (
	"net"
	"testing"
)

func TestPick(t *testing.T) {
	lan := Address{IP: "192.168.1.20", Adapter: "Ethernet", Description: "Intel(R) I210", gateway: true, metric: 25}
	wifi := Address{IP: "192.168.5.20", Adapter: "Wi-Fi", Description: "Intel(R) Wi-Fi 6", gateway: true, metric: 35}
	dante := Address{IP: "10.10.0.5", Adapter: "Ethernet 2", Description: "Realtek PCIe GbE", metric: 5}
	wsl := Address{IP: "172.28.16.1", Adapter: "vEthernet (WSL)", Description: "Hyper-V Virtual Ethernet Adapter", metric: 5}
	external := Address{IP: "192.168.1.20", Adapter: "vEthernet (External)", Description: "Hyper-V Virtual Ethernet Adapter", gateway: true, metric: 25}
	vbox := Address{IP: "192.168.56.1", Adapter: "Ethernet 3", Description: "VirtualBox Host-Only Ethernet Adapter", metric: 5}
	vpn := Address{IP: "10.8.0.2", Adapter: "Office", Description: "TAP-Windows Adapter V9", gateway: true, metric: 1}
	wg := Address{IP: "10.9.0.2", Adapter: "wg0", tunnel: true, metric: 1}
	public := Address{IP: "203.0.113.9", Adapter: "Ethernet 4", gateway: true, metric: 1}

	for _, c := range []struct {
		name    string
		list    []Address
		adapter string
		want    string
	}{
		{"network with a router before all others", []Address{vbox, wsl, vpn, wg, public, dante, lan}, "", lan.IP},
		{"two networks with a router: Windows' preference", []Address{wifi, lan}, "", lan.IP},
		{"offline network without a router", []Address{wsl, vbox, vpn, dante}, "", dante.IP},
		{"Hyper-V external switch carries the real address", []Address{wsl, dante, external}, "", external.IP},
		{"chosen adapter", []Address{lan, dante}, "Ethernet 2", dante.IP},
		{"chosen adapter unplugged", []Address{dante, lan}, "Ethernet 9", lan.IP},
		{"nothing connected", nil, "Ethernet", "127.0.0.1"},
	} {
		if got := Pick(order(c.list), c.adapter); got != c.want {
			t.Errorf("%s: got %s, want %s", c.name, got, c.want)
		}
	}
}

func TestUsable(t *testing.T) {
	for ip, want := range map[string]bool{
		"192.168.1.20": true, "203.0.113.9": true,
		"127.0.0.1": false, "169.254.3.4": false, "100.101.102.103": false, "0.0.0.0": false, "fe80::1": false,
	} {
		if got := usable(net.ParseIP(ip)); got != want {
			t.Errorf("usable(%s) = %v, want %v", ip, got, want)
		}
	}
}

// Asks the real system; on Windows this runs the adapter listing agents use.
func TestAddresses(t *testing.T) {
	list := Addresses()
	if len(list) == 0 {
		t.Skip("no network")
	}
	for _, a := range list {
		t.Logf("%+v", a)
		if a.Adapter == "" || !usable(net.ParseIP(a.IP)) {
			t.Errorf("bad address: %+v", a)
		}
	}
}
