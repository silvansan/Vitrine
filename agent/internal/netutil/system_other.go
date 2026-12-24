//go:build !windows

package netutil

import "net"

func systemAddresses() []Address {
	ifaces, err := net.Interfaces()
	if err != nil {
		return nil
	}
	// The address the system would use to leave the network. UDP: nothing is sent.
	var outgoing net.IP
	if conn, err := net.Dial("udp4", "192.0.2.1:9"); err == nil {
		outgoing = conn.LocalAddr().(*net.UDPAddr).IP
		conn.Close()
	}
	var out []Address
	for _, iface := range ifaces {
		if iface.Flags&net.FlagUp == 0 {
			continue
		}
		addrs, _ := iface.Addrs()
		for _, addr := range addrs {
			ipNet, ok := addr.(*net.IPNet)
			if !ok || !usable(ipNet.IP) {
				continue
			}
			out = append(out, Address{
				IP:      ipNet.IP.To4().String(),
				Adapter: iface.Name,
				gateway: ipNet.IP.Equal(outgoing),
				tunnel:  iface.Flags&net.FlagPointToPoint != 0,
			})
		}
	}
	return out
}
