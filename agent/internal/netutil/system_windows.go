package netutil

import (
	"log"
	"unsafe"

	"golang.org/x/sys/windows"
)

const ifTypePropVirtual = 53 // WireGuard and other VPN drivers

func systemAddresses() []Address {
	const flags = windows.GAA_FLAG_SKIP_ANYCAST | windows.GAA_FLAG_SKIP_MULTICAST |
		windows.GAA_FLAG_SKIP_DNS_SERVER | windows.GAA_FLAG_INCLUDE_GATEWAYS
	size := uint32(15000)
	var buf []byte
	for try := 0; ; try++ {
		buf = make([]byte, size)
		err := windows.GetAdaptersAddresses(windows.AF_INET, flags, 0, (*windows.IpAdapterAddresses)(unsafe.Pointer(&buf[0])), &size)
		if err == nil {
			break
		}
		if err == windows.ERROR_NO_DATA {
			return nil
		}
		if err != windows.ERROR_BUFFER_OVERFLOW || try >= 3 {
			log.Printf("can't list the network adapters: %v", err)
			return nil
		}
	}
	var out []Address
	for ad := (*windows.IpAdapterAddresses)(unsafe.Pointer(&buf[0])); ad != nil; ad = ad.Next {
		if ad.OperStatus != windows.IfOperStatusUp || ad.IfType == windows.IF_TYPE_SOFTWARE_LOOPBACK {
			continue
		}
		gateway := false
		for gw := ad.FirstGatewayAddress; gw != nil; gw = gw.Next {
			if ip := gw.Address.IP(); ip.To4() != nil && !ip.IsUnspecified() {
				gateway = true
			}
		}
		for u := ad.FirstUnicastAddress; u != nil; u = u.Next {
			ip := u.Address.IP()
			if !usable(ip) {
				continue
			}
			out = append(out, Address{
				IP:          ip.To4().String(),
				Adapter:     windows.UTF16PtrToString(ad.FriendlyName),
				Description: windows.UTF16PtrToString(ad.Description),
				gateway:     gateway,
				tunnel:      ad.IfType == windows.IF_TYPE_PPP || ad.IfType == windows.IF_TYPE_TUNNEL || ad.IfType == ifTypePropVirtual,
				metric:      ad.Ipv4Metric,
			})
		}
	}
	return out
}
